import { useCallback, useEffect, useState } from "react";
import { api } from "./api";

/**
 * GET a path and keep it fresh; `path = null` waits.
 * `loading` is true while `data` still answers an earlier path.
 */
export function useApi<T>(path: string | null) {
  const [state, setState] = useState<{ path?: string; data?: T; error?: string }>({});
  const [version, setVersion] = useState(0);
  useEffect(() => {
    if (!path) return;
    let current = true; // ignore replies to requests that are no longer wanted
    api<T>(path).then(
      (data) => current && setState({ path, data }),
      (error) => current && setState({ path, error: error.message }),
    );
    return () => {
      current = false;
    };
  }, [path, version]);
  const loading = state.path !== path;
  const reload = useCallback(() => setVersion((v) => v + 1), []);
  return { data: state.data, error: loading ? undefined : state.error, loading, reload };
}

export type Account = { id: string; name: string; iban_masked: string | null; opening_balance: string };
export type Category = { id: string; name: string; kind: "income" | "expense" | "transfer" };
