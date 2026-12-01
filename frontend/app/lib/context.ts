import { useOutletContext } from "react-router";

import type { Site } from "./seed";

export function useSite(): Site {
  return useOutletContext<{ site: Site }>().site;
}
