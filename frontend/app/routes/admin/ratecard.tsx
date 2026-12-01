import { useEffect, useMemo, useState, type ReactNode } from "react";

import { api, ApiError } from "~/lib/api";
import { dateTime } from "~/lib/orders";

type Json = string | number | boolean | null | Json[] | { [k: string]: Json };
type Card = { id: string; version: number; is_active: boolean; note: string; created_at: string; created_by: string | null; is_placeholder: boolean; quotes: number; data?: Record<string, Json> };

// Keys whose numbers are money (stored in paise, edited in rupees).
const MONEY = new Set(["setup", "per_cm2", "min_order_value", "enig_setup", "enig_per_cm2", "mask_colour_setup", "silk_colour_setup",
  "small_drill_setup", "etest_setup", "etest_per_board", "base", "per_500g"]);
const PCT = new Set(["thickness_pct", "copper_2oz_pct", "small_drill_pct", "markup_pct", "gst_pct"]);
const LABELS: Record<string, string> = {
  lanes: "Lanes", express: "Express (India)", economy: "Economy (overseas)", setup: "Setup per order, by layer count",
  per_cm2: "Price per cm² of board, by layer count", dispatch_days: "Dispatch (working days), by layer count",
  min_order_value: "Minimum order value", thickness_pct: "Thickness surcharge %", copper_2oz_pct: "2 oz copper surcharge %",
  enig_setup: "ENIG setup", enig_per_cm2: "ENIG per cm²", mask_colour_setup: "Mask colour setup", silk_colour_setup: "Silkscreen colour setup",
  small_drill_threshold_mm: "Small drill below (mm)", small_drill_setup: "Small drill setup", small_drill_pct: "Small drill surcharge %",
  etest_setup: "Electrical test setup", etest_per_board: "Electrical test per board", quantity_breaks: "Quantity breaks [min qty, discount % on area]",
  markup_pct: "Markup %", gst_pct: "GST %", shipping_zones: "Shipping zones", pincode_zones: "Pincode prefix → zone (* = everything else)",
  packaging_grams: "Packaging weight (g)", board_density_g_cm3: "Board density (g/cm³)", cutoff_hour_ist: "Order cut-off hour (IST, 24h)",
  limits: "Instant-quote limits (outside → manual quote)", max_w_mm: "Max width (mm) by layers", max_h_mm: "Max height (mm) by layers",
  min_side_mm: "Min board side (mm)", min_drill_mm: "Min drill (mm)", min_trace_mm: "Min trace (mm)", max_quantity: "Max quantity",
  max_total_area_m2: "Max total area (m²)", base: "First 500 g", per_500g: "Each extra 500 g", label: "Label", notes: "Notes",
};
const human = (k: string) => LABELS[k] ?? (/^\d+$/.test(k) ? `${k} layer${k === "1" ? "" : "s"}` : k.replace(/_/g, " "));

function flatten(o: Json, path = ""): Record<string, Json> {
  if (o && typeof o === "object" && !Array.isArray(o)) {
    return Object.entries(o).reduce((acc, [k, v]) => ({ ...acc, ...flatten(v, path ? `${path}.${k}` : k) }), {});
  }
  return { [path]: Array.isArray(o) ? JSON.stringify(o) : o };
}

function setIn(obj: Record<string, Json>, path: string[], value: Json): Record<string, Json> {
  const [head, ...rest] = path;
  return { ...obj, [head]: rest.length ? setIn((obj[head] as Record<string, Json>) ?? {}, rest, value) : value };
}

function Leaf({ path, value, money, onChange }: { path: string[]; value: Json; money: boolean; onChange: (v: Json) => void }) {
  const id = `rc-${path.join("-")}`;
  const key = path[path.length - 1];
  const [text, setText] = useState(money && typeof value === "number" ? String(value / 100) : String(value ?? ""));
  useEffect(() => setText(money && typeof value === "number" ? String(value / 100) : String(value ?? "")), [value, money]);
  if (typeof value === "boolean") {
    return <label className="flex items-center gap-2 text-sm"><input id={id} type="checkbox" className="h-4 w-4 accent-[var(--brand)]" checked={value} onChange={(e) => onChange(e.target.checked)} />{human(key)}</label>;
  }
  return (
    <div className="flex items-center justify-between gap-3 py-1">
      <label htmlFor={id} className="text-sm">{human(key)}</label>
      <span className="flex items-center gap-1">
        {money && <span className="spec text-sm text-muted">₹</span>}
        <input id={id} className="field spec !min-h-9 w-32 text-right" value={text}
               inputMode={typeof value === "number" ? "decimal" : "text"}
               onChange={(e) => setText(e.target.value)}
               onBlur={() => {
                 if (typeof value === "number") {
                   const n = parseFloat(text);
                   if (!Number.isNaN(n)) onChange(money ? Math.round(n * 100) : n);
                   else setText(String(money ? (value as number) / 100 : value));
                 } else onChange(text);
               }} />
        {PCT.has(path[0]) && <span className="spec text-sm text-muted">%</span>}
      </span>
    </div>
  );
}

