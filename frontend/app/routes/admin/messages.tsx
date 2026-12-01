import { useEffect, useState } from "react";

import { api } from "~/lib/api";
import { dateTime } from "~/lib/orders";

type Msg = { id: string; name: string; email: string; phone: string; company: string; topic_label: string; message: string; created_at: string; is_handled: boolean };

export default function Messages() {
  const [open, setOpen] = useState(true);
  const [rows, setRows] = useState<Msg[] | null>(null);
  const load = () => api<Msg[]>(`/api/admin/messages/${open ? "?open=1" : ""}`).then(setRows);
  useEffect(() => { load(); }, [open]);
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl">Contact messages</h1>
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" className="h-4 w-4 accent-[var(--brand)]" checked={open} onChange={(e) => setOpen(e.target.checked)} /> Only unhandled</label>
      </div>
      {!rows ? <p role="status" className="text-muted">Loading…</p> : rows.length === 0 ? <p className="card border-dashed p-8 text-center text-muted">No messages.</p> : (
        <ul className="space-y-3">
          {rows.map((m) => (
            <li key={m.id} className={`card p-4 ${m.is_handled ? "opacity-70" : ""}`}>
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <p className="font-semibold">{m.name} <span className="font-normal text-muted">· {m.topic_label}</span></p>
                  <p className="text-sm"><a className="text-accent-text underline" href={`mailto:${m.email}`}>{m.email}</a>{m.phone && ` · ${m.phone}`}{m.company && ` · ${m.company}`}</p>
                </div>
                <span className="text-xs text-muted">{dateTime(m.created_at)}</span>
              </div>
              <p className="mt-2 whitespace-pre-line text-sm">{m.message}</p>
              <button type="button" className="btn btn-outline mt-3 !min-h-9" onClick={async () => { await api(`/api/admin/messages/${m.id}/`, { method: "PATCH", json: { is_handled: !m.is_handled } }); load(); }}>
                {m.is_handled ? "Mark as not handled" : "Mark as handled"}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
