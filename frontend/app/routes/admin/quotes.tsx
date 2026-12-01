import { useEffect, useState } from "react";

import { MoneyInput } from "~/components/admin/Crud";
import { api, ApiError } from "~/lib/api";
import { dateTime } from "~/lib/orders";
import { rupees } from "~/lib/quote/format";

type MQ = { id: string; reference: string; status: string; email: string; reasons: string[]; notes: string; created_at: string;
  spec: Record<string, string | number | boolean>; analysis: Record<string, unknown> | null;
  manual: null | { goods_amount: number; dispatch_days: number; priced_by: string } };

function PriceForm({ q, onDone }: { q: MQ; onDone: (link: string, total: number) => void }) {
  const [goods, setGoods] = useState<number | null>(q.manual?.goods_amount ?? null);
  const [cost, setCost] = useState<number | null>(null);
  const [days, setDays] = useState(q.manual?.dispatch_days ?? 10);
  const [label, setLabel] = useState("");
  const [err, setErr] = useState<string | null>(null);
  async function submit() {
    if (!goods) { setErr("Enter the price."); return; }
    try {
      const r = await api<{ customer_link: string; total: number }>(`/api/admin/quotes/${q.id}/manual-price/`,
        { json: { goods_amount: goods, cost_estimate: cost ?? 0, dispatch_days: days, label } });
      onDone(r.customer_link, r.total);
    } catch (e) { setErr((e as ApiError).message); }
  }
  return (
    <div className="mt-4 grid gap-3 border-t border-line pt-4 sm:grid-cols-2">
      <MoneyInput id={`g-${q.id}`} label="Price to customer (excl. GST & shipping)" value={goods} onChange={setGoods} hint="Includes your margin. GST and shipping are added automatically." />
      <MoneyInput id={`c-${q.id}`} label="Expected fab cost (optional)" value={cost} onChange={setCost} hint="For the margin view." />
      <div><label htmlFor={`d-${q.id}`} className="field-label">Dispatch in (working days)</label><input id={`d-${q.id}`} type="number" min={1} max={90} className="field spec" value={days} onChange={(e) => setDays(Number(e.target.value))} /></div>
      <div><label htmlFor={`l-${q.id}`} className="field-label">Line description (optional)</label><input id={`l-${q.id}`} className="field" value={label} onChange={(e) => setLabel(e.target.value)} placeholder="Auto-generated if empty" /></div>
      {err && <p role="alert" className="text-sm text-danger sm:col-span-2">{err}</p>}
      <div className="sm:col-span-2"><button type="button" className="btn btn-primary" onClick={submit}>Save price &amp; get customer link</button></div>
    </div>
  );
}

export default function ManualQuotes() {
  const [all, setAll] = useState(false);
  const [rows, setRows] = useState<MQ[] | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const [done, setDone] = useState<Record<string, { link: string; total: number }>>({});
  const load = () => api<MQ[]>(`/api/admin/quotes/manual/${all ? "?show=all" : ""}`).then(setRows);
  useEffect(() => { load(); }, [all]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl">Manual quotes</h1>
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" className="h-4 w-4 accent-[var(--brand)]" checked={all} onChange={(e) => setAll(e.target.checked)} /> Include already priced</label>
      </div>
      <p className="max-w-2xl text-sm text-muted">Requests the instant quote couldn't price. Enter a price and send the customer the link (automatic emails come later).</p>
      {!rows ? <p role="status" className="text-muted">Loading…</p> : rows.length === 0 ? <p className="card border-dashed p-8 text-center text-muted">No manual quotes waiting.</p> : (
        <ul className="space-y-3">
          {rows.map((q) => {
            const s = q.spec;
            const result = done[q.id];
            return (
              <li key={q.id} className="card p-4">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <p><span className="spec font-semibold">{q.reference}</span> <span className="text-sm text-muted">· {q.email || "no email"} · {dateTime(q.created_at)}</span></p>
                    <p className="spec mt-1 text-sm">{String(s.layers)}L · {String(s.width_mm)} × {String(s.height_mm)} mm · qty {String(s.quantity)} · {String(s.thickness_mm)} mm · {String(s.finish)} · {String(s.mask_colour)} · {String(s.lane)} · pin {String(s.pincode ?? "—")}</p>
                  </div>
                  {q.status === "MANUAL_PRICED" && <span className="spec rounded-full bg-ok/15 px-2 py-0.5 text-xs text-ok">priced by {q.manual?.priced_by}</span>}
                </div>
                <ul className="mt-2 list-disc pl-5 text-sm text-accent-text">{q.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
                {q.notes && <p className="mt-2 rounded bg-surface-2 p-2 text-sm">“{q.notes}”</p>}
                {result ? (
                  <div role="status" className="mt-3 rounded-lg border border-ok/40 bg-ok/10 p-3 text-sm">
                    Priced at <strong className="spec">{rupees(result.total)}</strong> incl. GST and shipping. Send this link to the customer:
                    <span className="spec mt-1 block break-all">{window.location.origin}{result.link}</span>
                    <button type="button" className="btn btn-outline mt-2 !min-h-9" onClick={() => navigator.clipboard?.writeText(window.location.origin + result.link)}>Copy link</button>
                  </div>
                ) : open === q.id ? (
                  <PriceForm q={q} onDone={(link, total) => { setDone((d) => ({ ...d, [q.id]: { link, total } })); setOpen(null); }} />
                ) : (
                  <button type="button" className="btn btn-primary mt-3 !min-h-9" onClick={() => setOpen(q.id)}>{q.status === "MANUAL_PRICED" ? "Re-price" : "Enter price"}</button>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
