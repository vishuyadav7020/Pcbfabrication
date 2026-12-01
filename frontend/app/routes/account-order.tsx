import { useEffect, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router";

import { AddressBlock } from "~/components/account/AddressForm";
import { StatusBadge } from "~/components/account/StatusBadge";
import { Dropzone } from "~/components/quote/Dropzone";
import { PriceSummary } from "~/components/quote/PriceSummary";
import { api, ApiError } from "~/lib/api";
import { useAuth } from "~/lib/auth";
import { TIMELINE, dateTime, shortDate, timelineIndex, type OrderDetail } from "~/lib/orders";
import { longDate } from "~/lib/quote/format";
import { uploadGerbers } from "~/lib/quote/upload";

export const meta = ({ params }: { params: { ref?: string } }) => [
  { title: `Order ${params.ref ?? ""} · Tamric PCBs` },
  { name: "robots", content: "noindex" },
];

const FINISH: Record<string, string> = { HASL_LF: "HASL lead-free", ENIG: "ENIG" };

export default function OrderPage() {
  const { ref } = useParams();
  const [params] = useSearchParams();
  const justPlaced = params.get("placed") === "1";
  const navigate = useNavigate();
  const { user, loading } = useAuth();
  const [order, setOrder] = useState<OrderDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [comment, setComment] = useState("");
  const [reup, setReup] = useState<{ pct: number; msg: string } | null>(null);

  useEffect(() => {
    if (!loading && !user) navigate(`/login?next=/account/orders/${ref}`, { replace: true });
  }, [loading, user, navigate, ref]);

  useEffect(() => {
    if (!user) return;
    api<OrderDetail>(`/api/orders/${ref}/`)
      .then(setOrder)
      .catch((e: ApiError) => setError(e.status === 404 ? "We couldn't find that order on your account." : e.message));
  }, [user, ref]);

  async function act(path: string, body?: unknown, confirmText?: string) {
    if (confirmText && !window.confirm(confirmText)) return;
    setBusy(true);
    setActionError(null);
    try {
      setOrder(await api<OrderDetail>(`/api/orders/${ref}/${path}/`, { json: body ?? {} }));
      return true;
    } catch (e) {
      setActionError(e instanceof ApiError ? e.message : "Something went wrong. Please try again.");
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function onReupload(file: File) {
    setReup({ pct: 0, msg: "Uploading…" });
    setActionError(null);
    try {
      const { upload, token } = await uploadGerbers(file, (pct) => setReup({ pct, msg: pct >= 100 ? "Reading files…" : "Uploading…" }));
      if (upload.status !== "READY") throw new ApiError(upload.error ?? "Couldn't read the files.", 422);
      await act("reupload", { upload_id: upload.id, upload_token: token });
      setReup(null);
    } catch (e) {
      setReup(null);
      setActionError(e instanceof ApiError ? e.message : "Upload failed. Please try again.");
    }
  }

  async function reorder() {
    setBusy(true);
    try {
      const r = await api<{ quote_id: string; key: string; status: string }>(`/api/orders/${ref}/reorder/`, { method: "POST" });
      navigate(r.status === "PRICED" ? `/checkout/${r.quote_id}?key=${r.key}` : `/quote/saved/${r.quote_id}?key=${r.key}`);
    } catch (e) {
      setActionError(e instanceof ApiError ? e.message : "Couldn't start a reorder.");
      setBusy(false);
    }
  }

  if (error) {
    return (
      <div className="container-page py-20 text-center">
        <h1 className="text-3xl">Order not found</h1>
        <p className="mt-2 text-muted">{error}</p>
        <Link to="/account" className="btn btn-primary mt-6">Back to dashboard</Link>
      </div>
    );
  }
  if (!order) return <p role="status" className="container-page py-20 text-center text-muted">Loading order…</p>;

  const s = order.spec;
  const step = timelineIndex(order.status);
  const closed = order.status === "CANCELLED" || order.status === "REFUNDED";

  return (
    <div className="container-page py-8 sm:py-10">
      <Link to="/account" className="text-sm text-accent-text underline">← All orders</Link>
      <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="spec text-3xl">{order.reference}</h1>
          <p className="text-sm text-muted">Ordered {dateTime(order.created_at)}</p>
        </div>
        <StatusBadge status={order.status} label={order.status_label} />
      </div>

      {justPlaced && (
        <div role="status" className="mt-6 rounded-xl border border-ok/40 bg-ok/10 p-4">
          <p className="font-semibold">Thank you, your order is placed.</p>
          <p className="text-sm">An engineer will review your files, usually within one working day. You'll see every update here.</p>
        </div>
      )}

      {/* Timeline */}
      {!closed && (
        <ol className="mt-8 grid grid-cols-6 gap-1" aria-label="Order progress">
          {TIMELINE.map((t, i) => {
            const done = i < step || (i === step && order.status === "DELIVERED");
            const current = i === step && order.status !== "DELIVERED";
            return (
              <li key={t.key} className="text-center" aria-current={current ? "step" : undefined}>
                <div className={`mx-auto h-1.5 rounded-full ${done || current ? "bg-brand" : "bg-surface-2"} ${current && order.status === "DFM_ISSUES" ? "!bg-copper" : ""}`} />
                <p className={`mt-2 text-[11px] leading-tight sm:text-xs ${current ? "font-semibold" : "text-muted"}`}>
                  {current && order.status === "DFM_ISSUES" ? "Needs your attention" : t.label}
                </p>
              </li>
            );
          })}
        </ol>
      )}

      {actionError && <p role="alert" className="mt-6 rounded-lg border border-danger/40 bg-danger/10 p-3 text-sm text-danger">{actionError}</p>}

      <div className="mt-8 grid gap-8 lg:grid-cols-[1.4fr_1fr]">
        <div className="space-y-6">
          {order.status === "DFM_ISSUES" && (
            <section className="card space-y-4 border-copper/60 p-5 sm:p-6" aria-labelledby="dfm-h">
              <h2 id="dfm-h" className="text-xl">Our engineer found something to check</h2>
              <p className="text-sm text-muted">Read the notes below, then either upload corrected files or approve the design as it is.</p>
              {reup ? (
                <div className="card p-4" aria-live="polite">
                  <p className="text-sm">{reup.msg}</p>
                  <div className="mt-2 h-2 overflow-hidden rounded-full bg-surface-2"><div className="h-full bg-brand" style={{ width: `${reup.pct}%` }} /></div>
                </div>
              ) : (
                <Dropzone maxMb={25} disabled={busy} onFile={onReupload} onReject={setActionError} />
              )}
              <button type="button" className="btn btn-outline" disabled={busy}
                      onClick={() => act("approve", {}, "Approve the design as-is? We'll fabricate it exactly as uploaded, including the issues noted.")}>
                Approve as-is
              </button>
            </section>
          )}

          {order.bank_transfer && !closed && (
            <section className="card p-5 sm:p-6" aria-labelledby="bank-h">
              <h2 id="bank-h" className="text-xl">Payment by bank transfer</h2>
              <p className="mt-1 text-sm text-muted">Fabrication starts once we receive payment. Use your order number as the reference.</p>
              {order.bank_transfer.is_placeholder && <p className="mt-2 text-xs text-accent-text">Placeholder bank details: do not transfer money yet.</p>}
              <dl className="spec mt-3 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
                <dt className="text-muted">account name</dt><dd>{order.bank_transfer.account_name}</dd>
                <dt className="text-muted">bank</dt><dd>{order.bank_transfer.bank_name}</dd>
                <dt className="text-muted">account no.</dt><dd>{order.bank_transfer.account_number}</dd>
                <dt className="text-muted">IFSC</dt><dd>{order.bank_transfer.ifsc}</dd>
                {order.bank_transfer.upi_id && <><dt className="text-muted">UPI</dt><dd>{order.bank_transfer.upi_id}</dd></>}
                <dt className="text-muted">reference</dt><dd className="font-semibold">{order.bank_transfer.reference}</dd>
              </dl>
            </section>
          )}

          {order.tracking && (
            <section className="card p-5 sm:p-6">
              <h2 className="text-xl">Shipment</h2>
              <p className="spec mt-2 text-sm">{order.tracking.courier} · {order.tracking.number}</p>
              {order.tracking.url && <a className="btn btn-primary mt-3" href={order.tracking.url} target="_blank" rel="noopener noreferrer">Track parcel</a>}
            </section>
          )}

          <section className="card p-5 sm:p-6" aria-labelledby="notes-h">
            <h2 id="notes-h" className="text-xl">DFM notes &amp; messages</h2>
            {order.comments.length === 0 && <p className="mt-2 text-sm text-muted">No messages yet. Our engineer's review notes will appear here.</p>}
            <ul className="mt-3 space-y-3">
              {order.comments.map((c, i) => (
                <li key={i} className={`rounded-lg p-3 text-sm ${c.by === "CUSTOMER" ? "ml-6 bg-surface-2" : "mr-6 border border-line"}`}>
                  <p className="text-xs text-muted">{c.by === "CUSTOMER" ? "You" : "Tamric PCBs engineer"} · {dateTime(c.at)}</p>
                  <p className="mt-1 whitespace-pre-line">{c.body}</p>
                  {c.attachment && (
                    <a href={c.attachment.url} target="_blank" rel="noopener noreferrer" className="mt-2 inline-flex items-center gap-1 text-accent-text underline">
                      <span aria-hidden="true">📎</span> {c.attachment.name || "Screenshot"}
                    </a>
                  )}
                </li>
              ))}
            </ul>
            {order.actions.comment && (
              <form className="mt-4 space-y-2" onSubmit={async (e) => { e.preventDefault(); if (await act("comments", { body: comment })) setComment(""); }}>
                <label htmlFor="msg" className="field-label">Send a message</label>
                <textarea id="msg" className="field min-h-20" value={comment} onChange={(e) => setComment(e.target.value)} maxLength={5000} />
                <button type="submit" className="btn btn-outline" disabled={busy || comment.trim().length < 2}>Send</button>
              </form>
            )}
          </section>

          <section className="card p-5 sm:p-6" aria-labelledby="hist-h">
            <h2 id="hist-h" className="text-xl">History</h2>
            <ol className="mt-3 space-y-3 border-l-2 border-line pl-4">
              {[...order.events].reverse().map((e, i) => (
                <li key={i} className="text-sm">
                  <p className="font-medium">{e.to_label}</p>
                  <p className="text-xs text-muted">{dateTime(e.at)} · {e.by === "CUSTOMER" ? "you" : e.by === "ADMIN" ? "Tamric PCBs" : "system"}</p>
                  {e.note && <p className="mt-0.5 text-muted">{e.note}</p>}
                </li>
              ))}
            </ol>
          </section>
        </div>

        <aside className="space-y-6">
          <section className="card space-y-3 p-5 sm:p-6">
            <h2 className="text-xl">Summary</h2>
            <dl className="spec space-y-1 text-sm">
              <div className="flex justify-between gap-3"><dt className="text-muted">board</dt><dd>{s.layers}L · {s.width_mm} × {s.height_mm} mm</dd></div>
              <div className="flex justify-between gap-3"><dt className="text-muted">qty</dt><dd>{s.quantity}</dd></div>
              <div className="flex justify-between gap-3"><dt className="text-muted">build</dt><dd>{s.thickness_mm} mm · {s.copper_oz} oz · {FINISH[s.finish] ?? s.finish}</dd></div>
              <div className="flex justify-between gap-3"><dt className="text-muted">colours</dt><dd className="capitalize">{s.mask_colour} / {s.silk_colour}</dd></div>
              <div className="flex justify-between gap-3"><dt className="text-muted">lane</dt><dd className="capitalize">{s.lane}</dd></div>
              {order.dispatch_estimate && !closed && <div className="flex justify-between gap-3"><dt className="text-muted">est. dispatch</dt><dd>{longDate(order.dispatch_estimate)}</dd></div>}
              <div className="flex justify-between gap-3"><dt className="text-muted">payment</dt><dd>{order.payment_status === "PAID" ? "paid" : "pending"}</dd></div>
            </dl>
            <PriceSummary result={order.price} pending={false} error={null} />
            <p className="text-xs text-muted">GST invoice will be available here once issued.</p>
          </section>

          <section className="card space-y-3 p-5 sm:p-6">
            <h2 className="text-xl">Files</h2>
            <ul className="space-y-1 text-sm">
              {order.file_revisions.map((f, i) => (
                <li key={f.upload_id} className="flex justify-between gap-3">
                  <span className="spec truncate">{f.filename}</span>
                  <span className="shrink-0 text-xs text-muted">{i === order.file_revisions.length - 1 ? "current" : `rev ${i + 1}`} · {shortDate(f.at)}</span>
                </li>
              ))}
            </ul>
          </section>

          <section className="card grid gap-4 p-5 sm:grid-cols-2 sm:p-6 lg:grid-cols-1">
            <div><h3 className="mb-1 text-sm font-semibold">Delivery</h3><AddressBlock a={order.shipping_address} /></div>
            <div><h3 className="mb-1 text-sm font-semibold">Billing</h3><AddressBlock a={order.billing_address} />{order.gstin && <p className="spec mt-1 text-sm">GSTIN {order.gstin}</p>}</div>
          </section>

          <div className="flex flex-wrap gap-2">
            <button type="button" className="btn btn-primary" onClick={reorder} disabled={busy}>Reorder</button>
            {order.actions.cancel && (
              <button type="button" className="btn btn-outline text-danger" disabled={busy}
                      onClick={() => act("cancel", { reason: "Cancelled by customer" }, "Cancel this order? This can't be undone.")}>
                Cancel order
              </button>
            )}
          </div>
        </aside>
      </div>
    </div>
  );
}
