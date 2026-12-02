import { useEffect, useState } from "react";

import { ModelViewer } from "~/components/print/ModelViewer";
import { BoardPreview } from "~/components/quote/BoardPreview";
import type { BoardSvgs } from "~/lib/quote/preview";

type Props = {
  kind: "gerber" | "model";
  data: ArrayBuffer | null;
  filename: string;
  spec: Record<string, unknown>;
  loading?: boolean;
  error?: string | null;
  dims?: { x: number; y: number; z: number } | null;
};

/** Board preview for Gerber ZIPs, interactive 3D viewer for STL/OBJ models. */
export function DesignPreview({ kind, data, filename, spec, loading = false, error = null, dims }: Props) {
  const [svgs, setSvgs] = useState<BoardSvgs | null>(null);
  const [renderError, setRenderError] = useState<string | null>(null);
  useEffect(() => {
    if (kind !== "gerber" || !data) return;
    setSvgs(null);
    import("~/lib/quote/preview")
      .then(({ renderBoardFromZip }) => renderBoardFromZip(data))
      .then(setSvgs)
      .catch(() => setRenderError("Preview unavailable."));
  }, [kind, data]);

  if (kind === "model") {
    if (error) return <p className="card p-4 text-sm text-muted">{error}</p>;
    return <ModelViewer data={data} filename={filename} colour={String(spec.colour ?? "grey")} dims={dims} />;
  }
  return (
    <BoardPreview
      svgs={svgs}
      loading={loading || (!!data && !svgs && !renderError)}
      error={error ?? renderError}
      mask={String(spec.mask_colour ?? "green")}
      silk={String(spec.silk_colour ?? "white")}
      finish={String(spec.finish ?? "HASL_LF")}
    />
  );
}
