import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router";

import { PageHeader } from "~/components/PageHeader";
import { BoardPreview } from "~/components/quote/BoardPreview";
import { Dropzone } from "~/components/quote/Dropzone";
import { LanePicker, PriceSummary } from "~/components/quote/PriceSummary";
import { SpecForm } from "~/components/quote/SpecForm";
import { api, ApiError } from "~/lib/api";
import { useSite } from "~/lib/context";
import { pageMeta } from "~/lib/meta";
import { fileSize } from "~/lib/quote/format";
import type { BoardSvgs } from "~/lib/quote/preview";
import { DEFAULT_SPEC, type Analysis, type PriceResult, type QuoteOptions, type SavedQuote, type Spec, type UploadInfo } from "~/lib/quote/types";
import { uploadGerbers } from "~/lib/quote/upload";

export const meta = () =>
  pageMeta("Instant quote", "Upload your Gerber ZIP and get an instant PCB price with GST, shipping and dispatch date.", "/quote");

type UploadState =
  | { kind: "idle" }
  | { kind: "uploading"; pct: number }
  | { kind: "analysing" }
  | { kind: "ready" }
  | { kind: "failed"; message: string };

export function validateSpec(s: Spec): Record<string, string> {
  const e: Record<string, string> = {};
  if (!(s.width_mm > 0)) e.width_mm = "Enter the board width.";
  if (!(s.height_mm > 0)) e.height_mm = "Enter the board height.";
  if (!(s.quantity >= 1)) e.quantity = "Enter a quantity of at least 1.";
  if (s.pincode && !/^[1-9]\d{5}$/.test(s.pincode)) e.pincode = "Enter a 6-digit pincode.";
  return e;
}

/** Pick the smallest supported layer count that fits the detected copper layers. */
export function layersFor(detected: number, supported: number[]): number {
  return supported.find((l) => l >= Math.max(detected, 1)) ?? supported[supported.length - 1];
}

