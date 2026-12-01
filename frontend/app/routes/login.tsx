import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";

import { api, ApiError } from "~/lib/api";
import { safeNext, useAuth, type User } from "~/lib/auth";

export const meta = () => [{ title: "Sign in · Tamric PCBs" }, { name: "robots", content: "noindex" }];

type Step = "email" | "code";

export default function Login() {
  const [params] = useSearchParams();
  const next = safeNext(params.get("next"));
  const navigate = useNavigate();
  const { user, loading, setUser } = useAuth();
  const [step, setStep] = useState<Step>("email");
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [consent, setConsent] = useState(false);
  const [needConsent, setNeedConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [cooldown, setCooldown] = useState(0);
  const codeRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!loading && user) navigate(next, { replace: true });
  }, [loading, user, next, navigate]);

  useEffect(() => {
    if (cooldown <= 0) return;
    const t = setTimeout(() => setCooldown((c) => c - 1), 1000);
    return () => clearTimeout(t);
  }, [cooldown]);

  useEffect(() => {
    if (step === "code") codeRef.current?.focus();
  }, [step]);

  async function sendCode(ev?: FormEvent) {
    ev?.preventDefault();
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      setError("Enter a valid email address.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await api("/api/auth/otp/request/", { json: { email } });
      setStep("code");
      setCode("");
      setCooldown(30);
      setInfo(`We've sent a 6-digit code to ${email}. It expires in 10 minutes.`);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't send the code. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  async function verify(ev: FormEvent) {
    ev.preventDefault();
    if (!/^\d{6}$/.test(code)) {
      setError("Enter the 6-digit code from the email.");
      return;
    }
    if (needConsent && !consent) {
      setError("Please agree to the terms and privacy policy to create your account.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const u = await api<User>("/api/auth/otp/verify/", { json: { email, code, consent } });
      setUser(u);
      navigate(next, { replace: true });
    } catch (e) {
      const err = e as ApiError;
      // The API flags first-time sign-ups that still need consent (the code stays valid).
      if (err.body?.consent_required) setNeedConsent(true);
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="container-page grid min-h-[70vh] place-items-center py-12">
      <div className="card w-full max-w-md p-6 sm:p-8">
        <p className="eyebrow">Sign in or create an account</p>
        <h1 className="mt-2 text-3xl">{step === "email" ? "Sign in with your email" : "Check your email"}</h1>
        <p className="mt-2 text-sm text-muted">
          {step === "email"
            ? "No password needed: we'll email you a one-time code."
            : info}
        </p>

        {step === "email" ? (
          <form onSubmit={sendCode} noValidate className="mt-6 space-y-4">
            <div>
              <label htmlFor="login-email" className="field-label">Email</label>
              <input
                id="login-email"
                className="field"
                type="email"
                autoComplete="email"
                inputMode="email"
                value={email}
                onChange={(e) => setEmail(e.target.value.trim())}
                aria-invalid={error ? true : undefined}
                aria-describedby={error ? "login-error" : undefined}
                autoFocus
              />
            </div>
            {error && <p id="login-error" role="alert" className="text-sm text-danger">{error}</p>}
            <button type="submit" className="btn btn-primary w-full" disabled={busy}>
              {busy ? "Sending…" : "Email me a code"}
            </button>
          </form>
        ) : (
          <form onSubmit={verify} noValidate className="mt-6 space-y-4">
            <div>
              <label htmlFor="login-code" className="field-label">6-digit code</label>
              <input
                id="login-code"
                ref={codeRef}
                className="field spec text-center text-2xl tracking-[0.5em]"
                inputMode="numeric"
                autoComplete="one-time-code"
                maxLength={6}
                value={code}
                onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
                aria-invalid={error ? true : undefined}
                aria-describedby={error ? "login-error" : undefined}
              />
            </div>
            {needConsent && (
              <label className="flex items-start gap-3 rounded-lg border border-line p-3 text-sm">
                <input type="checkbox" className="mt-1 h-4 w-4 accent-[var(--brand)]" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
                <span>
                  This is a new account. I agree to the <Link to="/legal/terms" className="text-accent-text underline">terms of service</Link> and
                  consent to my data being processed as described in the <Link to="/legal/privacy" className="text-accent-text underline">privacy policy</Link>.
                </span>
              </label>
            )}
            {error && <p id="login-error" role="alert" className="text-sm text-danger">{error}</p>}
            <button type="submit" className="btn btn-primary w-full" disabled={busy}>
              {busy ? "Checking…" : needConsent ? "Create account" : "Sign in"}
            </button>
            <div className="flex justify-between text-sm">
              <button type="button" className="text-accent-text underline" onClick={() => { setStep("email"); setError(null); setNeedConsent(false); }}>
                Use a different email
              </button>
              <button type="button" className="text-accent-text underline disabled:text-muted disabled:no-underline" disabled={cooldown > 0 || busy} onClick={() => sendCode()}>
                {cooldown > 0 ? `Resend in ${cooldown}s` : "Resend code"}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
