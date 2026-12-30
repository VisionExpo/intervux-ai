import { useEffect, useRef } from "react";
import { Link, useParams } from "react-router-dom";
import { MessageSquare } from "lucide-react";
import { MessageForm } from "../components/ui/MessageForm";
import { SurfaceCard } from "../components/ui/SurfaceCard";
import { API } from "../config/api";
import { authFetch } from "../hooks/authFetch";
import { useApi } from "../hooks/useApi";
import { useAuth } from "../hooks/useAuth";
import { usePageMeta } from "../hooks/usePageMeta";
import { MESSAGES_READ_EVENT } from "../hooks/useUnreadMessages";
import type { Conversation, ConversationSummary } from "../types/api";
import { formatUtcDate } from "../utils/formatUtcDate";
import styles from "./Interviews.module.css";

const REFRESH_MS = 20_000;
const link = "text-[var(--accent-ocean)] font-bold hover:underline";

/** Reload now and then, but not while the tab is hidden: opening a conversation marks it read. */
function useRefresh(reload: () => void) {
  useEffect(() => {
    const refresh = () => { if (!document.hidden) reload(); };
    const timer = window.setInterval(refresh, REFRESH_MS);
    return () => window.clearInterval(timer);
  }, [reload]);
}

function ConversationView({ id }: { id: string }) {
  const { data, error, reload } = useApi<Conversation>(API.messages.conversation(id));
  const list = useRef<HTMLOListElement>(null);
  const atEnd = useRef(true);
  const newest = data?.messages.at(-1)?.id;
  useRefresh(reload);

  useEffect(() => {
    if (newest === undefined) return;
    // Someone reading older messages is not pulled away by a new one.
    if (atEnd.current && list.current) list.current.scrollTop = list.current.scrollHeight;
    window.dispatchEvent(new Event(MESSAGES_READ_EVENT));
  }, [newest]);

  const send = async (body: string) => {
    await authFetch(API.messages.conversation(id), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ body }),
    });
    atEnd.current = true;
    reload();
  };

  return (
    <>
      <p className="mb-4"><Link to="/messages" className={link}>All messages</Link></p>
      {error && <p role="alert" className="text-[var(--accent-danger)]">{error}</p>}
      {!data && !error && <p className="text-[var(--text-secondary)]">Loading messages...</p>}
      {data && (
        <SurfaceCard
          title={data.with_name}
          action={data.profile_id !== null && <Link to={`/talent/${data.profile_id}`} className={link}>View profile</Link>}
        >
          <ol
            ref={list}
            onScroll={({ currentTarget: box }) => { atEnd.current = box.scrollHeight - box.scrollTop - box.clientHeight < 80; }}
            aria-label="Messages"
            aria-live="polite"
            className="list-none p-0 m-0 mb-6 flex flex-col gap-3 max-h-[50vh] overflow-y-auto"
          >
            {data.messages.map((message) => (
              <li
                key={message.id}
                className={`max-w-[80%] rounded-[var(--radius-md)] border border-[var(--border-glass)] p-3 ${message.mine ? "self-end bg-[var(--accent-indigo-glow)]" : "self-start bg-[var(--surface-glass-light)]"}`}
              >
                <p className="m-0 whitespace-pre-wrap break-words text-[var(--text-primary)]">{message.body}</p>
                <p className="mt-1 mb-0 text-xs text-[var(--text-secondary)]">{message.mine ? "You" : data.with_name}, {formatUtcDate(message.created_at)}</p>
              </li>
            ))}
          </ol>
          <MessageForm key={id} label="Reply" onSend={send} />
        </SurfaceCard>
      )}
    </>
  );
}

function ConversationList() {
  const { user } = useAuth();
  const { data, error, reload } = useApi<ConversationSummary[]>(`${API.messages.list}?limit=100`);
  useRefresh(reload);

  return (
    <>
      {error && <p role="alert" className="text-[var(--accent-danger)]">{error}</p>}
      {!data && !error && <p className="text-[var(--text-secondary)]">Loading messages...</p>}
      {data?.length === 0 && (
        <p className="text-[var(--text-secondary)]">
          {user?.role === "candidate"
            ? "No messages yet. A recruiter can write to you after you finish their interview."
            : "No messages yet. Open the profile of someone you interviewed to write to them."}
        </p>
      )}
      <ul className="list-none p-0 m-0 flex flex-col gap-3">
        {data?.map((conversation) => (
          <li key={conversation.id}>
            <Link
              to={`/messages/${conversation.id}`}
              className="flex justify-between gap-4 rounded-[var(--radius-md)] border border-[var(--border-glass)] bg-[var(--surface-glass-light)] p-5 no-underline hover:bg-[var(--surface-glass-heavy)]"
            >
              <span className="min-w-0">
                <span className="block font-bold text-[var(--text-primary)]">{conversation.with_name}</span>
                <span className="block truncate text-sm text-[var(--text-secondary)]">{conversation.last_message}</span>
              </span>
              <span className="shrink-0 text-right text-sm text-[var(--text-secondary)]">
                {formatUtcDate(conversation.last_message_at)}
                {conversation.unread > 0 && <span className="block font-bold text-[var(--accent-ocean)]">{conversation.unread} unread</span>}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </>
  );
}

export default function MessagesPage() {
  usePageMeta("Messages | Intervux AI", "Messages between recruiters and candidates.");
  const { conversationId } = useParams<{ conversationId: string }>();
  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <h1 className={styles.title}><MessageSquare size={32} /> Messages</h1>
      </header>
      {conversationId ? <ConversationView key={conversationId} id={conversationId} /> : <ConversationList />}
    </div>
  );
}
