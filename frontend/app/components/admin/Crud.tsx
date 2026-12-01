/**
 * Generic add / edit / remove table for simple staff lists
 * (couriers, partner fabs, capabilities, FAQs, holidays).
 */
import { useCallback, useEffect, useId, useState, type ReactNode } from "react";

import { api, ApiError } from "~/lib/api";

export type FieldDef = {
  name: string;
  label: string;
  type?: "text" | "textarea" | "number" | "checkbox" | "date" | "url" | "multiselect";
  options?: { value: string; label: string }[];
  placeholder?: string;
  hint?: string;
  required?: boolean;
  wide?: boolean;
};

export type ColumnDef<T> = { label: string; render: (row: T) => ReactNode; className?: string };

type Props<T extends { id: string }> = {
  endpoint: string; // e.g. /api/admin/couriers/
  title: string;
  noun: string; // "courier"
  columns: ColumnDef<T>[];
  fields: FieldDef[];
  empty: Record<string, unknown>;
  intro?: ReactNode;
  confirmRemove?: (row: T) => string;
  query?: string;
};

export function Crud<T extends { id: string }>({ endpoint, title, noun, columns, fields, empty, intro, confirmRemove, query = "" }: Props<T>) {
  const [rows, setRows] = useState<T[] | null>(null);
  const [editing, setEditing] = useState<Record<string, unknown> | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [notice, setNotice] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const uid = useId();

  const load = useCallback(() => {
    api<T[]>(endpoint + query).then(setRows).catch((e: ApiError) => setNotice({ ok: false, text: e.message }));
  }, [endpoint, query]);
  useEffect(load, [load]);

  async function save() {
    if (!editing) return;
    setBusy(true);
    setErrors({});
    try {
      const { id, ...body } = editing as { id?: string };
      await api(id ? `${endpoint}${id}/` : endpoint, { method: id ? "PATCH" : "POST", json: body });
      setNotice({ ok: true, text: `${noun[0].toUpperCase()}${noun.slice(1)} ${id ? "updated" : "added"}.` });
      setEditing(null);
      load();
    } catch (e) {
      const err = e as ApiError;
      setErrors(Object.fromEntries(Object.entries(err.fields ?? {}).map(([k, v]) => [k, String(Array.isArray(v) ? v[0] : v)])));
      setNotice({ ok: false, text: err.message });
    } finally {
      setBusy(false);
    }
  }

  async function remove(row: T) {
    if (!window.confirm(confirmRemove?.(row) ?? `Remove this ${noun}?`)) return;
    try {
      const r = await api<{ message?: string } | undefined>(`${endpoint}${row.id}/`, { method: "DELETE" });
      setNotice({ ok: true, text: r?.message ?? `${noun[0].toUpperCase()}${noun.slice(1)} removed.` });
      load();
    } catch (e) {
      setNotice({ ok: false, text: (e as ApiError).message });
    }
  }

  const set = (name: string, value: unknown) => setEditing((x) => ({ ...x, [name]: value }));

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl">{title}</h1>
          {intro && <div className="mt-1 max-w-2xl text-sm text-muted">{intro}</div>}
        </div>
        <button type="button" className="btn btn-primary" onClick={() => { setEditing({ ...empty }); setErrors({}); }}>
          + Add {noun}
        </button>
      </div>
      {notice && <p role="status" className={`rounded-lg p-3 text-sm ${notice.ok ? "bg-ok/10 text-ok" : "bg-danger/10 text-danger"}`}>{notice.text}</p>}

      {editing && (
        <form
          className="card space-y-4 border-brand/50 p-5"
          onSubmit={(e) => { e.preventDefault(); save(); }}
          aria-label={editing.id ? `Edit ${noun}` : `Add ${noun}`}
        >
          <h2 className="text-lg">{editing.id ? `Edit ${noun}` : `New ${noun}`}</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            {fields.map((f) => {
              const id = `${uid}-${f.name}`;
              const v = editing[f.name];
              const err = errors[f.name];
              const common = { id, "aria-invalid": err ? true : undefined, "aria-describedby": err || f.hint ? `${id}-d` : undefined };
              return (
                <div key={f.name} className={f.wide || f.type === "textarea" ? "sm:col-span-2" : ""}>
                  {f.type === "checkbox" ? (
                    <label className="flex items-center gap-2 pt-6">
                      <input type="checkbox" className="h-4 w-4 accent-[var(--brand)]" checked={Boolean(v)} onChange={(e) => set(f.name, e.target.checked)} {...common} />
                      {f.label}
                    </label>
                  ) : f.type === "multiselect" ? (
                    <fieldset>
                      <legend className="field-label">{f.label}</legend>
                      <div className="flex flex-wrap gap-3">
                        {f.options!.map((o) => {
                          const list = (v as string[]) ?? [];
                          return (
                            <label key={o.value} className="flex items-center gap-2">
                              <input type="checkbox" className="h-4 w-4 accent-[var(--brand)]" checked={list.includes(o.value)}
                                     onChange={(e) => set(f.name, e.target.checked ? [...list, o.value] : list.filter((x) => x !== o.value))} />
                              {o.label}
                            </label>
                          );
                        })}
                      </div>
                    </fieldset>
                  ) : (
                    <>
                      <label htmlFor={id} className="field-label">{f.label}</label>
                      {f.type === "textarea" ? (
                        <textarea className="field min-h-24" value={(v as string) ?? ""} onChange={(e) => set(f.name, e.target.value)} placeholder={f.placeholder} {...common} />
                      ) : (
                        <input
                          className="field"
                          type={f.type === "number" ? "number" : f.type === "date" ? "date" : "text"}
                          value={v === null || v === undefined ? "" : String(v)}
                          onChange={(e) => set(f.name, f.type === "number" ? (e.target.value === "" ? null : Number(e.target.value)) : e.target.value)}
                          placeholder={f.placeholder}
                          required={f.required}
                          {...common}
                        />
                      )}
                    </>
                  )}
                  {(err || f.hint) && <p id={`${id}-d`} className={`mt-1 text-xs ${err ? "text-danger" : "text-muted"}`}>{err ?? f.hint}</p>}
                </div>
              );
            })}
          </div>
          <div className="flex gap-2">
            <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Saving…" : "Save"}</button>
            <button type="button" className="btn btn-outline" onClick={() => setEditing(null)}>Cancel</button>
          </div>
        </form>
      )}

      {!rows ? (
        <p role="status" className="text-muted">Loading…</p>
      ) : rows.length === 0 ? (
        <p className="card border-dashed p-8 text-center text-muted">Nothing here yet. Use “Add {noun}”.</p>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-line">
          <table className="w-full min-w-[40rem] bg-surface text-left text-sm">
            <thead className="bg-surface-2">
              <tr>
                {columns.map((c) => <th key={c.label} scope="col" className="px-3 py-2.5 font-semibold">{c.label}</th>)}
                <th scope="col" className="px-3 py-2.5 text-right font-semibold">Actions</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id} className="border-t border-line align-top">
                  {columns.map((c) => <td key={c.label} className={`px-3 py-2.5 ${c.className ?? ""}`}>{c.render(r)}</td>)}
                  <td className="whitespace-nowrap px-3 py-2.5 text-right">
                    <button type="button" className="text-accent-text underline" onClick={() => { setEditing({ ...r }); setErrors({}); window.scrollTo({ top: 0, behavior: "smooth" }); }}>Edit</button>
                    <button type="button" className="ml-3 text-danger underline" onClick={() => remove(r)}>Remove</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

/** Rupee amount input stored as integer paise. */
export function MoneyInput({ id, value, onChange, label, hint }: { id: string; value: number | null | undefined; onChange: (paise: number | null) => void; label: string; hint?: string }) {
  const [text, setText] = useState(value == null ? "" : (value / 100).toFixed(2));
  useEffect(() => setText(value == null ? "" : (value / 100).toFixed(2)), [value]);
  return (
    <div>
      <label htmlFor={id} className="field-label">{label}</label>
      <div className="flex items-center gap-2">
        <span className="spec text-muted">₹</span>
        <input
          id={id}
          className="field spec"
          inputMode="decimal"
          value={text}
          onChange={(e) => setText(e.target.value.replace(/[^\d.]/g, ""))}
          onBlur={() => onChange(text === "" ? null : Math.round(parseFloat(text) * 100))}
        />
      </div>
      {hint && <p className="mt-1 text-xs text-muted">{hint}</p>}
    </div>
  );
}

export function Stars({ value }: { value: number | null }) {
  if (value == null) return <span className="text-muted">—</span>;
  return <span className="spec" aria-label={`${value} out of 5`}>{"★".repeat(Math.round(value))}<span className="text-line">{"★".repeat(5 - Math.round(value))}</span> {value}</span>;
}
