import { useEffect, useState } from "react";
import { Link } from "react-router";

import { StatusBadge } from "~/components/account/StatusBadge";
import { api, ApiError } from "~/lib/api";
import { shortDate, type OrderSummary } from "~/lib/orders";
import { rupees } from "~/lib/quote/format";

type Row = OrderSummary & { customer: string };
type Dash = {
  new_today: number; awaiting_dfm: number; waiting_on_customer: number; unpaid: number;
  by_status: { status: string; label: string; count: number }[];
  revenue_month_ex_gst: number; revenue_month_paid_ex_gst: number; orders_month: number;
  overdue: Row[]; recent: Row[]; manual_quotes_waiting: number; unread_messages: number;
  rate_card_placeholder: boolean; rate_card_version: number | null;
};

function Tile({ label, value, to, tone }: { label: string; value: string | number; to?: string; tone?: string }) {
  const body = (
    <>
      <p className="text-sm text-muted">{label}</p>
      <p className={`spec mt-1 text-3xl font-medium ${tone ?? ""}`}>{value}</p>
    </>
  );
  return to ? <Link to={to} className="card block p-4 hover:border-accent">{body}</Link> : <div className="card p-4">{body}</div>;
}

function OrderRows({ rows }: { rows: Row[] }) {
  return (
    <ul className="divide-y divide-line">
      {rows.map((o) => (
        <li key={o.reference}>
          <Link to={`/admin/orders/${o.reference}`} className="flex flex-wrap items-center justify-between gap-2 py-2.5 hover:text-accent-text">
            <span className="flex items-center gap-2">
              <span className="spec font-semibold">{o.reference}</span>
              <StatusBadge status={o.status} label={o.status_label} />
            </span>
            <span className="text-sm text-muted">{o.customer} · {rupees(o.total)} · {shortDate(o.created_at)}</span>
          </Link>
        </li>
      ))}
    </ul>
  );
}

export default function Dashboard() {
  const [d, setD] = useState<Dash | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    api<Dash>("/api/admin/dashboard/").then(setD).catch((e: ApiError) => setErr(e.message));
  }, []);
  if (err) return <p role="alert" className="text-danger">{err}</p>;
  if (!d) return <p role="status" className="text-muted">Loading dashboard…</p>;
  const month = new Date().toLocaleDateString("en-IN", { month: "long" });
  return (
    <div className="space-y-6">
      <h1 className="text-2xl">Dashboard</h1>
      {d.rate_card_placeholder && (
        <p role="alert" className="rounded-lg border border-copper/60 bg-copper/10 p-3 text-sm">
          <strong>Placeholder rates are live.</strong> The active rate card (v{d.rate_card_version}) contains fake numbers.{" "}
          <Link to="/admin/ratecard" className="underline">Enter real rates</Link> before taking orders.
        </p>
      )}
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Tile label="New orders today" value={d.new_today} to="/admin/orders" />
        <Tile label="Awaiting DFM review" value={d.awaiting_dfm} to="/admin/orders?status=PENDING_DFM" tone={d.awaiting_dfm ? "text-accent-text" : ""} />
        <Tile label="Overdue" value={d.overdue.length} to="/admin/orders?status=OVERDUE" tone={d.overdue.length ? "text-danger" : ""} />
        <Tile label="Awaiting payment" value={d.unpaid} to="/admin/orders?status=UNPAID" />
        <Tile label={`Revenue in ${month} (excl. GST)`} value={rupees(d.revenue_month_ex_gst)} />
        <Tile label={`Paid in ${month}`} value={rupees(d.revenue_month_paid_ex_gst)} />
        <Tile label="Manual quotes waiting" value={d.manual_quotes_waiting} to="/admin/quotes" tone={d.manual_quotes_waiting ? "text-accent-text" : ""} />
        <Tile label="Unhandled messages" value={d.unread_messages} to="/admin/messages" />
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="card p-5">
          <h2 className="text-lg">Orders by status</h2>
          <ul className="mt-3 space-y-2">
            {d.by_status.map((s) => {
              const max = Math.max(1, ...d.by_status.map((x) => x.count));
              return (
                <li key={s.status}>
                  <Link to={`/admin/orders?status=${s.status}`} className="grid grid-cols-[9rem_1fr_2rem] items-center gap-3 text-sm hover:text-accent-text">
                    <span className="truncate">{s.label}</span>
                    <span className="h-2 rounded-full bg-surface-2"><span className="block h-2 rounded-full bg-brand" style={{ width: `${(s.count / max) * 100}%` }} /></span>
                    <span className="spec text-right">{s.count}</span>
                  </Link>
                </li>
              );
            })}
          </ul>
        </section>
        <section className="card p-5">
          <h2 className="text-lg">Overdue orders</h2>
          {d.overdue.length ? <OrderRows rows={d.overdue} /> : <p className="mt-2 text-sm text-muted">Nothing overdue. 👍</p>}
          <h2 className="mt-6 text-lg">Latest orders</h2>
          {d.recent.length ? <OrderRows rows={d.recent} /> : <p className="mt-2 text-sm text-muted">No orders yet.</p>}
        </section>
      </div>
    </div>
  );
}
