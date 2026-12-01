import { useId, useState, type FormEvent } from "react";
import { Link } from "react-router";

import { PageHeader } from "~/components/PageHeader";
import { api, ApiError } from "~/lib/api";
import { useSite } from "~/lib/context";
import { pageMeta } from "~/lib/meta";

export const meta = () =>
  pageMeta("Contact", "Email, WhatsApp or message Tamric PCBs in Gurugram about quotes, orders and DFM questions.", "/contact");

const TOPICS = [
  ["quote", "Quote or pricing"],
  ["order", "An existing order"],
  ["dfm", "DFM / engineering question"],
  ["partner", "Partnership"],
  ["other", "Something else"],
] as const;

type Errors = Partial<Record<string, string>>;
type Status = { kind: "idle" } | { kind: "sending" } | { kind: "sent" } | { kind: "error"; message: string };

function Field({
  id, label, error, hint, children,
}: { id: string; label: string; error?: string; hint?: string; children: React.ReactNode }) {
  return (
    <div>
      <label htmlFor={id} className="field-label">{label}</label>
      {children}
      {hint && !error && <p id={`${id}-hint`} className="mt-1 text-xs text-muted">{hint}</p>}
      {error && <p id={`${id}-error`} className="mt-1 text-sm text-danger">{error}</p>}
    </div>
  );
}

export function validate(form: Record<string, string | boolean>): Errors {
  const e: Errors = {};
  if (String(form.name ?? "").trim().length < 2) e.name = "Please enter your name.";
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(String(form.email ?? ""))) e.email = "Enter a valid email address.";
  const phone = String(form.phone ?? "").trim();
  if (phone && !/^\+?[0-9 ()-]{7,20}$/.test(phone)) e.phone = "Enter a valid phone number, e.g. +91 98765 43210.";
  if (String(form.message ?? "").trim().length < 10) e.message = "Tell us a little more (at least 10 characters).";
  if (!form.consent) e.consent = "Please agree so we can use your details to reply.";
  return e;
}

export default function Contact() {
  const site = useSite();
  const uid = useId();
  const [errors, setErrors] = useState<Errors>({});
  const [status, setStatus] = useState<Status>({ kind: "idle" });

  async function onSubmit(ev: FormEvent<HTMLFormElement>) {
    ev.preventDefault();
    const fd = new FormData(ev.currentTarget);
    const form = { ...Object.fromEntries(fd) as Record<string, string>, consent: fd.get("consent") === "on" };
    const errs = validate(form);
    setErrors(errs);
    if (Object.keys(errs).length) {
      setStatus({ kind: "error", message: "Please correct the highlighted fields." });
      document.getElementById(`${uid}-${Object.keys(errs)[0]}`)?.focus();
      return;
    }
    setStatus({ kind: "sending" });
    try {
      await api("/api/contact/", { json: form });
      setStatus({ kind: "sent" });
      ev.currentTarget?.reset();
    } catch (err) {
      if (err instanceof ApiError) {
        setErrors(Object.fromEntries(Object.entries(err.fields).map(([k, v]) => [k, v[0]])));
        setStatus({ kind: "error", message: err.message });
      } else {
        setStatus({ kind: "error", message: "Something went wrong. Please try again or email us directly." });
      }
    }
  }

  const fid = (n: string) => `${uid}-${n}`;
  const aria = (n: string, hint = false) => ({
    id: fid(n),
    name: n,
    "aria-invalid": errors[n] ? true : undefined,
    "aria-describedby": errors[n] ? `${fid(n)}-error` : hint ? `${fid(n)}-hint` : undefined,
  });

  return (
    <>
      <PageHeader eyebrow="Contact" title="Talk to an engineer">
        Questions about a design, a quote or an order? We usually reply within one working day.
      </PageHeader>
      <div className="container-page grid gap-10 py-12 lg:grid-cols-[1fr_1.5fr]">
        <aside className="space-y-6">
          <div className="card p-5">
            <h2 className="text-lg">Email</h2>
            <a className="spec mt-1 block break-all text-accent-text underline" href={`mailto:${site.email}`}>{site.email}</a>
          </div>
          <div className="card p-5">
            <h2 className="text-lg">WhatsApp</h2>
            <a className="spec mt-1 block text-accent-text underline" href={site.whatsapp_url} rel="noopener">{site.phone_display}</a>
            <p className="mt-1 text-sm text-muted">Monday–Saturday, 10:00–19:00 IST</p>
          </div>
          <div className="card p-5">
            <h2 className="text-lg">Address</h2>
            <address className="mt-1 text-sm not-italic text-muted">
              {site.legal_name}<br />
              {site.address_line1}<br />
              {site.address_line2}<br />
              {site.city}, {site.state} {site.pincode}
            </address>
          </div>
        </aside>

        <form onSubmit={onSubmit} noValidate className="card space-y-5 p-5 sm:p-8" aria-labelledby={`${uid}-title`}>
          <h2 id={`${uid}-title`} className="text-2xl">Send a message</h2>
          <div className="grid gap-5 sm:grid-cols-2">
            <Field id={fid("name")} label="Name" error={errors.name}>
              <input className="field" autoComplete="name" required {...aria("name")} />
            </Field>
            <Field id={fid("email")} label="Email" error={errors.email}>
              <input className="field" type="email" autoComplete="email" required {...aria("email")} />
            </Field>
            <Field id={fid("phone")} label="Phone (optional)" error={errors.phone}>
              <input className="field" type="tel" autoComplete="tel" {...aria("phone")} />
            </Field>
            <Field id={fid("company")} label="Company or college (optional)" error={errors.company}>
              <input className="field" autoComplete="organization" {...aria("company")} />
            </Field>
          </div>
          <Field id={fid("topic")} label="Topic" error={errors.topic}>
            <select className="field" defaultValue="quote" {...aria("topic")}>
              {TOPICS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </Field>
          <Field id={fid("message")} label="Message" error={errors.message} hint="Include layer count, size and quantity if it's about a quote.">
            <textarea className="field min-h-36" required {...aria("message", true)} />
          </Field>
          {/* Honeypot, hidden from people and assistive tech */}
          <div aria-hidden="true" className="hidden">
            <label>Website<input name="website" tabIndex={-1} autoComplete="off" /></label>
          </div>
          <div>
            <label className="flex items-start gap-3 text-sm">
              <input type="checkbox" className="mt-1 h-4 w-4 accent-[var(--brand)]" {...aria("consent")} />
              <span>
                I agree that Tamric PCBs may use these details to reply to my message, as described in the{" "}
                <Link to="/legal/privacy" className="text-accent-text underline">privacy policy</Link>.
              </span>
            </label>
            {errors.consent && <p id={`${fid("consent")}-error`} className="mt-1 text-sm text-danger">{errors.consent}</p>}
          </div>

          <div aria-live="polite" role="status">
            {status.kind === "sent" && (
              <p className="rounded-lg border border-ok/40 bg-ok/10 p-3 text-sm text-ok">
                Thanks, your message has been sent. We'll reply by email, usually within one working day.
              </p>
            )}
            {status.kind === "error" && (
              <p className="rounded-lg border border-danger/40 bg-danger/10 p-3 text-sm text-danger">{status.message}</p>
            )}
          </div>
          <button type="submit" className="btn btn-primary w-full sm:w-auto" disabled={status.kind === "sending"}>
            {status.kind === "sending" ? "Sending…" : "Send message"}
          </button>
        </form>
      </div>
    </>
  );
}
