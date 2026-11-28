import { useEffect, useRef, useState } from "react";
import { ArrowRight, LoaderCircle, Send, X } from "lucide-react";
import { Modal } from "./ui";
import { actionLabel, request, triggerText } from "../lib/format";

export default function AssistantPanel({
  open,
  onClose,
  available,
  onSaved,
  onConnections,
}) {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [proposal, setProposal] = useState(null);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState("");
  const inputRef = useRef(null);
  const endRef = useRef(null);
  useEffect(() => {
    if (open) endRef.current?.scrollIntoView({ block: "nearest" });
  }, [messages, proposal, working, open]);

  useEffect(() => {
    if (open && !proposal && !working) inputRef.current?.focus();
  }, [open, proposal, working]);

  async function send(event) {
    event.preventDefault();
    const message = input.trim();
    if (!message || working || proposal || !available) return;
    setWorking(true);
    setError("");
    setInput("");
    setMessages((items) => [...items, { role: "user", content: message }]);
    try {
      const result = await request("/assistant", "POST", {
        message,
        history: messages,
      });
      setMessages((items) => [
        ...items,
        {
          role: "assistant",
          content:
            result.kind === "proposal" ? result.explanation : result.message,
        },
      ]);
      if (result.kind === "proposal") setProposal(result);
    } catch (failure) {
      setError(failure.message);
      setInput(message);
      setMessages(messages);
    } finally {
      setWorking(false);
    }
  }
  async function discard(edit = false) {
    setWorking(true);
    setError("");
    try {
      await request(`/assistant/proposals/${proposal.proposal_id}`, "DELETE");
      setProposal(null);
      if (edit)
        setInput(
          messages.findLast((item) => item.role === "user")?.content || "",
        );
      setMessages((items) => [
        ...items,
        {
          role: "assistant",
          content: edit
            ? "Edit your request below, then send it for a new backtest."
            : "Proposal discarded. Describe another automation whenever you’re ready.",
        },
      ]);
      inputRef.current?.focus();
    } catch (failure) {
      setError(failure.message);
    } finally {
      setWorking(false);
    }
  }
  async function save() {
    setWorking(true);
    setError("");
    try {
      const pattern = await request(
        `/assistant/proposals/${proposal.proposal_id}/save`,
        "POST",
      );
      await onSaved(pattern);
      setProposal(null);
      setMessages((items) => [
        ...items,
        {
          role: "assistant",
          content:
            "Saved as a draft. Review the backtest and approve shadow mode in the pattern drawer.",
        },
      ]);
    } catch (failure) {
      setError(failure.message);
    } finally {
      setWorking(false);
    }
  }
  const full = messages.length >= 20;
  return (
    <Modal
      open={open}
      onClose={onClose}
      drawer
      label="Create an automation from chat"
      className="assistant-panel"
    >
      <div className="assistant-heading">
        <div>
          <h2>Create with chat</h2>
          <p>Describe the routine. Review every action.</p>
        </div>
        <button
          className="icon-button"
          aria-label="Close assistant"
          onClick={onClose}
        >
          <X size={20} />
        </button>
      </div>
      <div className="assistant-scroll">
        {!available ? (
          <div className="assistant-intro" role="status">
            <h3>The assistant needs an API key</h3>
            <p>
              Add OPENAI_API_KEY to the server configuration and restart
              Repeatless. Your existing patterns and automations continue to
              work.
            </p>
          </div>
        ) : (
          <div className="assistant-intro">
            <p>
              I can draft with the apps and permissions you’ve connected.
              Include exact recipients, labels and Slack channels.
            </p>
            <p>
              For example: Every weekday at 9:30 post “standup in 5” to #team.
            </p>
            <p>
              Schedule times use the server’s local timezone, shown in your
              proposal. Drafting never runs an action.
            </p>
          </div>
        )}
        <button className="assistant-connections" onClick={onConnections}>
          Manage connections <ArrowRight size={14} />
        </button>
        <div
          className="chat-messages"
          role="log"
          aria-label="Assistant conversation"
          aria-live="polite"
          aria-relevant="additions"
        >
          {messages.map((item, index) => (
            <div className={`chat-message ${item.role}`} key={index}>
              <strong>{item.role === "user" ? "You" : "Repeatless"}</strong>
              <p>{item.content}</p>
            </div>
          ))}
        </div>
        {proposal && (
          <section className="chat-proposal" aria-label="Proposed automation">
            <span className="assistant-origin">Proposed recipe</span>
            <h3>{proposal.name}</h3>
            <ol className="chat-recipe-steps">
              <li>
                <span>Trigger</span>
                <strong>{triggerText(proposal.recipe.trigger)}</strong>
                <p>
                  {proposal.recipe.trigger.app === "schedule"
                    ? `Timezone: ${proposal.timezone}`
                    : Object.values(proposal.recipe.trigger.filter).join(" · ")}
                </p>
              </li>
              {proposal.recipe.actions.map((action, i) => (
                <li key={i}>
                  <span>Action {i + 1}</span>
                  <strong>{actionLabel(action)}</strong>
                  {action.text && <p>{action.text}</p>}
                </li>
              ))}
            </ol>
            <div className="chat-backtest" aria-label="Backtest results">
              {[
                ["Would fire", "would_fire"],
                ["Matched", "matched"],
                ["Wrong fires", "wrong_fires"],
                ["Missed", "misses"],
              ].map(([label, key]) => (
                <div key={key}>
                  <strong>{proposal.backtest[key]}</strong>
                  <span>{label}</span>
                </div>
              ))}
            </div>
            <p className="chat-review-note">
              Backtested against stored history. No mined evidence is attached.{" "}
              {proposal.backtest.would_fire === 0
                ? "No matching triggers were found; this does not establish reliability."
                : "Wrong fires need acknowledgment during approval."}{" "}
              Saving creates a draft; shadow approval is a separate step.
            </p>
          </section>
        )}
        {working && (
          <p className="assistant-working" role="status">
            <LoaderCircle className="spin" size={15} />
            Working on your request…
          </p>
        )}
        <div ref={endRef} />
      </div>
      <form className="assistant-composer" onSubmit={send} aria-busy={working}>
        {error && (
          <p role="alert" className="assistant-error">
            {error}
          </p>
        )}
        {proposal ? (
          <div className="chat-proposal-actions">
            <button
              type="button"
              className="button primary"
              disabled={working}
              onClick={save}
            >
              Save as draft
            </button>
            <button
              type="button"
              className="button"
              disabled={working}
              onClick={() => discard(true)}
            >
              Edit
            </button>
            <button
              type="button"
              className="button"
              disabled={working}
              onClick={() => discard()}
            >
              Discard
            </button>
          </div>
        ) : (
          <>
            {full && !proposal && (
              <p className="chat-review-note">
                This conversation is full.{" "}
                <button
                  type="button"
                  disabled={working}
                  onClick={() => {
                    setMessages([]);
                    setInput("");
                    setError("");
                  }}
                >
                  Start a new chat
                </button>
              </p>
            )}
            <label htmlFor="automation-request">Your automation</label>
            <textarea
              id="automation-request"
              ref={inputRef}
              value={input}
              onChange={(event) => setInput(event.target.value)}
              maxLength={4000}
              rows={3}
              disabled={!available || !!proposal || full || working}
              placeholder="When this happens, do this…"
              onKeyDown={(event) => {
                if ((event.metaKey || event.ctrlKey) && event.key === "Enter")
                  send(event);
              }}
            />
            <div className="composer-actions">
              <span>
                {proposal
                  ? "Save, edit or discard the proposal above."
                  : "Ctrl / ⌘ + Enter to send"}
              </span>
              <button
                className="button primary"
                type="submit"
                disabled={
                  !available || working || !!proposal || full || !input.trim()
                }
              >
                <Send size={15} />
                Send
              </button>
            </div>
          </>
        )}
      </form>
    </Modal>
  );
}
