"""Real Gmail, Google Calendar and Slack connectors.

Only this module and the execution engine touch OAuth tokens. Tokens are
Fernet-encrypted at rest; models never see them.
"""
from base64 import urlsafe_b64decode, urlsafe_b64encode
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import parseaddr
from pathlib import Path
from urllib.parse import urlencode
import json
import os
import re
import time

import httpx
from cryptography.fernet import Fernet
from sqlalchemy import delete, insert, select

from . import database as db
from .models import Event

GOOGLE_AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN = "https://oauth2.googleapis.com/token"
GMAIL = "https://gmail.googleapis.com/gmail/v1/users/me"
CALENDAR = "https://www.googleapis.com/calendar/v3/calendars/primary"
SLACK = "https://slack.com/api/"
# Fewest scopes for read + label/archive/forward and create/delete events.
SCOPES = {
    "gmail": "https://www.googleapis.com/auth/gmail.modify",
    "calendar": "https://www.googleapis.com/auth/calendar.events",
    "slack": "search:read,chat:write",
}
SCOPE_TEXT = {
    "gmail": "Read sender, subject and labels; add labels, archive and forward when you approve",
    "calendar": "Read event titles and times; create or delete events when you approve",
    "slack": "Search messages you sent; post or delete messages when you approve",
}
MAX_MESSAGES = 300  # shortcut: caps backfill to keep it under 2 minutes; page further for heavy inboxes


def load_env(path=".env"):
    """Minimal KEY=VALUE loader so the server needs no extra dependency."""
    if Path(path).exists():
        for line in Path(path).read_text().splitlines():
            key, sep, value = line.partition("=")
            if sep and not key.strip().startswith("#"):
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def public_url():
    return os.environ.get("PUBLIC_URL", "http://localhost:8000").rstrip("/")


def provider(app):
    return "slack" if app == "slack" else "google"


def configured(app):
    prefix = provider(app).upper()
    return bool(os.environ.get(prefix + "_CLIENT_ID") and os.environ.get(prefix + "_CLIENT_SECRET"))


def fernet():
    key = os.environ.get("REPEATLESS_SECRET_KEY")
    if not key:
        # shortcut: local key file beside the DB; use a secret manager when deployed
        path = Path(".local/secret.key")
        if not path.exists():
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(Fernet.generate_key())
            path.chmod(0o600)
        key = path.read_text().strip()
    return Fernet(key.encode() if isinstance(key, str) else key)


def save_token(conn, app, token):
    conn.execute(delete(db.credentials).where(db.credentials.c.id == app))
    conn.execute(insert(db.credentials).values(id=app, data=fernet().encrypt(json.dumps(token).encode()).decode()))


def load_token(conn, app, refresh=True):
    row = conn.execute(select(db.credentials.c.data).where(db.credentials.c.id == app)).scalar_one_or_none()
    if row is None:
        return None
    token = json.loads(fernet().decrypt(row.encode()))
    if refresh and provider(app) == "google" and token.get("expires_at", 0) < time.time() + 60:
        fresh = request("POST", GOOGLE_TOKEN, data={
            "client_id": os.environ["GOOGLE_CLIENT_ID"], "client_secret": os.environ["GOOGLE_CLIENT_SECRET"],
            "refresh_token": token["refresh_token"], "grant_type": "refresh_token"})
        token.update(access_token=fresh["access_token"], expires_at=time.time() + fresh["expires_in"])
        if fresh.get("scope"):  # Legacy tokens gain grant metadata here; without it, chat permissions stay closed.
            token["scope"] = fresh["scope"]
        save_token(conn, app, token)
    return token


def live_apps(conn):
    return set(conn.execute(select(db.credentials.c.id)).scalars())


def request(method, url, token=None, **kwargs):
    """HTTP with retries and backoff for rate limits and transient errors."""
    headers = {"Authorization": "Bearer " + token} if token else {}
    for attempt in range(3):
        response = httpx.request(method, url, headers=headers, timeout=30, **kwargs)
        if response.status_code in (429, 500, 502, 503, 504) and attempt < 2:
            time.sleep(2 ** attempt)
            continue
        if response.status_code >= 400:
            raise RuntimeError(f"{url.split('?')[0]} returned {response.status_code}: {response.text[:200]}")
        data = response.json() if response.content else {}
        if url.startswith(SLACK) and not data.get("ok"):
            if data.get("error") == "ratelimited" and attempt < 2:
                time.sleep(2 ** attempt)
                continue
            raise RuntimeError("Slack error: " + str(data.get("error")))
        return data