export default function Quote() {
  const site = useSite();
  const [options, setOptions] = useState<QuoteOptions | null>(null);
  const [optionsError, setOptionsError] = useState<string | null>(null);
  const [spec, setSpec] = useState<Spec>(DEFAULT_SPEC);
  const [file, setFile] = useState<File | null>(null);
  const [uploadState, setUploadState] = useState<UploadState>({ kind: "idle" });
  const [upload, setUpload] = useState<{ info: UploadInfo; token: string } | null>(null);
  const [svgs, setSvgs] = useState<BoardSvgs | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [result, setResult] = useState<PriceResult | null>(null);
  const [pricePending, setPricePending] = useState(false);
  const [priceError, setPriceError] = useState<string | null>(null);
  const [serverErrors, setServerErrors] = useState<Record<string, string>>({});
  const [email, setEmail] = useState("");
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [saved, setSaved] = useState<SavedQuote | null>(null);
  const priceAbort = useRef<AbortController | null>(null);
  const navigate = useNavigate();

  useEffect(() => {
    api<QuoteOptions>("/api/quote/options/")
      .then(setOptions)
      .catch((e: ApiError) => setOptionsError(e.message));
  }, []);

  const analysis: Analysis | null = upload?.info.analysis ?? null;
  const errors = { ...validateSpec(spec), ...serverErrors };

  // ---- live price (debounced, stale requests aborted) ------------------------
  useEffect(() => {
    if (!options || Object.keys(validateSpec(spec)).length) return;
    setPricePending(true);
    const t = setTimeout(async () => {
      priceAbort.current?.abort();
      const ctrl = new AbortController();
      priceAbort.current = ctrl;
      try {
        const body = {
          spec: { ...spec, pincode: spec.pincode || null },
          upload_id: upload?.info.id ?? null,
          upload_token: upload?.token ?? null,
        };
        const r = await api<PriceResult>("/api/quote/price/", { json: body, signal: ctrl.signal });
        setResult(r);
        setPriceError(null);
        setServerErrors({});
      } catch (e) {
        if (ctrl.signal.aborted) return;
        const err = e as ApiError;
        const fields = (err.fields as unknown as { spec?: Record<string, string[]> })?.spec ?? {};
        setServerErrors(Object.fromEntries(Object.entries(fields).map(([k, v]) => [k, v[0]])));
        setPriceError(Object.keys(fields).length ? null : err.message);
      } finally {
        if (!ctrl.signal.aborted) setPricePending(false);
      }
    }, 300);
    return () => clearTimeout(t);
  }, [spec, upload, options]);

  const patch = useCallback((p: Partial<Spec>) => {
    setSaved(null);
    setSpec((s) => ({ ...s, ...p }));
  }, []);

  // ---- file handling: preview locally and upload in parallel -------------------
  async function onFile(f: File) {
    setFile(f);
    setUpload(null);
    setSaved(null);
    setSvgs(null);
    setPreviewError(null);
    setPreviewLoading(true);
    setUploadState({ kind: "uploading", pct: 0 });

    import("~/lib/quote/preview")
      .then(async ({ renderBoardFromZip }) => setSvgs(await renderBoardFromZip(await f.arrayBuffer())))
      .catch(() => setPreviewError("We couldn't draw a preview of these files, but you can still get a price."))
      .finally(() => setPreviewLoading(false));

    try {
      const res = await uploadGerbers(f, (pct) => setUploadState(pct >= 100 ? { kind: "analysing" } : { kind: "uploading", pct }));
      setUpload({ info: res.upload, token: res.token });
      setUploadState({ kind: "ready" });
      const a = res.upload.analysis;
      if (a && options) {
        setSpec((s) => ({
          ...s,
          layers: a.copper_layers ? layersFor(a.copper_layers, options.layers) : s.layers,
          width_mm: a.width_mm || s.width_mm,
          height_mm: a.height_mm || s.height_mm,
        }));
      }
    } catch (e) {
      setUploadState({ kind: "failed", message: e instanceof ApiError ? e.message : "Upload failed. Please try again." });
    }
  }

  async function save(): Promise<SavedQuote | null> {
    if (!upload) return null;
    setSaving(true);
    setSaveError(null);
    try {
      const q = await api<SavedQuote>("/api/quotes/", {
        json: {
          spec: { ...spec, pincode: spec.pincode || null },
          upload_id: upload.info.id,
          upload_token: upload.token,
          email,
          notes,
        },
      });
      setSaved(q);
      return q;
    } catch (e) {
      setSaveError(e instanceof ApiError ? e.message : "Couldn't save the quote. Please try again.");
      return null;
    } finally {
      setSaving(false);
    }
  }

  async function proceed() {
    const q = saved ?? (await save());
    if (q) navigate(`/checkout/${q.id}?key=${q.key}`);
  }

  const savedUrl = saved ? `/quote/saved/${saved.id}?key=${saved.key}` : null;

  return (
    <>
      <PageHeader eyebrow="Instant quote" title="Upload Gerbers, get a price">
        We read your files, pre-fill the specs and price your boards with GST, shipping and a dispatch date.
      </PageHeader>

      {options?.rate_card_placeholder && (
        <div className="border-b border-copper/40 bg-copper/10">
          <p className="container-page py-2 text-sm" role="note">
            <strong>Demo rates:</strong> prices shown are placeholders while we finalise our rate card.
          </p>
        </div>
      )}

      <div className="container-page py-8 sm:py-10">
        {optionsError && (
          <p role="alert" className="rounded-lg border border-danger/40 bg-danger/10 p-4 text-danger">
            Instant quotes are unavailable right now ({optionsError}). Email your files to{" "}
            <a className="underline" href={`mailto:${site.email}`}>{site.email}</a> and we'll quote manually.
          </p>
        )}
        {!options && !optionsError && <p role="status" className="text-muted">Loading quote form…</p>}

        {options && (
          <div className="grid gap-8 lg:grid-cols-[1.35fr_1fr]">
            <div className="space-y-6">
              <section aria-labelledby="files-h" className="space-y-4">
                <h2 id="files-h" className="text-xl">1. Your files</h2>
                <Dropzone
                  maxMb={options.max_upload_mb}
                  disabled={uploadState.kind === "uploading" || uploadState.kind === "analysing"}
                  onFile={onFile}
                  onReject={(message) => setUploadState({ kind: "failed", message })}
                />
                <UploadStatus file={file} state={uploadState} analysis={analysis} />
                {(file || svgs) && (
                  <BoardPreview svgs={svgs} loading={previewLoading} error={previewError} mask={spec.mask_colour} silk={spec.silk_colour} finish={spec.finish} />
                )}
              </section>

              <section aria-labelledby="spec-h" className="space-y-4">
                <h2 id="spec-h" className="text-xl">2. Specifications</h2>
                <div className="card p-5 sm:p-6">
                  <SpecForm spec={spec} options={options} analysis={analysis} errors={errors} onChange={patch} />
                </div>
              </section>
            </div>

            <aside aria-labelledby="price-h" className="lg:sticky lg:top-20 lg:self-start">
              <div className="card space-y-5 p-5 sm:p-6">
                <h2 id="price-h" className="text-xl">3. Price</h2>
                <LanePicker result={result} lane={spec.lane} options={options} onLane={(lane) => patch({ lane })} />
                <PriceSummary result={result} pending={pricePending} error={priceError} />

                <div className="space-y-3 border-t border-line pt-4">
                  {!upload && <p className="text-sm text-muted">Upload your Gerbers to save this quote or order.</p>}
                  {upload && !saved && (
                    <>
                      <div>
                        <label htmlFor="q-email" className="field-label">Email (optional)</label>
                        <input id="q-email" className="field" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="Needed for manual quotes" />
                      </div>
                      <div>
                        <label htmlFor="q-notes" className="field-label">Notes for our engineer (optional)</label>
                        <textarea id="q-notes" className="field min-h-20" maxLength={2000} value={notes} onChange={(e) => setNotes(e.target.value)} />
                      </div>
                      <button
                        type="button"
                        className={`btn w-full ${result?.status === "manual" ? "btn-primary" : "btn-outline"}`}
                        onClick={save}
                        disabled={saving || !result || Object.keys(errors).length > 0 || (result.status === "manual" && !email)}
                      >
                        {saving ? "Saving…" : result?.status === "manual" ? "Request manual quote" : `Save quote (valid ${options.quote_valid_days} days)`}
                      </button>
                      {result?.status === "manual" && !email && <p className="text-xs text-muted">Add your email so we can send the manual quote.</p>}
                      {saveError && <p role="alert" className="text-sm text-danger">{saveError}</p>}
                    </>
                  )}
                  {saved && savedUrl && (
                    <div role="status" className="rounded-lg border border-ok/40 bg-ok/10 p-3 text-sm">
                      <p className="font-semibold">Quote {saved.reference} saved.</p>
                      <p className="mt-1">Bookmark this link to come back to it:</p>
                      <Link to={savedUrl} className="spec mt-1 block break-all text-accent-text underline">
                        {typeof window !== "undefined" ? window.location.origin : ""}{savedUrl}
                      </Link>
                    </div>
                  )}
                  {result?.status !== "manual" && (
                    <button
                      type="button"
                      className="btn btn-primary w-full"
                      onClick={proceed}
                      disabled={!upload || !result || saving || pricePending || Object.keys(errors).length > 0}
                    >
                      Proceed to checkout
                    </button>
                  )}
                </div>
              </div>
            </aside>
          </div>
        )}
      </div>
    </>
  );
}

