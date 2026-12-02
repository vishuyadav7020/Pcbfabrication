import { useEffect, useState, type ReactNode } from "react";
import { Link, useParams } from "react-router";

import { AddressBlock } from "~/components/account/AddressForm";
import { StatusBadge } from "~/components/account/StatusBadge";
import { MoneyInput, Stars } from "~/components/admin/Crud";
import { DesignPreview } from "~/components/DesignPreview";
import { SpecSummary } from "~/components/SpecSummary";
import { PriceSummary } from "~/components/quote/PriceSummary";
import { api, ApiError } from "~/lib/api";
import { dateTime, shortDate, type OrderDetail } from "~/lib/orders";
import { fileSize, rupees } from "~/lib/quote/format";

type AdminOrder = Omit<OrderDetail, "comments" | "events"> & {
  comments: { id: string; body: string; by: string; author: string | null; is_internal: boolean; at: string; attachment: { name: string; url: string } | null }[];
  events: { from: string; to: string; to_label: string; note: string; by: string; actor: string | null; at: string }[];
  customer: { id: string; email: string; name: string; phone: string; company: string; pay_later_approved: boolean; orders: number };
  revisions: { upload_id: string; filename: string; at: string; note: string; analysis: Record<string, unknown> | null }[];
  fab: { partner_fab_id: string | null; partner_fab: string | null; fab_order_number: string; fab_cost: number | null; fab_expected_date: string | null };
  shipping: { courier_id: string | null; courier: string; tracking_number: string; tracking_url: string; shipping_cost: number | null; shipped_at: string | null };
  payment: { status: string; method: string; paid_at: string | null; reference: string };
  rating: { score: number; notes: string } | null;
  margin: { revenue_ex_gst: number; gst: number; fab_cost: number; fab_cost_is_actual: boolean; shipping_cost: number; shipping_cost_is_actual: boolean; gross_margin: number; margin_pct: number };
  overdue: boolean;
  next_statuses: { value: string; label: string; blocked_by: string[] }[];
};
type Option = { id: string; name: string; is_active: boolean; tracking_url_template?: string; lanes?: string[] };

function Card({ title, children, tone }: { title: string; children: ReactNode; tone?: string }) {
  return (
    <section className={`card space-y-3 p-5 ${tone ?? ""}`}>
      <h2 className="text-lg">{title}</h2>
      {children}
    </section>
  );
}