# OAuth -----------------------------------------------------------------

def authorize_url(app, state):
    redirect = public_url() + "/api/oauth/callback"
    if app == "slack":
        return "https://slack.com/oauth/v2/authorize?" + urlencode({
            "client_id": os.environ["SLACK_CLIENT_ID"], "user_scope": SCOPES["slack"],
            "redirect_uri": redirect, "state": state})
    return GOOGLE_AUTH + "?" + urlencode({
        "client_id": os.environ["GOOGLE_CLIENT_ID"], "redirect_uri": redirect, "response_type": "code",
        "scope": SCOPES[app], "access_type": "offline", "prompt": "consent", "state": state})


def exchange(app, code):
    redirect = public_url() + "/api/oauth/callback"
    if app == "slack":
        data = request("POST", SLACK + "oauth.v2.access", data={
            "client_id": os.environ["SLACK_CLIENT_ID"], "client_secret": os.environ["SLACK_CLIENT_SECRET"],
            "code": code, "redirect_uri": redirect})
        return {"access_token": data["authed_user"]["access_token"], "team": data.get("team", {}).get("name"), "scope": data["authed_user"].get("scope", "")}
    data = request("POST", GOOGLE_TOKEN, data={
        "client_id": os.environ["GOOGLE_CLIENT_ID"], "client_secret": os.environ["GOOGLE_CLIENT_SECRET"],
        "code": code, "redirect_uri": redirect, "grant_type": "authorization_code"})
    if "refresh_token" not in data:
        raise RuntimeError("Google did not return a refresh token. Remove Repeatless from your Google account access and reconnect.")
    return {"access_token": data["access_token"], "refresh_token": data["refresh_token"],
            "expires_at": time.time() + data["expires_in"], "scope": data.get("scope", "")}


def revoke(app, token):
    try:
        if app == "slack":
            request("GET", SLACK + "auth.revoke", token["access_token"])
        else:
            httpx.post("https://oauth2.googleapis.com/revoke", data={"token": token["refresh_token"]}, timeout=15)
    except Exception:
        pass  # Local data is deleted regardless; the user can also revoke in their account settings.


# Backfill: API metadata -> normalized events ---------------------------

def stamp(ms_or_iso):
    if isinstance(ms_or_iso, (int, float)) or str(ms_or_iso).isdigit():
        return datetime.fromtimestamp(int(ms_or_iso) / 1000, timezone.utc)
    return datetime.fromisoformat(str(ms_or_iso).replace("Z", "+00:00")).astimezone(timezone.utc)


def live_event(id, app, verb, key, at, features):
    return Event(id, "demo", "me", app, verb, key, at, {**features, "live": True})


FORWARD_PREFIX = re.compile(r"^\s*(fwd?\s*:\s*)+", re.I)


def norm_subject(subject):
    return FORWARD_PREFIX.sub("", subject).strip().casefold()


