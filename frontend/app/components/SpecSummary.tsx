/** Spec rows as described by the server (works for PCB and 3D printing). */
export function SpecSummary({ rows, className }: { rows: string[][]; className?: string }) {
  return (
    <dl className={`space-y-1.5 text-sm ${className ?? ""}`}>
      {rows
        .filter(([k]) => k !== "Service")
        .map(([k, v]) => (
          <div key={k} className="flex justify-between gap-4">
            <dt className="text-muted">{k}</dt>
            <dd className="spec text-right">{v}</dd>
          </div>
        ))}
    </dl>
  );
}