export default function AdminOrderPage() {
  const { ref } = useParams();
  const [o, setO] = useState<AdminOrder | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [flash, setFlash] = useState<{ ok: boolean; text: string } | null>(null);
  const [fabs, setFabs] = useState<Option[]>([]);
  const [couriers, setCouriers] = useState<Option[]>([]);
  const [fileData, setFileData] = useState<{ data: ArrayBuffer; filename: string } | null>(null);
  const [previewState, setPreviewState] = useState<{ loading: boolean; error: string | null }>({ loading: false, error: null });

  const base = `/api/admin/orders/${ref}`;
  useEffect(() => {
    api<AdminOrder>(`${base}/`).then(setO).catch((e: ApiError) => setErr(e.status === 404 ? "Order not found." : e.message));
    api<Option[]>("/api/admin/fabs/").then(setFabs);
    api<Option[]>("/api/admin/couriers/").then(setCouriers);
  }, [base]);

  async function call(path: string, method: "POST" | "PATCH", body: unknown, ok: string) {
    try {
      setO(await api<AdminOrder>(`${base}/${path}/`, { method, json: body }));
      setFlash({ ok: true, text: ok });
      return true;
    } catch (e) {
      setFlash({ ok: false, text: (e as ApiError).message });
      return false;
    }
  }

  async function preview(uploadId: string) {
    setPreviewState({ loading: true, error: null });
    try {
      const { url } = await api<{ url: string }>(`${base}/files/${uploadId}/`);
      const res = await fetch(url);
      const rev = o?.revisions.find((r) => r.upload_id === uploadId);
      setFileData({ data: await res.arrayBuffer(), filename: rev?.filename ?? "file" });
      setPreviewState({ loading: false, error: null });
    } catch {
      setPreviewState({ loading: false, error: "Couldn't render a preview of these files." });
    }
  }

  async function download(uploadId: string) {
    const { url } = await api<{ url: string }>(`${base}/files/${uploadId}/`);
    window.location.href = url;
  }

  if (err) return <div><p role="alert" className="text-danger">{err}</p><Link to="/admin/orders" className="underline">Back to orders</Link></div>;
  if (!o) return <p role="status" className="text-muted">Loading order…</p>;
  const s = o.spec;
  const current = o.revisions[o.revisions.length - 1];
  const isModel = o.service === "print3d";

  return (
    <div className="space-y-5">
      <Link to="/admin/orders" className="text-sm text-accent-text underline">← Orders</Link>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="spec text-3xl">{o.reference}</h1>
          <p className="text-sm text-muted">Placed {dateTime(o.created_at)} · {o.customer.name || o.customer.email}</p>
        </div>
        <div className="flex items-center gap-2">
          {o.overdue && <span className="spec rounded-full bg-danger/10 px-2.5 py-0.5 text-xs text-danger">overdue</span>}
          <span className={`spec rounded-full px-2.5 py-0.5 text-xs ${o.payment.status === "PAID" ? "bg-ok/15 text-ok" : "bg-copper/15 text-accent-text"}`}>
            {o.payment.status === "PAID" ? "paid" : "unpaid"}
          </span>
          <StatusBadge status={o.status} label={o.status_label} />
        </div>
      </div>
      {flash && <p role="status" className={`rounded-lg p-3 text-sm ${flash.ok ? "bg-ok/10 text-ok" : "bg-danger/10 text-danger"}`}>{flash.text}</p>}

      <div className="grid gap-5 xl:grid-cols-[1.4fr_1fr]">
        <div className="space-y-5">
          <StatusCard o={o} onMove={(to, note) => call("status", "POST", { to, note }, "Status updated.")} />

          <Card title="Files & DFM review">
            <ul className="space-y-2 text-sm">
              {o.revisions.map((r, i) => (
                <li key={r.upload_id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-line p-2.5">
                  <span>
                    <span className="spec font-medium">{r.filename}</span>
                    <span className="block text-xs text-muted">{i === o.revisions.length - 1 ? "current" : `revision ${i + 1}`} · {r.note} · {shortDate(r.at)}</span>
                  </span>
                  <span className="flex gap-2">
                    <button type="button" className="btn btn-outline !min-h-8 !px-2.5 text-xs" onClick={() => preview(r.upload_id)}>Preview</button>
                    <button type="button" className="btn btn-outline !min-h-8 !px-2.5 text-xs" onClick={() => download(r.upload_id)}>Download</button>
                  </span>
                </li>
              ))}
            </ul>
            {current?.analysis && (
              <dl className="spec grid grid-cols-3 gap-x-4 gap-y-1 rounded-lg bg-surface-2 p-3 text-xs">
                {(isModel
                  ? (["x_mm", "y_mm", "z_mm", "volume_cm3", "surface_cm2", "watertight"] as const)
                  : (["copper_layers", "width_mm", "height_mm", "holes", "min_drill_mm", "min_trace_mm"] as const)
                ).map((k) => (
                  <div key={k}><dt className="text-muted">{k.replace(/_/g, " ")}</dt><dd>{String(current.analysis![k] ?? "—")}</dd></div>
                ))}
              </dl>
            )}
            {(fileData || previewState.loading || previewState.error) && (
              <DesignPreview
                kind={isModel ? "model" : "gerber"}
                data={fileData?.data ?? null}
                filename={fileData?.filename ?? ""}
                spec={s}
                loading={previewState.loading}
                error={previewState.error}
                dims={isModel && current?.analysis ? { x: Number(current.analysis.x_mm), y: Number(current.analysis.y_mm), z: Number(current.analysis.z_mm) } : null}
              />
            )}
          </Card>

          <CommentsCard o={o} base={base} onPost={(body) => call("comments", "POST", body, "Comment added.")} />

          <Card title="History">
            <ol className="space-y-2.5 border-l-2 border-line pl-4 text-sm">
              {[...o.events].reverse().map((e, i) => (
                <li key={i}>
                  <p className="font-medium">{e.from === e.to ? e.note : e.to_label}</p>
                  <p className="text-xs text-muted">{dateTime(e.at)} · {e.actor ?? e.by.toLowerCase()}</p>
                  {e.note && e.from !== e.to && <p className="text-muted">{e.note}</p>}
                </li>
              ))}
            </ol>
          </Card>
        </div>

        <div className="space-y-5">
          <MarginCard m={o.margin} />
          <PaymentCard o={o} onSave={(paid, reference) => call("payment", "POST", { paid, reference }, paid ? "Payment recorded." : "Payment marked as not received.")} />
          <FabCard o={o} fabs={fabs} onSave={(body) => call("fab", "PATCH", body, "Fabrication details saved.")}
                   onRate={(score, notes) => call("rating", "POST", { score, notes }, "Batch rated.")} />
          <ShippingCard o={o} couriers={couriers} onSave={(body) => call("shipping", "PATCH", body, "Shipping details saved.")} />

          <Card title="Order">
            <SpecSummary rows={o.summary} />
            <p className="spec text-sm">dispatch est. {o.dispatch_estimate ? shortDate(o.dispatch_estimate) : "—"}</p>
            {o.customer_notes && <p className="rounded bg-surface-2 p-2 text-sm">Customer note: “{o.customer_notes}”</p>}
            <PriceSummary result={o.price} pending={false} error={null} unit={o.service === "print3d" ? "part" : "board"} />
          </Card>

          <Card title="Customer">
            <p className="text-sm"><span className="font-medium">{o.customer.name || "—"}</span> · {o.customer.email}<br />{o.customer.phone} {o.customer.company && `· ${o.customer.company}`}</p>
            <p className="text-xs text-muted">{o.customer.orders} order(s){o.customer.pay_later_approved ? " · approved for pay later" : ""}</p>
            <div className="grid gap-4 sm:grid-cols-2">
              <div><h3 className="mb-1 text-sm font-semibold">Delivery</h3><AddressBlock a={o.shipping_address} /></div>
              <div><h3 className="mb-1 text-sm font-semibold">Billing</h3><AddressBlock a={o.billing_address} />{o.gstin && <p className="spec mt-1 text-sm">GSTIN {o.gstin}</p>}</div>
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}

function StatusCard({ o, onMove }: { o: AdminOrder; onMove: (to: string, note: string) => Promise<boolean> }) {
  const [note, setNote] = useState("");
  if (!o.next_statuses.length) return <Card title="Status"><p className="text-sm text-muted">This order is closed: no further status changes.</p></Card>;
  return (
    <Card title="Move order to…" tone="border-brand/40">
      <label htmlFor="st-note" className="field-label">Note (shown in the history)</label>
      <input id="st-note" className="field" value={note} onChange={(e) => setNote(e.target.value)} placeholder="Optional, e.g. “Sent to fab, ETA 10 Dec”" />
      <div className="flex flex-wrap gap-2">
        {o.next_statuses.map((n) => (
          <button key={n.value} type="button" title={n.blocked_by.join(" ")} disabled={n.blocked_by.length > 0}
                  className={`btn !min-h-9 ${n.value === "CANCELLED" || n.value === "REFUNDED" ? "btn-outline text-danger" : "btn-primary"}`}
                  onClick={async () => {
                    if ((n.value === "CANCELLED" || n.value === "REFUNDED") && !window.confirm(`Mark ${o.reference} as ${n.label.toLowerCase()}?`)) return;
                    if (await onMove(n.value, note)) setNote("");
                  }}>
            {n.label}
          </button>
        ))}
      </div>
      {o.next_statuses.some((n) => n.blocked_by.length) && (
        <ul className="space-y-0.5 text-xs text-muted">
          {o.next_statuses.filter((n) => n.blocked_by.length).map((n) => <li key={n.value}>{n.label}: {n.blocked_by.join(" ")}</li>)}
        </ul>
      )}
    </Card>
  );
}

function CommentsCard({ o, base, onPost }: { o: AdminOrder; base: string; onPost: (b: unknown) => Promise<boolean> }) {
  const [body, setBody] = useState("");
  const [internal, setInternal] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  async function submit() {
    setBusy(true);
    setErr(null);
    try {
      let attachment: { attachment_key?: string; attachment_name?: string } = {};
      if (file) {
        if (file.size > 5 * 1024 * 1024) throw new ApiError("Screenshots must be 5 MB or smaller.", 400);
        const up = await api<{ key: string; upload: { url: string; fields: Record<string, string> } }>(`${base}/attachments/`,
          { json: { filename: file.name, content_type: file.type, size: file.size } });
        const form = new FormData();
        Object.entries(up.upload.fields).forEach(([k, v]) => form.append(k, v));
        form.append("file", file);
        const r = await fetch(up.upload.url, { method: "POST", body: form });
        if (!r.ok) throw new ApiError("Screenshot upload failed.", r.status);
        attachment = { attachment_key: up.key, attachment_name: file.name };
      }
      if (await onPost({ body, is_internal: internal, ...attachment })) {
        setBody("");
        setFile(null);
        setInternal(false);
      }
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : "Couldn't post the comment.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card title="DFM comments & messages">
      <ul className="space-y-2.5">
        {o.comments.length === 0 && <li className="text-sm text-muted">No comments yet.</li>}
        {o.comments.map((c) => (
          <li key={c.id} className={`rounded-lg p-3 text-sm ${c.is_internal ? "border border-dashed border-copper/60 bg-copper/5" : c.by === "CUSTOMER" ? "bg-surface-2" : "border border-line"}`}>
            <p className="text-xs text-muted">
              {c.by === "CUSTOMER" ? "Customer" : c.author ?? "Staff"} · {dateTime(c.at)}
              {c.is_internal && <span className="spec ml-2 text-accent-text">internal: not shown to customer</span>}
            </p>
            <p className="mt-1 whitespace-pre-line">{c.body}</p>
            {c.attachment && <a href={c.attachment.url} target="_blank" rel="noopener noreferrer" className="mt-1 inline-block text-accent-text underline">📎 {c.attachment.name}</a>}
          </li>
        ))}
      </ul>
      <div className="space-y-2 border-t border-line pt-3">
        <label htmlFor="cm-body" className="field-label">Add a comment</label>
        <textarea id="cm-body" className="field min-h-24" value={body} onChange={(e) => setBody(e.target.value)} placeholder="Explain the issue and how to fix it, e.g. which layer and coordinates." />
        <div className="flex flex-wrap items-center gap-4">
          <label className="text-sm">
            <span className="sr-only">Attach screenshot</span>
            <input type="file" accept="image/png,image/jpeg,image/webp" className="text-sm file:mr-2 file:rounded file:border file:border-line file:bg-surface file:px-2 file:py-1"
                   onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
          </label>
          {file && <span className="text-xs text-muted">{fileSize(file.size)}</span>}
          <label className="flex items-center gap-2 text-sm"><input type="checkbox" className="h-4 w-4 accent-[var(--brand)]" checked={internal} onChange={(e) => setInternal(e.target.checked)} /> Internal note (staff only)</label>
        </div>
        {err && <p role="alert" className="text-sm text-danger">{err}</p>}
        <button type="button" className="btn btn-primary !min-h-9" disabled={busy || body.trim().length < 2} onClick={submit}>{busy ? "Posting…" : internal ? "Add internal note" : "Send to customer"}</button>
      </div>
    </Card>
  );
}

function MarginCard({ m }: { m: AdminOrder["margin"] }) {
  const row = (label: string, v: number, sub?: string) => (
    <div className="flex justify-between gap-3"><dt className="text-muted">{label}{sub && <span className="ml-1 text-xs">({sub})</span>}</dt><dd className="spec">{rupees(v)}</dd></div>
  );
  return (
    <Card title="Margin">
      <dl className="space-y-1 text-sm">
        {row("Customer price excl. GST", m.revenue_ex_gst)}
        {row("− Fab cost", m.fab_cost, m.fab_cost_is_actual ? "actual" : "estimate from rate card")}
        {row("− Shipping cost", m.shipping_cost, m.shipping_cost_is_actual ? "actual" : "estimate = charged")}
      </dl>
      <div className="flex items-end justify-between border-t-2 border-fg pt-2">
        <span className="font-semibold">Gross margin</span>
        <span className={`spec text-xl font-medium ${m.gross_margin < 0 ? "text-danger" : ""}`}>{rupees(m.gross_margin)} <span className="text-sm text-muted">{m.margin_pct}%</span></span>
      </div>
      <p className="text-xs text-muted">GST collected ({rupees(m.gst)}) is excluded. Enter the actual fab and courier costs below for a true margin.</p>
    </Card>
  );
}

function PaymentCard({ o, onSave }: { o: AdminOrder; onSave: (paid: boolean, ref: string) => Promise<boolean> }) {
  const [ref, setRef] = useState(o.payment.reference);
  const paid = o.payment.status === "PAID";
  return (
    <Card title="Payment">
      <p className="text-sm">{o.payment_method_label} · {paid ? <span className="text-ok">received {o.payment.paid_at ? shortDate(o.payment.paid_at) : ""}{o.payment.reference ? ` · ref ${o.payment.reference}` : ""}</span> : <span className="text-accent-text">not received</span>}</p>
      {!paid ? (
        <div className="flex flex-wrap items-end gap-2">
          <div className="grow"><label htmlFor="pay-ref" className="field-label">Bank reference / UTR</label><input id="pay-ref" className="field spec" value={ref} onChange={(e) => setRef(e.target.value)} /></div>
          <button type="button" className="btn btn-primary" onClick={() => onSave(true, ref)}>Mark as paid</button>
        </div>
      ) : (
        <button type="button" className="text-sm text-danger underline" onClick={() => window.confirm("Mark payment as NOT received?") && onSave(false, "")}>Undo: mark as not received</button>
      )}
    </Card>
  );
}

function FabCard({ o, fabs, onSave, onRate }: { o: AdminOrder; fabs: Option[]; onSave: (b: unknown) => Promise<boolean>; onRate: (s: number, n: string) => Promise<boolean> }) {
  const [f, setF] = useState(o.fab);
  const [score, setScore] = useState(o.rating?.score ?? 0);
  const [notes, setNotes] = useState(o.rating?.notes ?? "");
  useEffect(() => setF(o.fab), [o.fab]);
  const options = fabs.filter((x) => x.is_active || x.id === o.fab.partner_fab_id);
  const canRate = ["QC_INSPECTION", "SHIPPED", "DELIVERED", "REFUNDED"].includes(o.status) && o.fab.partner_fab_id;
  return (
    <Card title="Fabrication">
      <div className="grid gap-3 sm:grid-cols-2">
        <div className="sm:col-span-2">
          <label htmlFor="fab-sel" className="field-label">Partner fab</label>
          <select id="fab-sel" className="field" value={f.partner_fab_id ?? ""} onChange={(e) => setF({ ...f, partner_fab_id: e.target.value || null })}>
            <option value="">Not assigned</option>
            {options.map((x) => <option key={x.id} value={x.id}>{x.name}{x.lanes && !x.lanes.includes(String(o.spec.technology ?? o.spec.lane)) ? ` (doesn't serve ${String(o.spec.technology ?? o.spec.lane)})` : ""}</option>)}
          </select>
          {fabs.length === 0 && <p className="mt-1 text-xs text-muted">No partner fabs yet. <Link to="/admin/fabs" className="underline">Add one</Link>.</p>}
        </div>
        <div><label htmlFor="fab-no" className="field-label">Fab order number</label><input id="fab-no" className="field spec" value={f.fab_order_number} onChange={(e) => setF({ ...f, fab_order_number: e.target.value })} /></div>
        <div><label htmlFor="fab-date" className="field-label">Expected from fab</label><input id="fab-date" type="date" className="field" value={f.fab_expected_date ?? ""} onChange={(e) => setF({ ...f, fab_expected_date: e.target.value || null })} /></div>
        <div className="sm:col-span-2"><MoneyInput id="fab-cost" label="Fab cost (what the fab charges us)" value={f.fab_cost} onChange={(v) => setF({ ...f, fab_cost: v })} /></div>
      </div>
      <button type="button" className="btn btn-primary !min-h-9" onClick={() => onSave({ partner_fab_id: f.partner_fab_id, fab_order_number: f.fab_order_number, fab_cost: f.fab_cost, fab_expected_date: f.fab_expected_date })}>Save fabrication details</button>
      {canRate && (
        <div className="space-y-2 border-t border-line pt-3">
          <p className="text-sm font-semibold">Rate this batch {o.rating && <span className="font-normal"><Stars value={o.rating.score} /></span>}</p>
          <div className="flex gap-1" role="radiogroup" aria-label="Quality score">
            {[1, 2, 3, 4, 5].map((n) => (
              <button key={n} type="button" role="radio" aria-checked={score === n} aria-label={`${n} star${n > 1 ? "s" : ""}`}
                      className={`text-2xl ${n <= score ? "text-copper" : "text-line"}`} onClick={() => setScore(n)}>★</button>
            ))}
          </div>
          <textarea className="field min-h-16" aria-label="Rating notes" placeholder="Finish, registration, e-test results, packaging…" value={notes} onChange={(e) => setNotes(e.target.value)} />
          <button type="button" className="btn btn-outline !min-h-9" disabled={!score} onClick={() => onRate(score, notes)}>Save rating</button>
        </div>
      )}
    </Card>
  );
}

function ShippingCard({ o, couriers, onSave }: { o: AdminOrder; couriers: Option[]; onSave: (b: unknown) => Promise<boolean> }) {
  const [courierId, setCourierId] = useState(o.shipping.courier_id ?? "");
  const [tracking, setTracking] = useState(o.shipping.tracking_number);
  const [cost, setCost] = useState<number | null>(o.shipping.shipping_cost);
  useEffect(() => {
    setCourierId(o.shipping.courier_id ?? "");
    setTracking(o.shipping.tracking_number);
    setCost(o.shipping.shipping_cost);
  }, [o.shipping]);
  const options = couriers.filter((c) => c.is_active || c.id === o.shipping.courier_id);
  const selected = couriers.find((c) => c.id === courierId);
  const previewUrl = selected?.tracking_url_template && tracking ? selected.tracking_url_template.replace("{tracking}", encodeURIComponent(tracking.trim())) : "";
  return (
    <Card title="Shipping">
      <div className="grid gap-3 sm:grid-cols-2">
        <div>
          <label htmlFor="cr-sel" className="field-label">Courier</label>
          <select id="cr-sel" className="field" value={courierId} onChange={(e) => setCourierId(e.target.value)}>
            <option value="">Choose…</option>
            {options.map((c) => <option key={c.id} value={c.id}>{c.name}{!c.is_active ? " (removed)" : ""}</option>)}
          </select>
          <p className="mt-1 text-xs text-muted"><Link to="/admin/couriers" className="underline">Add or remove couriers</Link></p>
        </div>
        <div><label htmlFor="cr-no" className="field-label">Tracking number</label><input id="cr-no" className="field spec" value={tracking} onChange={(e) => setTracking(e.target.value)} /></div>
        <div className="sm:col-span-2"><MoneyInput id="cr-cost" label="Actual courier cost (for margin)" value={cost} onChange={setCost} /></div>
      </div>
      {selected && !selected.tracking_url_template && <p className="text-xs text-accent-text">{selected.name} has no tracking link template, so customers will see the number only.</p>}
      {previewUrl && <p className="text-xs text-muted">Customer link: <a className="spec break-all underline" href={previewUrl} target="_blank" rel="noopener noreferrer">{previewUrl}</a></p>}
      <button type="button" className="btn btn-primary !min-h-9" onClick={() => onSave({ courier_id: courierId || null, tracking_number: tracking, shipping_cost: cost })}>Save shipping details</button>
      {o.shipping.shipped_at && <p className="text-xs text-muted">Shipped {dateTime(o.shipping.shipped_at)}</p>}
    </Card>
  );
}
