import { useEffect, useState } from "react";

import { api } from "./api";

/**
 * Show `initial` (prerendered/seed content) immediately, then replace it with
 * the latest data from the API once the page is running in the browser.
 * Admin edits therefore appear without a rebuild, and pages still work if the
 * API is unreachable.
 */
export function useLive<T>(path: string, initial: T): { data: T; live: boolean } {
  const [state, setState] = useState({ data: initial, live: false });
  useEffect(() => {
    let cancelled = false;
    api<T>(path)
      .then((data) => !cancelled && setState({ data, live: true }))
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [path]);
  return state;
}