def gmail_events(messages, label_names):
    """Received mail becomes a trigger. Label/archive state is observed, not timed,

    so those actions are stamped one second after receipt and marked inferred.
    Sent "Fwd:" messages become forward actions linked by subject.
    """
    events, received = [], {}
    for m in sorted(messages, key=lambda m: int(m["internalDate"])):
        headers = {h["name"].lower(): h["value"] for h in m.get("payload", {}).get("headers", [])}
        at, labels, subject = stamp(m["internalDate"]), m.get("labelIds", []), headers.get("subject", "")
        if "SENT" in labels:
            original = received.get(norm_subject(subject))
            to = parseaddr(headers.get("to", ""))[1]
            if original and FORWARD_PREFIX.match(subject) and "@" in to:
                events.append(live_event("gmail:" + m["id"], "gmail", "forward", original.object_key, at,
                                         {"to": to.lower(), "source_key": original.object_key}))
            elif "@" in to and subject.strip():  # Sent mail: the daily-habit miner looks for these.
                events.append(live_event("gmail:" + m["id"], "gmail", "send_email", m["id"], at,
                                         {"to": to.lower(), "subject": subject[:300]}))
            continue
        sender = parseaddr(headers.get("from", ""))[1].lower()
        if "@" not in sender:
            continue
        trigger = live_event("gmail:" + m["id"], "gmail", "message.received", m["id"], at,
                             {"from_email": sender, "from_domain": sender.split("@")[1], "subject": subject[:300]})
        events.append(trigger)
        received[norm_subject(subject)] = trigger
        for n, label in enumerate(sorted(label_names[l] for l in labels if l in label_names), 1):
            events.append(live_event(f"gmail:{m['id']}:label:{label}", "gmail", "add_label", m["id"],
                                     at + timedelta(seconds=n), {"label": label, "source_key": m["id"], "inferred": True}))
        if "INBOX" not in labels:
            events.append(live_event(f"gmail:{m['id']}:archive", "gmail", "archive", m["id"],
                                     at + timedelta(seconds=30), {"source_key": m["id"], "inferred": True}))
    return events


