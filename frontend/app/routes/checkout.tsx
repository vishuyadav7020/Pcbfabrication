import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router";

import { AddressBlock, AddressForm, validateAddress } from "~/components/account/AddressForm";
import { PageHeader } from "~/components/PageHeader";
import { PriceSummary } from "~/components/quote/PriceSummary";
import { api, ApiError } from "~/lib/api";
import { useAuth } from "~/lib/auth";
import { EMPTY_ADDRESS, newIdempotencyKey, type Address, type OrderDetail } from "~/lib/orders";
import { longDate, rupees } from "~/lib/quote/format";
import type { PriceResult, SavedQuote } from "~/lib/quote/types";

export const meta = () => [{ title: "Checkout · Tamric PCBs" }, { name: "robots", content: "noindex" }];

interface Options {
  quote: SavedQuote & { id: string };
  already_ordered: boolean;
  addresses: Address[];
  payment_methods: { value: string; label: string; available: boolean; note: string }[];
  profile: { name: string; phone: string; company: string; gstin: string };
}

const FINISH: Record<string, string> = { HASL_LF: "HASL lead-free", ENIG: "ENIG" };

export default function Checkout() {
  const { quoteId } = useParams();
  const [params] = useSearchParams();
  const key = params.get("key") ?? "";
  const navigate = useNavigate();
  const { user, loading } = useAuth();

  const [opts, setOpts] = useState<Options | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [addrChoice, setAddrChoice] = useState<string>("new");
  const [shipping, setShipping] = useState<Address>(EMPTY_ADDRESS);
  const [billingSame, setBillingSame] = useState(true);
  const [billing, setBilling] = useState<Address>(EMPTY_ADDRESS);
  const [gstin, setGstin] = useState("");
  const [payment, setPayment] = useState("bank_transfer");
  const [notes, setNotes] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [billingErrors, setBillingErrors] = useState<Record<string, string>>({});
  const [price, setPrice] = useState<PriceResult | null>(null);
  const [pricePending, setPricePending] = useState(false);
  const [priceError, setPriceError] = useState<string | null>(null);
  const [placing, setPlacing] = useState(false);
  const [placeError, setPlaceError] = useState<string | null>(null);
  const [errorCode, setErrorCode] = useState<string | null>(null);
  // One key per checkout visit: double-clicks and retries can't create two orders.
  const [idemKey] = useState(() => newIdempotencyKey());

  const loginUrl = `/login?next=${encodeURIComponent(`/checkout/${quoteId}?key=${key}`)}`;

  useEffect(() => {
    if (!loading && !user) navigate(loginUrl, { replace: true });
  }, [loading, user, navigate, loginUrl]);

  useEffect(() => {
    if (!user) return;
    api<Options>(`/api/checkout/options/?quote_id=${quoteId}&key=${encodeURIComponent(key)}`)
      .then((o) => {
        setOpts(o);
        const def = o.addresses.find((a) => a.is_default) ?? o.addresses[0];
        if (def) {
          setAddrChoice(def.id!);
          setShipping(def);
        } else {
          setShipping({ ...EMPTY_ADDRESS, name: o.profile.name, phone: o.profile.phone, company: o.profile.company });
        }
        setGstin(o.profile.gstin || "");
        const firstAvailable = o.payment_methods.find((m) => m.available);
        if (firstAvailable) setPayment(firstAvailable.value);
      })
      .catch((e: ApiError) => setLoadError(e.status === 404 ? "We couldn't find that quote." : e.message));
  }, [user, quoteId, key]);

  // Re-price whenever the delivery pincode changes (shipping depends on it).
  useEffect(() => {
    if (!opts || !/^[1-9]\d{5}$/.test(shipping.pincode)) {
      setPrice(null);
      return;
    }
    setPricePending(true);
    const t = setTimeout(() => {
      api<PriceResult>("/api/checkout/price/", { json: { quote_id: quoteId, quote_key: key, pincode: shipping.pincode } })
        .then((p) => {
          setPrice(p);
          setPriceError(null);
          setErrorCode(null);
        })
        .catch((e: ApiError) => {
          setPriceError(e.message);
          setErrorCode((e.body?.code as string) ?? null);
        })
        .finally(() => setPricePending(false));
    }, 250);
    return () => clearTimeout(t);
  }, [opts, shipping.pincode, quoteId, key]);

  const q = opts?.quote;
  const specRows = useMemo(() => {
    if (!q) return [];
    const s = q.spec;
    return [
      ["Board", `${s.layers}L · ${s.width_mm} × ${s.height_mm} mm · ${s.thickness_mm} mm · ${s.copper_oz} oz`],
      ["Quantity", String(s.quantity)],
      ["Finish & colours", `${FINISH[s.finish] ?? s.finish} · ${s.mask_colour} mask · ${s.silk_colour} silk`],
      ["Electrical test", s.electrical_test ? "Yes" : "No"],
      ["Lane", s.lane === "express" ? "Express (India)" : "Economy (overseas)"],
    ];
  }, [q]);

  function pickAddress(id: string) {
    setAddrChoice(id);
    setErrors({});
    if (id === "new") setShipping({ ...EMPTY_ADDRESS, name: opts?.profile.name ?? "", phone: opts?.profile.phone ?? "" });
    else setShipping(opts!.addresses.find((a) => a.id === id)!);
  }

  async function repriceExpired() {
    try {
      const r = await api<{ quote_id: string; key: string }>(`/api/quotes/${quoteId}/refresh/`, { json: { key } });
      setOpts(null);
      setErrorCode(null);
      navigate(`/checkout/${r.quote_id}?key=${r.key}`, { replace: true }); // effects refetch for the new quote
    } catch (e) {
      setPlaceError(e instanceof ApiError ? e.message : "Couldn't re-price the quote.");
    }
  }

  async function placeOrder() {
    const e1 = validateAddress(shipping);
    const e2 = billingSame ? {} : validateAddress(billing);
    setErrors(e1);
    setBillingErrors(e2);
    if (Object.keys(e1).length || Object.keys(e2).length) {
      setPlaceError("Please complete the highlighted address fields.");
      return;
    }
    setPlacing(true);
    setPlaceError(null);
    try {
      const strip = ({ id, state, is_default, ...a }: Address) => a;
      const order = await api<OrderDetail>("/api/orders/", {
        json: {
          quote_id: quoteId,
          quote_key: key,
          shipping_address: strip(shipping),
          billing_same: billingSame,
          billing_address: billingSame ? undefined : strip(billing),
          gstin: gstin.trim().toUpperCase(),
          payment_method: payment,
          notes,
          idempotency_key: idemKey,
          expected_total: price?.total,
          save_address: addrChoice === "new",
        },
      });
      navigate(`/account/orders/${order.reference}?placed=1`, { replace: true });
    } catch (e) {
      const err = e as ApiError;
      const code = err.body?.code as string | undefined;
      setErrorCode(code ?? null);
      if (code === "price_changed" && typeof err.body.total === "number" && price) {
        setPrice({ ...price, total: err.body.total as number });
      }
      const f = err.fields ?? {};
      const flat = (o: Record<string, unknown>) =>
        Object.fromEntries(Object.entries(o ?? {}).map(([k, v]) => [k, Array.isArray(v) ? String(v[0]) : ""]));
      if (f.shipping_address) setErrors(flat(f.shipping_address as unknown as Record<string, unknown>));
      if (f.billing_address) setBillingErrors(flat(f.billing_address as unknown as Record<string, unknown>));
      if (f.gstin) setErrors((x) => ({ ...x, order_gstin: String(f.gstin[0]) }));
      setPlaceError(err.message);
    } finally {
      setPlacing(false);
    }
  }

  if (loading || (!user && !loadError)) return <p role="status" className="container-page py-20 text-center text-muted">Loading…</p>;
  if (loadError) {
    return (
      <div className="container-page py-20 text-center">
        <h1 className="text-3xl">Checkout unavailable</h1>
        <p className="mt-2 text-muted">{loadError}</p>
        <Link to="/quote" className="btn btn-primary mt-6">Start a new quote</Link>
      </div>
    );
  }
  if (!opts || !q) return <p role="status" className="container-page py-20 text-center text-muted">Loading checkout…</p>;

  if (opts.already_ordered) {
    return (
      <div className="container-page py-20 text-center">
        <h1 className="text-3xl">This quote has already been ordered</h1>
        <p className="mt-2 text-muted">You can find it in your dashboard, and reorder from there.</p>
        <Link to="/account" className="btn btn-primary mt-6">Go to dashboard</Link>
      </div>
    );
  }

  const expired = q.expired || errorCode === "expired";

  return (
    <>
      <PageHeader eyebrow={`Checkout · ${q.reference}`} title="Place your order">
        Your files are checked by an engineer before anything is made. If something needs fixing we'll pause the order and tell you.
      </PageHeader>
      <div className="container-page grid gap-8 py-8 lg:grid-cols-[1.4fr_1fr]">
        <div className="space-y-6">
          <section className="card p-5 sm:p-6" aria-labelledby="ship-h">
            <h2 id="ship-h" className="text-xl">1. Delivery address</h2>
            {opts.addresses.length > 0 && (
              <fieldset className="mt-4 grid gap-3 sm:grid-cols-2">
                <legend className="sr-only">Saved addresses</legend>
                {opts.addresses.map((a) => (
                  <label key={a.id} className={`cursor-pointer rounded-xl border-[1.5px] p-3 has-[:focus-visible]:outline has-[:focus-visible]:outline-3 has-[:focus-visible]:outline-[var(--focus)] ${addrChoice === a.id ? "border-brand bg-brand/5" : "border-line"}`}>
                    <input type="radio" name="addr" className="sr-only" checked={addrChoice === a.id} onChange={() => pickAddress(a.id!)} />
                    <AddressBlock a={a} />
                  </label>
                ))}
                <label className={`grid cursor-pointer place-items-center rounded-xl border-[1.5px] border-dashed p-3 text-sm font-semibold has-[:focus-visible]:outline has-[:focus-visible]:outline-3 has-[:focus-visible]:outline-[var(--focus)] ${addrChoice === "new" ? "border-brand bg-brand/5" : "border-line"}`}>
                  <input type="radio" name="addr" className="sr-only" checked={addrChoice === "new"} onChange={() => pickAddress("new")} />
                  + New address
                </label>
              </fieldset>
            )}
            {addrChoice === "new" && (
              <div className="mt-4">
                <AddressForm legend="Delivery address" value={shipping} onChange={setShipping} errors={errors} />
              </div>
            )}
          </section>

          <section className="card space-y-4 p-5 sm:p-6" aria-labelledby="gst-h">
            <h2 id="gst-h" className="text-xl">2. Billing &amp; GST</h2>
            <div>
              <label htmlFor="co-gstin" className="field-label">GSTIN (optional)</label>
              <input
                id="co-gstin"
                className="field spec max-w-xs uppercase"
                maxLength={15}
                value={gstin}
                onChange={(e) => setGstin(e.target.value.toUpperCase().replace(/\s/g, ""))}
                aria-invalid={errors.order_gstin ? true : undefined}
                aria-describedby="co-gstin-hint"
              />
              <p id="co-gstin-hint" className="mt-1 text-xs text-muted">Add it to claim input-tax credit. It must match the billing address state.</p>
              {errors.order_gstin && <p className="mt-1 text-sm text-danger">{errors.order_gstin}</p>}
            </div>
            <label className="flex items-center gap-3">
              <input type="checkbox" className="h-4 w-4 accent-[var(--brand)]" checked={billingSame} onChange={(e) => setBillingSame(e.target.checked)} />
              Billing address is the same as delivery
            </label>
            {!billingSame && <AddressForm legend="Billing address" value={billing} onChange={setBilling} errors={billingErrors} />}
          </section>

          <section className="card space-y-3 p-5 sm:p-6" aria-labelledby="pay-h">
            <h2 id="pay-h" className="text-xl">3. Payment</h2>
            <fieldset className="space-y-2">
              <legend className="sr-only">Payment method</legend>
              {opts.payment_methods.map((m) => (
                <label key={m.value} className={`flex items-start gap-3 rounded-xl border-[1.5px] p-3 ${m.available ? "cursor-pointer" : "opacity-60"} ${payment === m.value ? "border-brand bg-brand/5" : "border-line"}`}>
                  <input type="radio" name="pay" className="mt-1 h-4 w-4 accent-[var(--brand)]" disabled={!m.available} checked={payment === m.value} onChange={() => setPayment(m.value)} />
                  <span>
                    <span className="font-semibold">{m.label}</span>
                    {m.note && <span className="block text-sm text-muted">{m.note}</span>}
                    {m.value === "bank_transfer" && m.available && (
                      <span className="block text-sm text-muted">We'll show our bank details after you order. Fabrication starts once payment is received.</span>
                    )}
                  </span>
                </label>
              ))}
            </fieldset>
            <div>
              <label htmlFor="co-notes" className="field-label">Notes for our engineer (optional)</label>
              <textarea id="co-notes" className="field min-h-20" maxLength={2000} value={notes} onChange={(e) => setNotes(e.target.value)} />
            </div>
          </section>
        </div>

        <aside className="lg:sticky lg:top-20 lg:self-start">
          <div className="card space-y-4 p-5 sm:p-6">
            <h2 className="text-xl">Order summary</h2>
            <dl className="space-y-1.5 text-sm">
              {specRows.map(([k, v]) => (
                <div key={k} className="flex justify-between gap-4">
                  <dt className="text-muted">{k}</dt>
                  <dd className="spec text-right">{v}</dd>
                </div>
              ))}
            </dl>
            {q.upload && <p className="spec truncate text-xs text-muted">files: {q.upload.filename}</p>}
            {price?.dispatch?.[q.spec.lane] && <p className="spec text-sm">dispatch by {longDate(price.dispatch[q.spec.lane]!)}</p>}
            {expired ? (
              <div className="rounded-lg border border-copper/50 bg-copper/10 p-3 text-sm">
                <p className="font-semibold">This quote has expired.</p>
                <button type="button" className="btn btn-primary mt-2 w-full" onClick={repriceExpired}>Re-price with today's rates</button>
              </div>
            ) : (
              <PriceSummary result={price} pending={pricePending} error={priceError} />
            )}
            {!price && !priceError && !expired && <p className="text-sm text-muted">Enter the delivery pincode to see the final total.</p>}
            {placeError && <p role="alert" className="rounded-lg border border-danger/40 bg-danger/10 p-3 text-sm text-danger">{placeError}</p>}
            <button type="button" className="btn btn-primary w-full" onClick={placeOrder} disabled={placing || !price || expired || pricePending}>
              {placing ? "Placing order…" : price ? `Place order · ${rupees(price.total)}` : "Place order"}
            </button>
            <p className="text-xs text-muted">
              By placing the order you agree to our <Link className="underline" to="/legal/terms">terms</Link> and{" "}
              <Link className="underline" to="/legal/refunds">refund policy</Link>. You can cancel free of charge until the design is approved.
            </p>
          </div>
        </aside>
      </div>
    </>
  );
}
