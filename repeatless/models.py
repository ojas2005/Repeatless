from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict
import re

APPS = {"gmail", "calendar", "slack", "schedule"}  # "schedule" is the clock that fires daily recipes


def subject_template(subject: str) -> str:
    """Group numeric and ISO-date variants without exposing message bodies."""
    subject = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", "{date}", subject)
    return re.sub(r"\d+", "{n}", subject).strip().casefold()


@dataclass(frozen=True)
class Event:
    id: str
    user_id: str
    actor: str
    app: str
    verb: str
    object_key: str
    occurred_at: datetime
    features: Dict[str, Any]

    def __post_init__(self):
        if self.app not in APPS:
            raise ValueError("Unsupported app")
        if not all((self.id, self.user_id, self.actor, self.verb, self.object_key)):
            raise ValueError("Event identifiers must be nonempty")
        if self.occurred_at.utcoffset() is None:
            raise ValueError("Event timestamps must include a timezone")
        if any(key in self.features for key in ("body", "token", "access_token")):
            raise ValueError("Events store metadata, not bodies or credentials")

    def field(self, name):
        if name == "subject_template":
            return subject_template(self.features.get("subject", ""))
        return self.features.get(name)

    def to_dict(self):
        return {**self.__dict__, "occurred_at": self.occurred_at.isoformat()}
