import { STATUS_TONE } from "~/lib/orders";

export function StatusBadge({ status, label }: { status: string; label: string }) {
  return <span className={`spec inline-block rounded-full px-2.5 py-0.5 text-xs font-medium ${STATUS_TONE[status] ?? "bg-surface-2"}`}>{label}</span>;
}
