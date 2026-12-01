/**
 * In-browser board preview: unzip with fflate, render with @tracespace/core.
 * Loaded lazily (dynamic import) so it doesn't weigh down the rest of the site.
 */
import { unzip, type Unzipped } from "fflate";

export interface BoardSvgs {
  top: string;
  bottom: string;
}

const MAX_UNZIPPED = 150 * 1024 * 1024;
const SKIP = /(^|\/)(__MACOSX\/|\.)|\.(zip|pdf|png|jpe?g|csv|xlsx?|pos|gbrjob|json|md|html?)$/i;

function unzipAsync(data: Uint8Array): Promise<Unzipped> {
  let total = 0;
  return new Promise((resolve, reject) =>
    unzip(
      data,
      {
        filter: (f) => {
          if (SKIP.test(f.name) || f.name.endsWith("/")) return false;
          total += f.originalSize;
          if (total > MAX_UNZIPPED) throw new Error("ZIP too large to preview");
          return true;
        },
      },
      (err, out) => (err ? reject(err) : resolve(out)),
    ),
  );
}

export async function renderBoardFromZip(data: ArrayBuffer): Promise<BoardSvgs> {
  const entries = await unzipAsync(new Uint8Array(data));
  const files = Object.entries(entries).map(
    ([name, bytes]) => new File([bytes as BlobPart], name.split("/").pop() ?? name),
  );
  if (!files.length) throw new Error("No files to preview");
  const { read, plot, renderLayers, renderBoard, stringifySvg } = await import("@tracespace/core");
  const board = renderBoard(renderLayers(plot(await read(files))));
  return { top: stringifySvg(board.top), bottom: stringifySvg(board.bottom) };
}

const MASK: Record<string, string> = {
  green: "#0b5a2a", black: "#111111", blue: "#163f87", red: "#8e1515", white: "#e9e9e4",
};

/** Recolour tracespace's default mask/silk/finish to match the chosen spec. */
export function recolour(svg: string, opts: { mask: string; silk: string; finish: string }): string {
  const silk = opts.silk === "black" || (opts.mask === "white" && opts.silk !== "white") ? "#111" : "#fff";
  return svg
    .replace('fill="#004200"', `fill="${MASK[opts.mask] ?? MASK.green}"`)
    .replace('color="#fff"', `color="${silk}"`)
    .replace('color="#c93"', `color="${opts.finish === "ENIG" ? "#d9b45a" : "#c8ccd0"}"`);
}
