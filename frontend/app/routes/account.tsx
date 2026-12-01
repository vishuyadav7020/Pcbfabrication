import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";

import { AddressBlock, AddressForm, validateAddress } from "~/components/account/AddressForm";
import { StatusBadge } from "~/components/account/StatusBadge";
import { api, ApiError } from "~/lib/api";
import { useAuth, type User } from "~/lib/auth";
import { EMPTY_ADDRESS, shortDate, type Address, type MyQuote, type OrderSummary } from "~/lib/orders";
import { rupees } from "~/lib/quote/format";

export const meta = () => [{ title: "Dashboard · Tamric PCBs" }, { name: "robots", content: "noindex" }];

const TABS = [
  { key: "orders", label: "Orders" },
  { key: "quotes", label: "Saved quotes" },
  { key: "profile", label: "Profile & addresses" },
] as const;
type Tab = (typeof TABS)[number]["key"];

export default function Account() {
  const { user, loading, logout } = useAuth();
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const tab = (TABS.find((t) => t.key === params.get("tab"))?.key ?? "orders") as Tab;

  useEffect(() => {
    if (!loading && !user) navigate("/login?next=/account", { replace: true });
  }, [loading, user, navigate]);

  if (!user) return <p role="status" className="container-page py-20 text-center text-muted">Loading…</p>;

  return (
    <div className="container-page py-8 sm:py-10">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="eyebrow">Dashboard</p>
          <h1 className="mt-1 text-3xl">Hello{user.name ? `, ${user.name.split(" ")[0]}` : ""}</h1>
          <p className="text-sm text-muted">{user.email}</p>
        </div>
        <div className="flex gap-2">
          <Link to="/quote" className="btn btn-primary">New quote</Link>
          <button type="button" className="btn btn-outline" onClick={async () => { await logout(); navigate("/"); }}>Sign out</button>
        </div>
      </div>

      <div role="tablist" aria-label="Dashboard sections" className="mt-8 flex gap-1 overflow-x-auto border-b border-line">
        {TABS.map((t) => (
          <button
            key={t.key}
            role="tab"
            id={`tab-${t.key}`}
            aria-selected={tab === t.key}
            aria-controls={`panel-${t.key}`}
            onClick={() => setParams({ tab: t.key }, { replace: true })}
            className={`-mb-px whitespace-nowrap border-b-2 px-4 py-2.5 font-medium ${tab === t.key ? "border-brand text-fg" : "border-transparent text-muted hover:text-fg"}`}
          >
            {t.label}
          </button>
        ))}
      </div>
      <div role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`} className="pt-6">
        {tab === "orders" && <OrdersTab />}
        {tab === "quotes" && <QuotesTab />}
        {tab === "profile" && <ProfileTab />}
      </div>
    </div>
  );
}

function Empty({ title, body }: { title: string; body: string }) {
  return (
    <div className="card border-dashed p-10 text-center">
      <h2 className="text-xl">{title}</h2>
      <p className="mt-1 text-muted">{body}</p>
      <Link to="/quote" className="btn btn-primary mt-5">Get a quote</Link>
    </div>
  );
}

function OrdersTab() {
  const [orders, setOrders] = useState<OrderSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    api<OrderSummary[]>("/api/orders/").then(setOrders).catch((e: ApiError) => setError(e.message));
  }, []);
  if (error) return <p role="alert" className="text-danger">{error}</p>;
  if (!orders) return <p role="status" className="text-muted">Loading orders…</p>;
  if (!orders.length) return <Empty title="No orders yet" body="Upload your Gerbers to get an instant price, then place your first order." />;
  return (
    <ul className="space-y-3">
      {orders.map((o) => (
        <li key={o.reference}>
          <Link to={`/account/orders/${o.reference}`} className="card grid gap-2 p-4 transition hover:border-accent sm:grid-cols-[1fr_auto] sm:items-center">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="spec font-semibold">{o.reference}</span>
                <StatusBadge status={o.status} label={o.status_label} />
                {o.payment_status === "PENDING" && o.status !== "CANCELLED" && <span className="text-xs text-accent-text">Payment pending</span>}
              </div>
              <p className="spec mt-1 text-sm text-muted">
                {o.layers}L · {o.size} · qty {o.quantity} · {o.lane} · ordered {shortDate(o.created_at)}
              </p>
            </div>
            <div className="text-left sm:text-right">
              <p className="spec font-medium">{rupees(o.total)}</p>
              {o.dispatch_estimate && !["CANCELLED", "REFUNDED", "SHIPPED", "DELIVERED"].includes(o.status) && (
                <p className="text-xs text-muted">est. dispatch {shortDate(o.dispatch_estimate)}</p>
              )}
            </div>
          </Link>
        </li>
      ))}
    </ul>
  );
}

function QuotesTab() {
  const [quotes, setQuotes] = useState<MyQuote[] | null>(null);
  useEffect(() => {
    api<MyQuote[]>("/api/account/quotes/").then(setQuotes).catch(() => setQuotes([]));
  }, []);
  if (!quotes) return <p role="status" className="text-muted">Loading quotes…</p>;
  if (!quotes.length) return <Empty title="No saved quotes" body="Quotes you save while signed in appear here for 7 days." />;
  return (
    <ul className="space-y-3">
      {quotes.map((q) => (
        <li key={q.id} className="card grid gap-3 p-4 sm:grid-cols-[1fr_auto] sm:items-center">
          <div>
            <p className="flex flex-wrap items-center gap-2">
              <span className="spec font-semibold">{q.reference}</span>
              {q.status === "MANUAL" && <span className="spec rounded-full bg-copper/15 px-2 py-0.5 text-xs text-accent-text">manual quote requested</span>}
              {q.expired && <span className="spec rounded-full bg-surface-2 px-2 py-0.5 text-xs text-muted">expired</span>}
            </p>
            <p className="spec mt-1 text-sm text-muted">
              {q.spec.layers}L · {q.spec.width_mm} × {q.spec.height_mm} mm · qty {q.spec.quantity} · {q.spec.lane} · saved {shortDate(q.created_at)}
            </p>
          </div>
          <div className="flex items-center gap-3">
            {q.status === "PRICED" && <span className="spec font-medium">{rupees(q.total)}</span>}
            {q.status === "PRICED" && (
              <Link to={`/checkout/${q.id}`} className="btn btn-primary !min-h-10">{q.expired ? "Re-price & order" : "Order"}</Link>
            )}
          </div>
        </li>
      ))}
    </ul>
  );
}

function ProfileTab() {
  const { user, setUser } = useAuth();
  const [form, setForm] = useState({ name: user?.name ?? "", phone: user?.phone ?? "", company: user?.company ?? "", gstin: user?.gstin ?? "" });
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [addresses, setAddresses] = useState<Address[]>([]);
  const [adding, setAdding] = useState(false);
  const [newAddr, setNewAddr] = useState<Address>(EMPTY_ADDRESS);
  const [addrErrors, setAddrErrors] = useState<Record<string, string>>({});

  const loadAddresses = () => api<Address[]>("/api/account/addresses/").then(setAddresses);
  useEffect(() => {
    loadAddresses();
  }, []);

  async function save(e: FormEvent) {
    e.preventDefault();
    try {
      const u = await api<User & { authenticated: boolean }>("/api/auth/me/", { method: "PATCH", json: form });
      setUser(u);
      setFieldErrors({});
      setMsg({ ok: true, text: "Profile saved." });
    } catch (err) {
      const ae = err as ApiError;
      setFieldErrors(Object.fromEntries(Object.entries(ae.fields).map(([k, v]) => [k, v[0]])));
      setMsg({ ok: false, text: ae.message });
    }
  }

  async function addAddress() {
    const errs = validateAddress(newAddr);
    setAddrErrors(errs);
    if (Object.keys(errs).length) return;
    try {
      const { id, state, is_default, ...body } = newAddr;
      await api("/api/account/addresses/", { json: body });
      setAdding(false);
      setNewAddr(EMPTY_ADDRESS);
      loadAddresses();
    } catch (err) {
      const ae = err as ApiError;
      setAddrErrors(Object.fromEntries(Object.entries(ae.fields).map(([k, v]) => [k, v[0]])));
    }
  }

  const field = (k: keyof typeof form, label: string, extra: Record<string, unknown> = {}) => (
    <div>
      <label htmlFor={`p-${k}`} className="field-label">{label}</label>
      <input id={`p-${k}`} className="field" value={form[k]} onChange={(e) => setForm({ ...form, [k]: e.target.value })}
             aria-invalid={fieldErrors[k] ? true : undefined} {...extra} />
      {fieldErrors[k] && <p className="mt-1 text-sm text-danger">{fieldErrors[k]}</p>}
    </div>
  );

  return (
    <div className="grid gap-8 lg:grid-cols-2">
      <form onSubmit={save} className="card space-y-4 p-5 sm:p-6" noValidate>
        <h2 className="text-xl">Profile</h2>
        {field("name", "Name", { autoComplete: "name" })}
        {field("phone", "Mobile number", { autoComplete: "tel", inputMode: "tel" })}
        {field("company", "Company or college", { autoComplete: "organization" })}
        {field("gstin", "GSTIN", { className: "field spec uppercase", maxLength: 15 })}
        {msg && <p role="status" className={`text-sm ${msg.ok ? "text-ok" : "text-danger"}`}>{msg.text}</p>}
        <button type="submit" className="btn btn-primary">Save profile</button>
      </form>
      <section className="card space-y-4 p-5 sm:p-6" aria-labelledby="addr-h">
        <h2 id="addr-h" className="text-xl">Saved addresses</h2>
        {addresses.length === 0 && !adding && <p className="text-sm text-muted">No saved addresses yet. They're added automatically when you order.</p>}
        <ul className="space-y-3">
          {addresses.map((a) => (
            <li key={a.id} className="flex items-start justify-between gap-3 rounded-lg border border-line p-3">
              <div>
                {a.is_default && <span className="spec mb-1 inline-block text-xs text-accent-text">default</span>}
                <AddressBlock a={a} />
              </div>
              <button type="button" className="text-sm text-danger underline" aria-label={`Delete address ${a.line1}`}
                      onClick={async () => { await api(`/api/account/addresses/${a.id}/`, { method: "DELETE" }); loadAddresses(); }}>
                Delete
              </button>
            </li>
          ))}
        </ul>
        {adding ? (
          <div className="space-y-4 border-t border-line pt-4">
            <AddressForm legend="New address" value={newAddr} onChange={setNewAddr} errors={addrErrors} showGstin />
            <div className="flex gap-2">
              <button type="button" className="btn btn-primary" onClick={addAddress}>Save address</button>
              <button type="button" className="btn btn-outline" onClick={() => setAdding(false)}>Cancel</button>
            </div>
          </div>
        ) : (
          <button type="button" className="btn btn-outline" onClick={() => setAdding(true)}>+ Add address</button>
        )}
      </section>
    </div>
  );
}
