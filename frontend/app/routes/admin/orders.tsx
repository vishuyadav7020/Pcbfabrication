import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router";

import { StatusBadge } from "~/components/account/StatusBadge";
import { api, ApiError } from "~/lib/api";
import { shortDate, type OrderSummary } from "~/lib/orders";
import { rupees } from "~/lib/quote/format";

type Row = OrderSummary & { customer: string; partner_fab: string | null; overdue: boolean; gross_margin: number; margin_pct: number; margin_is_estimate: boolean };

const FILTERS = [
  ["", "All"], ["PENDING_DFM", "Awaiting DFM"], ["DFM_ISSUES", "DFM issues"], ["APPROVED", "Approved"],
  ["IN_FABRICATION", "In fabrication"], ["QC_INSPECTION", "Inspection"], ["SHIPPED", "Shipped"], ["DELIVERED", "Delivered"],
  ["OVERDUE", "Overdue"], ["UNPAID", "Unpaid"], ["CANCELLED", "Cancelled"],
];

export default function Orders() {
  const [params, setParams] = useSearchParams();
  const status = params.get("status") ?? "";
  const q = params.get("q") ?? "";
  const [search, setSearch] = useState(q);
  const [data, setData] = useState<{ count: number; results: Row[] } | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    setData(null);
    const qs = new URLSearchParams({ ...(status && { status }), ...(q && { q }) });
    api<{ count: number; results: Row[] }>(`/api/admin/orders/?${qs}`).then(setData).catch((e: ApiError) => setErr(e.message));
  }, [status, q]);

  const csv = `/api/admin/orders.csv${status && !["OVERDUE", "UNPAID"].includes(status) ? `?status=${status}` : ""}`;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h1 className="text-2xl">Orders</h1>
        <a href={csv} className="btn btn-outline" download>Export CSV</a>
      </div>
      <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); setParams({ ...(status && { status }), ...(search && { q: search }) }); }}>
        <label htmlFor="order-q" className="sr-only">Search orders</label>
        <input id="order-q" className="field max-w-sm" placeholder="Order number, customer email or fab order no." value={search} onChange={(e) => setSearch(e.target.value)} />
        <button className="btn btn-outline" type="submit">Search</button>
      </form>
      <div className="flex flex-wrap gap-1.5" role="group" aria-label="Filter by status">
        {FILTERS.map(([v, l]) => (
          <button key={v} type="button" aria-pressed={status === v}
                  onClick={() => setParams({ ...(v && { status: v }), ...(q && { q }) })}
                  className={`rounded-full border px-3 py-1 text-sm ${status === v ? "border-brand bg-brand text-brand-fg" : "border-line hover:border-accent"}`}>
            {l}
          </button>
        ))}
      </div>
      {err && <p role="alert" className="text-danger">{err}</p>}
      {!data ? <p role="status" className="text-muted">Loading…</p> : data.results.length === 0 ? (
        <p className="card border-dashed p-8 text-center text-muted">No orders match.</p>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-line">
          <table className="w-full min-w-[54rem] bg-surface text-left text-sm">
            <thead className="bg-surface-2">
              <tr>
                {["Order", "Customer", "Board", "Total", "Margin", "Fab", "Dispatch", "Status"].map((h) => <th key={h} scope="col" className="px-3 py-2.5 font-semibold">{h}</th>)}
              </tr>
            </thead>
            <tbody>
              {data.results.map((o) => (
                <tr key={o.reference} className="border-t border-line">
                  <td className="px-3 py-2.5"><Link to={`/admin/orders/${o.reference}`} className="spec font-semibold text-accent-text underline">{o.reference}</Link>
                    <span className="block text-xs text-muted">{shortDate(o.created_at)}</span></td>
                  <td className="px-3 py-2.5">{o.customer}{o.payment_status === "PENDING" && o.status !== "CANCELLED" && <span className="block text-xs text-accent-text">unpaid</span>}</td>
                  <td className="spec px-3 py-2.5 text-xs">{o.layers}L · {o.size}<br />qty {o.quantity} · {o.lane}</td>
                  <td className="spec px-3 py-2.5">{rupees(o.total)}</td>
                  <td className="spec px-3 py-2.5">{rupees(o.gross_margin)}<span className="block text-xs text-muted">{o.margin_pct}%{o.margin_is_estimate ? " est." : ""}</span></td>
                  <td className="px-3 py-2.5">{o.partner_fab ?? <span className="text-muted">—</span>}</td>
                  <td className={`spec px-3 py-2.5 text-xs ${o.overdue ? "font-semibold text-danger" : ""}`}>{o.dispatch_estimate ? shortDate(o.dispatch_estimate) : "—"}{o.overdue && <span className="block">overdue</span>}</td>
                  <td className="px-3 py-2.5"><StatusBadge status={o.status} label={o.status_label} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {data && <p className="text-sm text-muted">{data.count} order(s)</p>}
    </div>
  );
}
