import { useCallback, useEffect, useState } from "react";
import { authFetch } from "./authFetch";

type ApiState<T> = { url: string; data: T | null; error: string | null };

/** GET a URL with the signed-in user's token; loads again when the URL changes or on reload(). */
export function useApi<T>(url: string) {
  const [state, setState] = useState<ApiState<T> | null>(null);
  const [reloads, setReloads] = useState(0);
  const reload = useCallback(() => setReloads((count) => count + 1), []);

  useEffect(() => {
    let mounted = true;
    authFetch<T>(url)
      .then((data) => mounted && setState({ url, data, error: null }))
      .catch((err: Error) => mounted && setState({ url, data: null, error: err.message }));
    return () => { mounted = false; };
  }, [url, reloads]);

  const current = state?.url === url ? state : null;
  return { data: current?.data ?? null, error: current?.error ?? null, loading: current === null, reload };
}
