import { useEffect, useState } from "react";

import { api, ApiError } from "~/lib/api";

type Site = Record<string, string | boolean>;

const GROUPS: { title: string; fields: [string, string, string?][] }[] = [
  { title: "Company", fields: [["legal_name", "Registered company name"], ["brand_name", "Brand name"], ["gstin", "GSTIN", "Shown on invoices and in the footer"], ["domain", "Website domain", "e.g. laminixpcb.in"]] },
  { title: "Registered address", fields: [["address_line1", "Address line 1"], ["address_line2", "Address line 2"], ["city", "City"], ["state", "State"], ["state_code", "GST state code", "06 for Haryana"], ["pincode", "Pincode"]] },
  { title: "Contact", fields: [["email", "Email"], ["whatsapp", "WhatsApp number", "Digits with country code, e.g. 918447685442"], ["phone_display", "Phone as displayed"]] },
  { title: "Bank details (shown for bank-transfer orders)", fields: [["bank_account_name", "Account name"], ["bank_name", "Bank"], ["bank_account_number", "Account number"], ["bank_ifsc", "IFSC"], ["upi_id", "UPI ID"]] },
];

export default function Settings() {
  const [site, setSite] = useState<Site | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  useEffect(() => { api<Site>("/api/admin/site/").then(setSite); }, []);
  if (!site) return <p role="status" className="text-muted">Loading…</p>;

  async function save() {
    try {
      setSite(await api<Site>("/api/admin/site/", { method: "PATCH", json: site }));
      setErrors({});
      setMsg({ ok: true, text: "Saved. The website shows the new details straight away." });
    } catch (e) {
      const err = e as ApiError;
      setErrors(Object.fromEntries(Object.entries(err.fields).map(([k, v]) => [k, v[0]])));
      setMsg({ ok: false, text: err.message });
    }
  }

  return (
    <form className="space-y-5" onSubmit={(e) => { e.preventDefault(); save(); }}>
      <h1 className="text-2xl">Business details</h1>
      {site.is_placeholder && <p role="alert" className="rounded-lg border border-copper/60 bg-copper/10 p-3 text-sm">Some details are still placeholders. Fill in the real ones, untick “placeholder”, and save.</p>}
      <div className="grid gap-5 lg:grid-cols-2">
        {GROUPS.map((g) => (
          <fieldset key={g.title} className="card grid gap-3 p-4 sm:grid-cols-2">
            <legend className="px-1 font-display text-lg font-bold">{g.title}</legend>
            {g.fields.map(([k, label, hint]) => (
              <div key={k}>
                <label htmlFor={`s-${k}`} className="field-label">{label}</label>
                <input id={`s-${k}`} className={`field ${["gstin", "bank_ifsc", "bank_account_number", "state_code", "pincode"].includes(k) ? "spec" : ""}`}
                       value={String(site[k] ?? "")} onChange={(e) => setSite({ ...site, [k]: e.target.value })} aria-invalid={errors[k] ? true : undefined} />
                {(errors[k] || hint) && <p className={`mt-1 text-xs ${errors[k] ? "text-danger" : "text-muted"}`}>{errors[k] ?? hint}</p>}
              </div>
            ))}
          </fieldset>
        ))}
      </div>
      <label className="flex items-center gap-2"><input type="checkbox" className="h-4 w-4 accent-[var(--brand)]" checked={Boolean(site.is_placeholder)} onChange={(e) => setSite({ ...site, is_placeholder: e.target.checked })} /> Some details are still placeholders</label>
      {msg && <p role="status" className={`text-sm ${msg.ok ? "text-ok" : "text-danger"}`}>{msg.text}</p>}
      <button type="submit" className="btn btn-primary">Save business details</button>
    </form>
  );
}
