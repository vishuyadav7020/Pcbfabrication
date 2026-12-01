import { data } from "react-router";

// Catch-all: throw a 404 so the root ErrorBoundary renders the "not found" page.
export function clientLoader() {
  throw data(null, { status: 404 });
}

export default function NotFound() {
  return null;
}
