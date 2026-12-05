import { useCallback, useEffect, useState } from "react";
import { api } from "./api";

/** GET a path and keep it fresh; `path = null` waits. */
export function useApi<T>(path: string | null) {
  const [state, setState] = useState<{ data?: T; error?: string }>({});
  const [version, setVersion] = useState(0);
  useEffect(() => {
    if (!path) return;
    let current = true; // ignore replies to requests that are no longer wanted
    api<T>(path).then(
      (data) => current && setState({ data }),
      (error) => current && setState({ error: error.message }),
    );
    return () => {
      current = false;
    };
  }, [path, version]);
  return { ...state, reload: useCallback(() => setVersion((v) => v + 1), []) };
}

export type Account = { id: string; name: string; iban_masked: string | null; opening_balance: string };
export type Category = { id: string; name: string; kind: "income" | "expense" | "transfer" };