function UploadStatus({ file, state, analysis }: { file: File | null; state: UploadState; analysis: Analysis | null }) {
  if (state.kind === "idle") return null;
  if (state.kind === "failed") {
    return <p role="alert" className="rounded-lg border border-danger/40 bg-danger/10 p-3 text-sm text-danger">{state.message}</p>;
  }
  return (
    <div className="card p-4" aria-live="polite">
      {file && (
        <p className="flex justify-between gap-3 text-sm">
          <span className="truncate font-medium">{file.name}</span>
          <span className="spec shrink-0 text-muted">{fileSize(file.size)}</span>
        </p>
      )}
      {state.kind === "uploading" && (
        <div className="mt-2">
          <div className="h-2 overflow-hidden rounded-full bg-surface-2" role="progressbar" aria-valuenow={state.pct} aria-valuemin={0} aria-valuemax={100} aria-label="Upload progress">
            <div className="h-full bg-brand transition-all" style={{ width: `${state.pct}%` }} />
          </div>
          <p className="mt-1 text-xs text-muted">Uploading… {state.pct}%</p>
        </div>
      )}
      {state.kind === "analysing" && <p className="mt-2 text-sm text-muted">Reading your Gerber and drill files…</p>}
      {state.kind === "ready" && analysis && (
        <>
          <dl className="spec mt-3 grid grid-cols-2 gap-x-4 gap-y-1 text-sm sm:grid-cols-3">
            <div><dt className="text-muted">layers</dt><dd>{analysis.copper_layers}</dd></div>
            <div><dt className="text-muted">size</dt><dd>{analysis.width_mm} × {analysis.height_mm} mm</dd></div>
            <div><dt className="text-muted">holes</dt><dd>{analysis.holes}</dd></div>
            <div><dt className="text-muted">min drill</dt><dd>{analysis.min_drill_mm ?? "—"} mm</dd></div>
            <div><dt className="text-muted">min trace</dt><dd>{analysis.min_trace_mm ?? "—"} mm</dd></div>
            <div><dt className="text-muted">files</dt><dd>{analysis.files.length}</dd></div>
          </dl>
          {analysis.warnings.length > 0 && (
            <ul className="mt-3 space-y-1 rounded-lg bg-copper/10 p-3 text-sm">
              {analysis.warnings.map((w) => <li key={w}>⚠ {w}</li>)}
            </ul>
          )}
          <details className="mt-3 text-sm">
            <summary className="cursor-pointer text-accent-text">Layers we found</summary>
            <ul className="spec mt-2 space-y-0.5">
              {analysis.files.map((f) => (
                <li key={f.name} className="flex justify-between gap-3">
                  <span className="truncate">{f.name}</span>
                  <span className="text-muted">{f.layer.replace(/_/g, " ")}</span>
                </li>
              ))}
            </ul>
          </details>
        </>
      )}
    </div>
  );
}
