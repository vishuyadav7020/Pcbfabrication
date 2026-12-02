import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link, useNavigate } from "react-router";

import { PageHeader } from "~/components/PageHeader";
import { ModelViewer } from "~/components/print/ModelViewer";
import { Dropzone } from "~/components/quote/Dropzone";
import { PriceSummary } from "~/components/quote/PriceSummary";
import { api, ApiError } from "~/lib/api";
import { pageMeta } from "~/lib/meta";
import { MATERIAL_COLOUR, type ModelAnalysis, type PrintOptions, type PrintResult, type PrintSpec, type Technology } from "~/lib/print/types";
import { fileSize, longDate } from "~/lib/quote/format";
import type { SavedQuote, UploadInfo } from "~/lib/quote/types";
import { uploadFile } from "~/lib/quote/upload";

export const meta = () =>
  pageMeta(
    "3D printing",
    "FDM and resin 3D printing from Gurugram: upload an STL or OBJ, get an instant price by material and volume, and receive checked parts with a GST invoice.",
    "/3d-printing",
  );

const MODEL_PATTERN = /\.(stl|obj)$/i;

/** First valid choice for a technology, keeping the current value where it still exists. */
export function normaliseSpec(spec: PrintSpec, options: PrintOptions): PrintSpec {
  const tech = options.technologies.find((t) => t.value === spec.technology) ?? options.technologies[0];
  const material = tech.materials.find((m) => m.value === spec.material) ?? tech.materials[0];
  return {
    ...spec,
    technology: tech.value,
    material: material.value,
    colour: material.colours.includes(spec.colour) ? spec.colour : material.colours[0],
    layer_height: tech.layer_heights.includes(spec.layer_height)
      ? spec.layer_height
      : tech.layer_heights[Math.floor((tech.layer_heights.length - 1) / 2)],
    infill: tech.infill_options.length && !tech.infill_options.includes(spec.infill) ? tech.infill_options[1] ?? tech.infill_options[0] : spec.infill,
  };
}

function Group({ label, children, hint }: { label: string; children: ReactNode; hint?: string }) {
  return (
    <fieldset>
      <legend className="field-label">{label}</legend>
      {children}
      {hint && <p className="mt-1 text-xs text-muted">{hint}</p>}
    </fieldset>
  );
}

function Chips<T extends string | number>({ name, value, options, onPick, render }: {
  name: string; value: T; options: T[]; onPick: (v: T) => void; render?: (v: T) => ReactNode;
}) {
  return (
    <div className="flex flex-wrap gap-2">
      {options.map((o) => (
        <label key={String(o)} className={`spec cursor-pointer rounded-lg border-[1.5px] px-3 py-2 text-sm has-[:focus-visible]:outline has-[:focus-visible]:outline-3 has-[:focus-visible]:outline-[var(--focus)] ${
          value === o ? "border-brand bg-brand text-brand-fg" : "border-line bg-surface hover:border-accent"}`}>
          <input type="radio" name={name} className="sr-only" checked={value === o} onChange={() => onPick(o)} />
          {render ? render(o) : String(o)}
        </label>
      ))}
    </div>
  );
}