def calendar_events(items, now):
    events = []
    for item in items:
        start, end = item.get("start", {}).get("dateTime"), item.get("end", {}).get("dateTime")
        if not (start and end and item.get("summary")) or item.get("status") == "cancelled":
            continue
        start, end = stamp(start), stamp(end)
        if end <= now:
            events.append(live_event("calendar:" + item["id"], "calendar", "event.ended", item["id"], end,
                                     {"calendar_name": "primary", "title": item["summary"][:300]}))
        minutes = int((end - start).total_seconds() // 60)
        if item.get("creator", {}).get("self") and item.get("created") and 1 <= minutes <= 1440:
            events.append(live_event("calendar:" + item["id"] + ":created", "calendar", "create_event", item["id"],
                                     stamp(item["created"]), {"title": item["summary"][:300], "duration_minutes": minutes}))
    return events


def slack_events(matches):
    events = []
    for m in matches:
        channel = m.get("channel", {})
        if not channel.get("name") or channel.get("is_im") or channel.get("is_mpim"):
            continue
        at = datetime.fromtimestamp(float(m["ts"]), timezone.utc)
        events.append(live_event(f"slack:{channel['id']}:{m['ts']}", "slack", "post_message", f"{channel['id']}:{m['ts']}", at,
                                 {"channel": "#" + channel["name"], "text": m.get("text", "")[:500]}))
    return events


def fetch(app, token, days=30):
    since = datetime.now(timezone.utc) - timedelta(days=days)
    access = token["access_token"]
    if app == "gmail":
        labels = request("GET", GMAIL + "/labels", access).get("labels", [])
        names = {l["id"]: l["name"] for l in labels if l.get("type") == "user"}
        ids, page = [], None
        while len(ids) < MAX_MESSAGES:
            params = {"q": f"newer_than:{days}d -in:chats", "maxResults": 100, **({"pageToken": page} if page else {})}
            data = request("GET", GMAIL + "/messages", access, params=params)
            ids += [m["id"] for m in data.get("messages", [])]
            page = data.get("nextPageToken")
            if not page:
                break
        with httpx.Client(headers={"Authorization": "Bearer " + access}, timeout=30) as client:
            params = [("format", "metadata"), ("metadataHeaders", "From"), ("metadataHeaders", "To"), ("metadataHeaders", "Subject")]
            messages = []
            for id in ids[:MAX_MESSAGES]:
                response = client.get(f"{GMAIL}/messages/{id}", params=params)
                if response.status_code == 200:
                    messages.append(response.json())
        return gmail_events(messages, names)
    if app == "calendar":
        now = datetime.now(timezone.utc)
        data = request("GET", CALENDAR + "/events", access, params={
            "timeMin": since.isoformat(), "timeMax": now.isoformat(), "singleEvents": "true", "maxResults": 2500})
        return calendar_events(data.get("items", []), now)
    matches, page = [], 1
    while page <= 5:
        data = request("GET", SLACK + "search.messages", access, params={
            "query": f"from:me after:{(since - timedelta(days=1)).date().isoformat()}", "sort": "timestamp", "count": 100, "page": page})
        matches += data.get("messages", {}).get("matches", [])
        if page >= data.get("messages", {}).get("paging", {}).get("pages", 0):
            break
        page += 1
    return [e for e in slack_events(matches) if e.occurred_at >= since]


# Execution: the only code that changes real accounts -------------------

def execute(conn, action, trigger):
    """Perform one approved action. Returns undo information or None."""
    token = load_token(conn, action["app"])["access_token"]
    op = action["op"]
    if action["app"] == "gmail" and op == "send_email":
        send_email(conn, action["to"], action["subject"], "Sent by Repeatless on the daily schedule you approved.")
        return None  # A sent email cannot be recalled.
    if action["app"] == "gmail":
        message_id = trigger.object_key
        if op == "add_label":
            labels = request("GET", GMAIL + "/labels", token).get("labels", [])
            label = next((l for l in labels if l["name"] == action["label"]), None)
            label = label or request("POST", GMAIL + "/labels", token, json={"name": action["label"]})
            request("POST", f"{GMAIL}/messages/{message_id}/modify", token, json={"addLabelIds": [label["id"]]})
            return {"message_id": message_id, "removeLabelIds": [label["id"]]}
        if op == "archive":
            request("POST", f"{GMAIL}/messages/{message_id}/modify", token, json={"removeLabelIds": ["INBOX"]})
            return {"message_id": message_id, "addLabelIds": ["INBOX"]}
        raw = request("GET", f"{GMAIL}/messages/{message_id}", token, params={"format": "raw"})["raw"]
        forward = EmailMessage()
        forward["To"] = action["to"]
        forward["Subject"] = "Fwd: " + trigger.features.get("subject", "")
        forward.set_content("Forwarded by Repeatless after your approval.")
        forward.add_attachment(urlsafe_b64decode(raw + "=" * (-len(raw) % 4)), maintype="message", subtype="rfc822")
        request("POST", GMAIL + "/messages/send", token, json={"raw": urlsafe_b64encode(forward.as_bytes()).decode()})
        return None  # A sent email cannot be recalled.
    if action["app"] == "calendar":
        # shortcut: holds start tomorrow at the trigger's hour; ask for a slot once preferences exist
        start = (datetime.now(timezone.utc) + timedelta(days=1)).replace(minute=0, second=0, microsecond=0)
        end = start + timedelta(minutes=action["duration_minutes"])
        event = request("POST", CALENDAR + "/events", token, json={
            "summary": action["title"], "start": {"dateTime": start.isoformat()}, "end": {"dateTime": end.isoformat()},
            "description": "Created by Repeatless after your approval."})
        return {"event_id": event["id"]}
    posted = request("POST", SLACK + "chat.postMessage", token, json={"channel": action["channel"].lstrip("#"), "text": action["text"]})
    return {"channel": posted["channel"], "ts": posted["ts"]}


def send_email(conn, to, subject, body):
    """Send one plain-text email from the connected Gmail account."""
    message = EmailMessage()
    message["To"], message["Subject"] = to, subject
    message.set_content(body)
    token = load_token(conn, "gmail")["access_token"]
    request("POST", GMAIL + "/messages/send", token, json={"raw": urlsafe_b64encode(message.as_bytes()).decode()})


def undo(conn, action, info):
    token = load_token(conn, action["app"])["access_token"]
    if action["app"] == "gmail":
        body = {k: v for k, v in info.items() if k != "message_id"}
        request("POST", f"{GMAIL}/messages/{info['message_id']}/modify", token, json=body)
    elif action["app"] == "calendar":
        request("DELETE", f"{CALENDAR}/events/{info['event_id']}", token)
    else:
        request("POST", SLACK + "chat.delete", token, json={"channel": info["channel"], "ts": info["ts"]})


def granted_scopes(conn, app):
    """Expose scope names only. Missing legacy grant metadata fails closed; reconnect to refresh it."""
    token = load_token(conn, app, refresh=False)
    return set((token or {}).get("scope", "").replace(",", " ").split())
