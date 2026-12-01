import { useEffect, useState } from "react";

import { api, ApiError } from "~/lib/api";
import { shortDate } from "~/lib/orders";
import { rupees } from "~/lib/quote/format";

type Customer = { id: string; email: string; name: string; company: string; phone: string; gstin: string; role: string;
  pay_later_approved: boolean; is_active: boolean; date_joined: string; orders: number; spent: number };

export default function Customers() {
  const [rows, setRows] = useState<Customer[] | null>(null);
  const [q, setQ] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const load = (query = "") => api<Customer[]>(`/api/admin/customers/?q=${encodeURIComponent(query)}`).then(setRows);
  useEffect(() => { load(); }, []);

  async function toggle(c: Customer, field: "pay_later_approved" | "is_active") {
    try {
      await api(`/api/admin/customers/${c.id}/`, { method: "PATCH", json: { [field]: !c[field] } });
      setMsg(null);
      load(q);
    } catch (e) {
      setMsg((e as ApiError).message);
    }
  }

  return (
    <div className="space-y-4">
      <h1 className="text-2xl">Customers</h1>
      <p className="max-w-2xl text-sm text-muted">“Pay later” lets an approved business customer order by bank transfer and go into fabrication before paying.</p>
      <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); load(q); }}>
        <label htmlFor="cq" className="sr-only">Search customers</label>
        <input id="cq" className="field max-w-sm" placeholder="Email, name or company" value={q} onChange={(e) => setQ(e.target.value)} />
        <button className="btn btn-outline">Search</button>
      </form>
      {msg && <p role="alert" className="text-sm text-danger">{msg}</p>}
      {!rows ? <p role="status" className="text-muted">Loading…</p> : (
        <div className="overflow-x-auto rounded-xl border border-line">
          <table className="w-full min-w-[50rem] bg-surface text-left text-sm">
            <thead className="bg-surface-2"><tr>{["Customer", "Company / GSTIN", "Orders", "Spent", "Joined", "Pay later", "Account"].map((h) => <th key={h} scope="col" className="px-3 py-2.5 font-semibold">{h}</th>)}</tr></thead>
            <tbody>
              {rows.map((c) => (
                <tr key={c.id} className="border-t border-line">
                  <td className="px-3 py-2.5"><span className="font-medium">{c.name || "—"}</span>{c.role === "ADMIN" && <span className="spec ml-2 text-xs text-accent-text">staff</span>}<span className="block text-xs text-muted">{c.email}{c.phone ? ` · ${c.phone}` : ""}</span></td>
                  <td className="px-3 py-2.5">{c.company || "—"}<span className="spec block text-xs text-muted">{c.gstin}</span></td>
                  <td className="spec px-3 py-2.5">{c.orders}</td>
                  <td className="spec px-3 py-2.5">{rupees(c.spent)}</td>
                  <td className="px-3 py-2.5 text-xs">{shortDate(c.date_joined)}</td>
                  <td className="px-3 py-2.5"><label className="flex items-center gap-2"><input type="checkbox" className="h-4 w-4 accent-[var(--brand)]" checked={c.pay_later_approved} onChange={() => toggle(c, "pay_later_approved")} /><span className="sr-only">Pay later for {c.email}</span>{c.pay_later_approved ? "Approved" : ""}</label></td>
                  <td className="px-3 py-2.5"><button type="button" className={`text-sm underline ${c.is_active ? "text-danger" : "text-ok"}`} onClick={() => toggle(c, "is_active")}>{c.is_active ? "Disable" : "Enable"}</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