function Node({ path, value, money, onChange }: { path: string[]; value: Json; money: boolean; onChange: (p: string[], v: Json) => void }) {
  const key = path[path.length - 1];
  const isMoney = money || MONEY.has(key);
  if (key === "quantity_breaks" && Array.isArray(value)) {
    const rows = value as number[][];
    return (
      <fieldset className="rounded-lg border border-line p-3">
        <legend className="px-1 text-sm font-semibold">{human(key)}</legend>
        {rows.map((r, i) => (
          <div key={i} className="flex items-center gap-2 py-1 text-sm">
            <span className="text-muted">from</span>
            <input aria-label={`Break ${i + 1} minimum quantity`} className="field spec !min-h-9 w-24" type="number" value={r[0]} onChange={(e) => onChange(path, rows.map((x, j) => j === i ? [Number(e.target.value), x[1]] : x))} />
            <span className="text-muted">boards:</span>
            <input aria-label={`Break ${i + 1} discount percent`} className="field spec !min-h-9 w-20" type="number" value={r[1]} onChange={(e) => onChange(path, rows.map((x, j) => j === i ? [x[0], Number(e.target.value)] : x))} />
            <span className="text-muted">% off</span>
            <button type="button" className="text-danger underline" onClick={() => onChange(path, rows.filter((_, j) => j !== i))}>remove</button>
          </div>
        ))}
        <button type="button" className="mt-1 text-sm text-accent-text underline" onClick={() => onChange(path, [...rows, [1000, 25]])}>+ add break</button>
      </fieldset>
    );
  }
  if (value && typeof value === "object" && !Array.isArray(value)) {
    const entries = Object.entries(value);
    const leafy = entries.every(([, v]) => typeof v !== "object" || v === null);
    return (
      <fieldset className={`rounded-lg border border-line p-3 ${leafy ? "" : "space-y-3"}`}>
        <legend className="px-1 text-sm font-semibold">{human(key)}</legend>
        {entries.map(([k, v]) => <Node key={k} path={[...path, k]} value={v} money={isMoney} onChange={onChange} />)}
      </fieldset>
    );
  }
  return <Leaf path={path} value={value} money={isMoney && typeof value === "number"} onChange={(v) => onChange(path, v)} />;
}

const SECTIONS: { title: string; keys: string[] }[] = [
  { title: "Lane prices", keys: ["lanes"] },
  { title: "Surcharges", keys: ["thickness_pct", "copper_2oz_pct", "enig_setup", "enig_per_cm2", "mask_colour_setup", "silk_colour_setup", "small_drill_threshold_mm", "small_drill_setup", "small_drill_pct", "etest_setup", "etest_per_board"] },
  { title: "Discounts, markup & tax", keys: ["quantity_breaks", "markup_pct", "gst_pct"] },
  { title: "Shipping", keys: ["shipping_zones", "pincode_zones", "packaging_grams", "board_density_g_cm3"] },
  { title: "Dispatch & limits", keys: ["cutoff_hour_ist", "limits"] },
];