export default function PrintQuote() {
  const navigate = useNavigate();
  const [options, setOptions] = useState<PrintOptions | null>(null);
  const [optionsError, setOptionsError] = useState<string | null>(null);
  const [spec, setSpec] = useState<PrintSpec>({ technology: "fdm", material: "PLA", colour: "black", layer_height: "0.2", infill: 20, finish: "standard", quantity: 1, pincode: "" });
  const [file, setFile] = useState<File | null>(null);
  const [fileData, setFileData] = useState<ArrayBuffer | null>(null);
  const [uploadState, setUploadState] = useState<{ kind: "idle" | "uploading" | "analysing" | "ready" | "failed"; pct?: number; message?: string }>({ kind: "idle" });
  const [upload, setUpload] = useState<{ info: UploadInfo; token: string } | null>(null);
  const [result, setResult] = useState<PrintResult | null>(null);
  const [pending, setPending] = useState(false);
  const [priceError, setPriceError] = useState<string | null>(null);
  const [email, setEmail] = useState("");
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [saved, setSaved] = useState<SavedQuote | null>(null);
  const abort = useRef<AbortController | null>(null);

  useEffect(() => {
    api<PrintOptions>("/api/print/options/")
      .then((o) => {
        setOptions(o);
        setSpec((s) => normaliseSpec(s, o));
      })
      .catch((e: ApiError) => setOptionsError(e.message));
  }, []);

  const tech = options?.technologies.find((t) => t.value === spec.technology);
  const analysis = (upload?.info.analysis ?? null) as unknown as ModelAnalysis | null;
  const pincodeError = spec.pincode && !/^[1-9]\d{5}$/.test(spec.pincode) ? "Enter a 6-digit pincode." : null;

  // Live price (needs the analysed model: price is based on its measured volume)
  useEffect(() => {
    if (!options || !upload || pincodeError || !(spec.quantity >= 1)) return;
    setPending(true);
    const t = setTimeout(async () => {
      abort.current?.abort();
      const ctrl = new AbortController();
      abort.current = ctrl;
      try {
        const r = await api<PrintResult>("/api/print/price/", {
          json: { spec: { ...spec, pincode: spec.pincode || null }, upload_id: upload.info.id, upload_token: upload.token },
          signal: ctrl.signal,
        });
        setResult(r);
        setPriceError(null);
      } catch (e) {
        if (!ctrl.signal.aborted) setPriceError((e as ApiError).message);
      } finally {
        if (!ctrl.signal.aborted) setPending(false);
      }
    }, 300);
    return () => clearTimeout(t);
  }, [spec, upload, options, pincodeError]);

  const patch = (p: Partial<PrintSpec>) => {
    setSaved(null);
    setSpec((s) => (options ? normaliseSpec({ ...s, ...p }, options) : { ...s, ...p }));
  };

  async function onFile(f: File) {
    setFile(f);
    setUpload(null);
    setResult(null);
    setSaved(null);
    setFileData(await f.arrayBuffer());
    setUploadState({ kind: "uploading", pct: 0 });
    try {
      const res = await uploadFile(f, "model", (pct) => setUploadState(pct >= 100 ? { kind: "analysing" } : { kind: "uploading", pct }));
      setUpload({ info: res.upload, token: res.token });
      setUploadState({ kind: "ready" });
    } catch (e) {
      setUploadState({ kind: "failed", message: e instanceof ApiError ? e.message : "Upload failed. Please try again." });
    }
  }

  async function save(): Promise<SavedQuote | null> {
    if (!upload) return null;
    setSaving(true);
    setSaveError(null);
    try {
      const q = await api<SavedQuote>("/api/print/quotes/", {
        json: { spec: { ...spec, pincode: spec.pincode || null }, upload_id: upload.info.id, upload_token: upload.token, email, notes },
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

  const savedUrl = saved ? `/quote/saved/${saved.id}?key=${saved.key}` : null;
  const dims = analysis ? { x: analysis.x_mm, y: analysis.y_mm, z: analysis.z_mm } : null;
  const fitsWarning = useMemo(() => {
    if (!analysis || !tech) return null;
    const a = [analysis.x_mm, analysis.y_mm, analysis.z_mm].sort((p, q) => p - q);
    const b = [...tech.build_mm].sort((p, q) => p - q);
    return a.some((v, i) => v > b[i]) ? `Larger than the ${tech.label} build volume (${tech.build_mm.join(" × ")} mm).` : null;
  }, [analysis, tech]);

  return (
    <>
      <PageHeader eyebrow="3D printing" title="FDM and resin 3D printing">
        Upload an STL or OBJ, choose FDM or resin, and get an instant price based on the material your part actually uses.
      </PageHeader>
      {options?.rate_card_placeholder && (
        <div className="border-b border-copper/40 bg-copper/10">
          <p className="container-page py-2 text-sm" role="note"><strong>Demo rates:</strong> prices shown are placeholders while we finalise our rate card.</p>
        </div>
      )}
      <div className="container-page py-8 sm:py-10">
        {optionsError && <p role="alert" className="rounded-lg border border-danger/40 bg-danger/10 p-4 text-danger">3D printing quotes are unavailable right now ({optionsError}). Please <Link className="underline" to="/contact">contact us</Link>.</p>}
        {!options && !optionsError && <p role="status" className="text-muted">Loading…</p>}
        {options && tech && (
          <div className="grid gap-8 lg:grid-cols-[1.35fr_1fr]">
            <div className="space-y-6">
              <section aria-labelledby="pf-h" className="space-y-4">
                <h2 id="pf-h" className="text-xl">1. Your model</h2>
                <Dropzone
                  maxMb={options.max_upload_mb}
                  disabled={uploadState.kind === "uploading" || uploadState.kind === "analysing"}
                  onFile={onFile}
                  onReject={(message) => setUploadState({ kind: "failed", message })}
                  accept=".stl,.obj,model/stl,application/sla,model/obj"
                  pattern={MODEL_PATTERN}
                  wrongTypeMessage="Please choose an .stl or .obj file (export it from your CAD tool in millimetres)."
                  title="Drag and drop your STL or OBJ here"
                  hint="Fusion, SolidWorks, Onshape, Blender, Tinkercad · .stl or .obj"
                />
                {uploadState.kind === "failed" && <p role="alert" className="rounded-lg border border-danger/40 bg-danger/10 p-3 text-sm text-danger">{uploadState.message}</p>}
                {file && uploadState.kind !== "failed" && (
                  <div className="card p-4" aria-live="polite">
                    <p className="flex justify-between gap-3 text-sm"><span className="truncate font-medium">{file.name}</span><span className="spec shrink-0 text-muted">{fileSize(file.size)}</span></p>
                    {uploadState.kind === "uploading" && <p className="mt-2 text-xs text-muted">Uploading… {uploadState.pct}%</p>}
                    {uploadState.kind === "analysing" && <p className="mt-2 text-sm text-muted">Measuring your model…</p>}
                    {analysis && (
                      <>
                        <dl className="spec mt-3 grid grid-cols-2 gap-x-4 gap-y-1 text-sm sm:grid-cols-4">
                          <div><dt className="text-muted">size</dt><dd>{analysis.x_mm} × {analysis.y_mm} × {analysis.z_mm} mm</dd></div>
                          <div><dt className="text-muted">volume</dt><dd>{analysis.volume_cm3} cm³</dd></div>
                          <div><dt className="text-muted">surface</dt><dd>{analysis.surface_cm2} cm²</dd></div>
                          <div><dt className="text-muted">mesh</dt><dd>{analysis.watertight ? "watertight ✓" : "needs repair"}</dd></div>
                        </dl>
                        {analysis.warnings.length > 0 && <ul className="mt-3 space-y-1 rounded-lg bg-copper/10 p-3 text-sm">{analysis.warnings.map((w) => <li key={w}>⚠ {w}</li>)}</ul>}
                      </>
                    )}
                  </div>
                )}
                {fileData && file && <ModelViewer data={fileData} filename={file.name} colour={spec.colour} dims={dims} />}
              </section>

              <section aria-labelledby="ps-h" className="space-y-4">
                <h2 id="ps-h" className="text-xl">2. Print settings</h2>
                <div className="card space-y-6 p-5 sm:p-6">
                  <Group label="Technology">
                    <div className="grid gap-2 sm:grid-cols-2">
                      {options.technologies.map((t) => (
                        <label key={t.value} className={`cursor-pointer rounded-xl border-[1.5px] p-3 has-[:focus-visible]:outline has-[:focus-visible]:outline-3 has-[:focus-visible]:outline-[var(--focus)] ${spec.technology === t.value ? "border-brand bg-brand/5" : "border-line bg-surface hover:border-accent"}`}>
                          <input type="radio" name="tech" className="sr-only" checked={spec.technology === t.value} onChange={() => patch({ technology: t.value as Technology })} />
                          <span className="font-semibold">{t.label}</span>
                          <span className="mt-1 block text-sm text-muted">{t.value === "fdm" ? "Strong, economical functional parts" : "Fine detail and smooth surfaces"}</span>
                          <span className="spec mt-1 block text-xs text-muted">build {t.build_mm.join(" × ")} mm · {t.dispatch_days} working days</span>
                        </label>
                      ))}
                    </div>
                  </Group>
                  <Group label="Material">
                    <Chips name="mat" value={spec.material} options={tech.materials.map((m) => m.value)} onPick={(material) => patch({ material })}
                           render={(v) => <span className="font-sans">{tech.materials.find((m) => m.value === v)?.label}</span>} />
                  </Group>
                  <Group label="Colour">
                    <Chips name="col" value={spec.colour} options={tech.materials.find((m) => m.value === spec.material)?.colours ?? []} onPick={(colour) => patch({ colour })}
                           render={(c) => (<span className="flex items-center gap-1.5 font-sans capitalize"><span aria-hidden="true" className="h-3.5 w-3.5 rounded-full border border-black/20" style={{ background: MATERIAL_COLOUR[c] ?? "#999" }} />{c}</span>)} />
                  </Group>
                  <div className="grid gap-6 sm:grid-cols-2">
                    <Group label="Layer height" hint="Thinner layers: smoother surface, longer print, higher price.">
                      <Chips name="lh" value={spec.layer_height} options={tech.layer_heights} onPick={(layer_height) => patch({ layer_height })} render={(v) => `${v} mm`} />
                    </Group>
                    {spec.technology === "fdm" && (
                      <Group label="Infill" hint="20% suits most parts; 60–100% for strength.">
                        <Chips name="inf" value={spec.infill} options={tech.infill_options} onPick={(infill) => patch({ infill })} render={(v) => `${v}%`} />
                      </Group>
                    )}
                  </div>
                  <Group label="Finish">
                    <Chips name="fin" value={spec.finish} options={options.finishes.map((f) => f.value)} onPick={(finish) => patch({ finish })}
                           render={(v) => <span className="font-sans">{options.finishes.find((f) => f.value === v)?.label}</span>} />
                  </Group>
                  <Group label="Quantity">
                    <div className="flex flex-wrap items-center gap-2">
                      <Chips name="qty" value={options.quantities.includes(spec.quantity) ? spec.quantity : -1} options={options.quantities} onPick={(quantity) => patch({ quantity })} />
                      <label className="flex items-center gap-2 text-sm"><span className="text-muted">Custom</span>
                        <input className="field spec !min-h-10 w-24" type="number" min={1} inputMode="numeric" aria-label="Custom quantity"
                               value={options.quantities.includes(spec.quantity) ? "" : spec.quantity || ""} placeholder="e.g. 8"
                               onChange={(e) => patch({ quantity: Math.floor(e.target.valueAsNumber) })} />
                      </label>
                    </div>
                  </Group>
                  <div>
                    <label htmlFor="p-pin" className="field-label">Delivery pincode</label>
                    <input id="p-pin" className="field spec max-w-40" inputMode="numeric" autoComplete="postal-code" maxLength={6} placeholder="122001"
                           value={spec.pincode} aria-invalid={pincodeError ? true : undefined}
                           onChange={(e) => patch({ pincode: e.target.value.replace(/\D/g, "").slice(0, 6) })} />
                    {pincodeError && <p className="mt-1 text-sm text-danger">{pincodeError}</p>}
                  </div>
                </div>
              </section>
            </div>

            <aside aria-labelledby="pp-h" className="lg:sticky lg:top-20 lg:self-start">
              <div className="card space-y-5 p-5 sm:p-6">
                <h2 id="pp-h" className="text-xl">3. Price</h2>
                {!upload && <p className="text-sm text-muted">Upload your model to see the price: it's based on the volume we measure from your file.</p>}
                {fitsWarning && <p className="rounded-lg bg-copper/10 p-3 text-sm">{fitsWarning} We'll quote it manually (we can often split large parts).</p>}
                {result?.dispatch?.[spec.technology] && result.status === "priced" && (
                  <p className="spec text-sm">dispatch by {longDate(result.dispatch[spec.technology]!)}</p>
                )}
                {upload && <PriceSummary result={result} pending={pending} error={priceError} unit="part" />}
                <div className="space-y-3 border-t border-line pt-4">
                  {upload && !saved && (
                    <>
                      <div><label htmlFor="p-email" className="field-label">Email (optional)</label>
                        <input id="p-email" className="field" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="Needed for manual quotes" /></div>
                      <div><label htmlFor="p-notes" className="field-label">Notes (optional)</label>
                        <textarea id="p-notes" className="field min-h-20" maxLength={2000} value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="Orientation, tolerances, threads, colour matching…" /></div>
                      <button type="button" className={`btn w-full ${result?.status === "manual" ? "btn-primary" : "btn-outline"}`} onClick={save}
                              disabled={saving || !result || (result.status === "manual" && !email)}>
                        {saving ? "Saving…" : result?.status === "manual" ? "Request manual quote" : `Save quote (valid ${options.quote_valid_days} days)`}
                      </button>
                      {saveError && <p role="alert" className="text-sm text-danger">{saveError}</p>}
                    </>
                  )}
                  {saved && savedUrl && (
                    <div role="status" className="rounded-lg border border-ok/40 bg-ok/10 p-3 text-sm">
                      <p className="font-semibold">Quote {saved.reference} saved.</p>
                      <Link to={savedUrl} className="spec mt-1 block break-all text-accent-text underline">{typeof window !== "undefined" ? window.location.origin : ""}{savedUrl}</Link>
                    </div>
                  )}
                  {result?.status !== "manual" && (
                    <button type="button" className="btn btn-primary w-full" disabled={!upload || !result || saving || pending}
                            onClick={async () => { const q = saved ?? (await save()); if (q) navigate(`/checkout/${q.id}?key=${q.key}`); }}>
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
