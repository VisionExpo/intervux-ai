import { useId, useState, type FormEvent } from "react";
import { Button } from "./Button/Button";

/** Text box that is cleared only once the message was sent. */
export function MessageForm({ label, onSend }: { label: string; onSend: (body: string) => Promise<void> }) {
  const id = useId();
  const [body, setBody] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setSending(true);
    setError("");
    try {
      await onSend(body.trim());
      setBody("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not send the message");
    } finally {
      setSending(false);
    }
  };

  return (
    <form onSubmit={submit} className="flex flex-col gap-3">
      <label htmlFor={id} className="text-sm font-medium text-[var(--text-secondary)]">{label}</label>
      <textarea
        id={id}
        rows={3}
        maxLength={4000}
        value={body}
        readOnly={sending}
        onChange={(event) => setBody(event.target.value)}
        className="w-full rounded-[var(--radius-md)] bg-[var(--bg-ocean-elevated)] border border-[var(--border-glass)] p-3 text-[var(--text-primary)]"
      />
      {error && <p role="alert" className="text-[var(--accent-danger)]">{error}</p>}
      <div><Button type="submit" disabled={sending || !body.trim()}>{sending ? "Sending..." : "Send"}</Button></div>
    </form>
  );
}