export default function RateCardPage() {
  const [active, setActive] = useState<Card | null>(null);
  const [history, setHistory] = useState<Card[]>([]);
  const [draft, setDraft] = useState<Record<string, Json> | null>(null);
  const [note, setNote] = useState("");
  const [mode, setMode] = useState<"form" | "json">("form");
  const [jsonText, setJsonText] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [viewing, setViewing] = useState<Card | null>(null);

  const load = () => api<{ active: Card; history: Card[] }>("/api/admin/ratecards/").then((r) => {
    setActive(r.active);
    setHistory(r.history);
    setDraft(r.active.data!);
    setJsonText(JSON.stringify(r.active.data, null, 2));
  });
  useEffect(() => { load(); }, []);

  const changes = useMemo(() => {
    if (!active?.data || !draft) return [];
    const a = flatten(active.data), b = flatten(draft);
    return [...new Set([...Object.keys(a), ...Object.keys(b)])].filter((k) => a[k] !== b[k]).map((k) => ({ k, from: a[k], to: b[k] }));
  }, [active, draft]);

  async function publish() {
    let data = draft;
    if (mode === "json") {
      try { data = JSON.parse(jsonText); } catch { setMsg({ ok: false, text: "The JSON isn't valid. Check for missing commas or quotes." }); return; }
    }
    try {
      const c = await api<Card>("/api/admin/ratecards/", { json: { data, note } });
      setMsg({ ok: true, text: `Published rate card v${c.version}. New quotes use it now; existing quotes keep their prices.` });
      setNote("");
      load();
    } catch (e) {
      setMsg({ ok: false, text: (e as ApiError).message });
    }
  }

  if (!active || !draft) return <p role="status" className="text-muted">Loading rate card…</p>;
  const onChange = (p: string[], v: Json) => setDraft((d) => setIn(d!, p, v));
  const section = (keys: string[]): ReactNode => keys.filter((k) => k in draft).map((k) => <Node key={k} path={[k]} value={draft[k]} money={false} onChange={onChange} />);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl">Rate card <span className="spec text-base text-muted">v{active.version} active</span></h1>
          <p className="max-w-2xl text-sm text-muted">Publishing creates a new version. Quotes already saved keep the version they were priced with.</p>
        </div>
        <div role="group" aria-label="Editor mode" className="flex rounded-lg border border-line p-0.5 text-sm">
          {(["form", "json"] as const).map((m) => (
            <button key={m} type="button" aria-pressed={mode === m} onClick={() => { if (m === "json") setJsonText(JSON.stringify(draft, null, 2)); else { try { setDraft(JSON.parse(jsonText)); } catch { /* keep form */ } } setMode(m); }}
                    className={`rounded-md px-3 py-1 ${mode === m ? "bg-brand text-brand-fg" : ""}`}>{m === "form" ? "Form" : "Advanced (JSON)"}</button>
          ))}
        </div>
      </div>
      {active.is_placeholder && <p role="alert" className="rounded-lg border border-copper/60 bg-copper/10 p-3 text-sm"><strong>These are placeholder numbers.</strong> Enter your real rates, untick “is placeholder” below, and publish.</p>}

      {mode === "form" ? (
        <div className="grid gap-5 lg:grid-cols-2">
          {SECTIONS.map((s) => <section key={s.title} className="card space-y-3 p-4"><h2 className="text-lg">{s.title}</h2>{section(s.keys)}</section>)}
          <section className="card space-y-2 p-4"><h2 className="text-lg">Flags</h2><Node path={["is_placeholder"]} value={draft.is_placeholder ?? false} money={false} onChange={onChange} /><Node path={["notes"]} value={draft.notes ?? ""} money={false} onChange={onChange} /></section>
        </div>
      ) : (
        <textarea aria-label="Rate card JSON" className="field spec min-h-[32rem] text-xs" value={jsonText} onChange={(e) => setJsonText(e.target.value)} spellCheck={false} />
      )}

      <section className="card space-y-3 p-4">
        <h2 className="text-lg">Publish</h2>
        {mode === "form" && (changes.length ? (
          <details open><summary className="cursor-pointer text-sm">{changes.length} change(s) from v{active.version}</summary>
            <ul className="spec mt-2 max-h-56 space-y-0.5 overflow-auto text-xs">{changes.map((c) => <li key={c.k}>{c.k}: <span className="text-danger line-through">{String(c.from)}</span> → <span className="text-ok">{String(c.to)}</span></li>)}</ul>
          </details>
        ) : <p className="text-sm text-muted">No changes yet.</p>)}
        <label htmlFor="rc-note" className="field-label">What changed?</label>
        <input id="rc-note" className="field" value={note} onChange={(e) => setNote(e.target.value)} placeholder="e.g. Real Express rates from partner quotes, Dec 2026" />
        {msg && <p role="status" className={`text-sm ${msg.ok ? "text-ok" : "text-danger"}`}>{msg.text}</p>}
        <div className="flex gap-2">
          <button type="button" className="btn btn-primary" disabled={!note.trim() || (mode === "form" && !changes.length)} onClick={publish}>Publish new version</button>
          <button type="button" className="btn btn-outline" onClick={() => { setDraft(active.data!); setJsonText(JSON.stringify(active.data, null, 2)); setMsg(null); }}>Discard changes</button>
        </div>
      </section>

      <section className="card p-4">
        <h2 className="text-lg">History</h2>
        <table className="mt-2 w-full text-sm">
          <thead><tr className="text-left text-muted"><th scope="col" className="py-1">Version</th><th scope="col">Note</th><th scope="col">By</th><th scope="col">Quotes</th><th scope="col" /></tr></thead>
          <tbody>
            {history.map((c) => (
              <tr key={c.id} className="border-t border-line">
                <td className="spec py-1.5">v{c.version}{c.is_active && <span className="ml-1 text-ok">active</span>}{c.is_placeholder && <span className="ml-1 text-accent-text">placeholder</span>}</td>
                <td>{c.note}<span className="block text-xs text-muted">{dateTime(c.created_at)}</span></td>
                <td className="text-xs">{c.created_by ?? "system"}</td>
                <td className="spec">{c.quotes}</td>
                <td className="text-right"><button type="button" className="text-accent-text underline" onClick={async () => setViewing(await api<Card>(`/api/admin/ratecards/${c.version}/`))}>View</button></td>
              </tr>
            ))}
          </tbody>
        </table>
        {viewing && (
          <div className="mt-3 space-y-2">
            <div className="flex justify-between"><p className="text-sm font-semibold">v{viewing.version} (read-only)</p>
              <span className="flex gap-3 text-sm"><button type="button" className="text-accent-text underline" onClick={() => { setDraft(viewing.data!); setJsonText(JSON.stringify(viewing.data, null, 2)); setViewing(null); window.scrollTo({ top: 0 }); }}>Load into editor</button>
                <button type="button" className="underline" onClick={() => setViewing(null)}>Close</button></span></div>
            <pre className="spec max-h-80 overflow-auto rounded bg-surface-2 p-3 text-xs">{JSON.stringify(viewing.data, null, 2)}</pre>
          </div>
        )}
      </section>
    </div>
  );
}
