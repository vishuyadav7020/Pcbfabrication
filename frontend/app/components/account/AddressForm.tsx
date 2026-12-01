import { useEffect, useId, useState } from "react";

import { api } from "~/lib/api";
import type { Address } from "~/lib/orders";

type Props = {
  value: Address;
  onChange: (a: Address) => void;
  errors?: Record<string, string>;
  showGstin?: boolean;
  legend: string;
};

let statesCache: { code: string; name: string }[] | null = null;

export function useStates() {
  const [states, setStates] = useState(statesCache ?? []);
  useEffect(() => {
    if (statesCache) return;
    api<{ code: string; name: string }[]>("/api/states/").then((s) => {
      statesCache = s;
      setStates(s);
    });
  }, []);
  return states;
}

export function AddressForm({ value, onChange, errors = {}, showGstin = false, legend }: Props) {
  const uid = useId();
  const states = useStates();
  const set = (k: keyof Address) => (e: { target: { value: string } }) => onChange({ ...value, [k]: e.target.value });
  const field = (k: keyof Address, label: string, props: Record<string, unknown> = {}, wide = false) => (
    <div className={wide ? "sm:col-span-2" : ""}>
      <label htmlFor={`${uid}-${k}`} className="field-label">{label}</label>
      <input
        id={`${uid}-${k}`}
        className="field"
        value={(value[k] as string) ?? ""}
        onChange={set(k)}
        aria-invalid={errors[k] ? true : undefined}
        aria-describedby={errors[k] ? `${uid}-${k}-err` : undefined}
        {...props}
      />
      {errors[k] && <p id={`${uid}-${k}-err`} className="mt-1 text-sm text-danger">{errors[k]}</p>}
    </div>
  );
  return (
    <fieldset className="grid gap-4 sm:grid-cols-2">
      <legend className="sr-only">{legend}</legend>
      {field("name", "Full name", { autoComplete: "name", required: true })}
      {field("phone", "Mobile number", { autoComplete: "tel", inputMode: "tel", required: true })}
      {field("company", "Company or college (optional)", { autoComplete: "organization" }, true)}
      {field("line1", "Address line 1", { autoComplete: "address-line1", required: true }, true)}
      {field("line2", "Address line 2 (optional)", { autoComplete: "address-line2" }, true)}
      {field("city", "City", { autoComplete: "address-level2", required: true })}
      <div>
        <label htmlFor={`${uid}-state`} className="field-label">State</label>
        <select
          id={`${uid}-state`}
          className="field"
          value={value.state_code}
          onChange={set("state_code")}
          autoComplete="address-level1"
          aria-invalid={errors.state_code ? true : undefined}
          required
        >
          <option value="">Choose…</option>
          {states.map((s) => <option key={s.code} value={s.code}>{s.name}</option>)}
        </select>
        {errors.state_code && <p className="mt-1 text-sm text-danger">{errors.state_code}</p>}
      </div>
      {field("pincode", "Pincode", { autoComplete: "postal-code", inputMode: "numeric", maxLength: 6, required: true })}
      {showGstin && field("gstin", "GSTIN (optional)", { className: "field spec uppercase", maxLength: 15 })}
    </fieldset>
  );
}

export function validateAddress(a: Address): Record<string, string> {
  const e: Record<string, string> = {};
  if (a.name.trim().length < 2) e.name = "Enter the recipient's name.";
  if (!/^\+?[0-9 ()-]{10,20}$/.test(a.phone.trim())) e.phone = "Enter a 10-digit mobile number for the courier.";
  if (a.line1.trim().length < 3) e.line1 = "Enter the street address.";
  if (a.city.trim().length < 2) e.city = "Enter the city.";
  if (!a.state_code) e.state_code = "Choose a state.";
  if (!/^[1-9]\d{5}$/.test(a.pincode)) e.pincode = "Enter a valid 6-digit pincode.";
  return e;
}

export function AddressBlock({ a }: { a: Address }) {
  return (
    <address className="text-sm not-italic leading-relaxed">
      <span className="font-semibold">{a.name}</span>
      {a.company && <><br />{a.company}</>}
      <br />{a.line1}
      {a.line2 && <><br />{a.line2}</>}
      <br />{a.city}, {a.state} {a.pincode}
      <br /><span className="spec">{a.phone}</span>
      {a.gstin && <><br /><span className="spec">GSTIN {a.gstin}</span></>}
    </address>
  );
}
