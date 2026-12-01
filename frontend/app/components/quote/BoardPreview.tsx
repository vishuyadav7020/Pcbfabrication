import { useMemo, useState } from "react";

import { recolour, type BoardSvgs } from "~/lib/quote/preview";

type Props = {
  svgs: BoardSvgs | null;
  loading: boolean;
  error: string | null;
  mask: string;
  silk: string;
  finish: string;
};

export function BoardPreview({ svgs, loading, error, mask, silk, finish }: Props) {
  const [side, setSide] = useState<"top" | "bottom">("top");
  const src = useMemo(() => {
    if (!svgs) return null;
    const svg = recolour(svgs[side], { mask, silk, finish });
    return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
  }, [svgs, side, mask, silk, finish]);

  return (
    <figure className="card overflow-hidden">
      <div className="flex items-center justify-between border-b border-line px-4 py-2">
        <figcaption className="text-sm font-semibold">Board preview</figcaption>
        <div role="group" aria-label="Board side" className="flex rounded-lg border border-line p-0.5 text-sm">
          {(["top", "bottom"] as const).map((s) => (
            <button
              key={s}
              type="button"
              aria-pressed={side === s}
              onClick={() => setSide(s)}
              className={`rounded-md px-3 py-1 capitalize ${side === s ? "bg-brand text-brand-fg" : "text-fg"}`}
            >
              {s}
            </button>
          ))}
        </div>
      </div>
      <div className="grid aspect-[4/3] place-items-center bg-[repeating-linear-gradient(45deg,var(--surface-2)_0_8px,var(--surface)_8px_16px)] p-4">
        {loading && <p role="status" className="text-sm text-muted">Rendering preview…</p>}
        {!loading && error && <p className="max-w-xs text-center text-sm text-muted">{error}</p>}
        {!loading && !error && src && (
          <img
            src={src}
            alt={`${side === "top" ? "Top" : "Bottom"} side of your board, rendered from your Gerber files`}
            className={`max-h-full max-w-full drop-shadow-lg ${side === "bottom" ? "-scale-x-100" : ""}`}
          />
        )}
        {!loading && !error && !src && <p className="text-sm text-muted">Upload a ZIP to see your board.</p>}
      </div>
    </figure>
  );
}
