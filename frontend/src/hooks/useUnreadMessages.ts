import { useEffect, useState } from "react";
import { API } from "../config/api";
import { authFetch } from "./authFetch";

/** Dispatched after a conversation was opened, so the count in the menu follows. */
export const MESSAGES_READ_EVENT = "messages:read";

/** Unread messages for the signed-in user, counted again on every page change. */
export function useUnreadMessages(page: string): number {
  const [count, setCount] = useState(0);

  useEffect(() => {
    let mounted = true;
    const load = () =>
      authFetch<{ count: number }>(API.messages.unread)
        .then((unread) => mounted && setCount(unread.count))
        .catch(() => undefined); // only a hint in the menu; the Messages page shows errors
    void load();
    window.addEventListener(MESSAGES_READ_EVENT, load);
    return () => {
      mounted = false;
      window.removeEventListener(MESSAGES_READ_EVENT, load);
    };
  }, [page]);

  return count;
}
