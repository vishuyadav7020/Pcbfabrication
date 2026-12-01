import { describe, expect, it } from "vitest";

import { checkFile } from "~/components/quote/Dropzone";
import { layersFor, validateSpec } from "~/routes/quote";

import { rupees } from "./format";
import { recolour } from "./preview";
import { DEFAULT_SPEC } from "./types";

describe("quote helpers", () => {
  it("formats paise as Indian rupees", () => {
    expect(rupees(243552)).toBe("₹2,435.52");
    expect(rupees(12345678900)).toBe("₹12,34,56,789.00");
  });

  it("picks the smallest supported layer count for detected copper", () => {
    expect(layersFor(1, [1, 2, 4, 6])).toBe(1);
    expect(layersFor(3, [1, 2, 4, 6])).toBe(4);
    expect(layersFor(8, [1, 2, 4, 6])).toBe(6);
    expect(layersFor(0, [1, 2, 4, 6])).toBe(1);
  });

  it("validates the spec client-side", () => {
    expect(validateSpec(DEFAULT_SPEC)).toEqual({});
    const e = validateSpec({ ...DEFAULT_SPEC, width_mm: NaN, quantity: 0, pincode: "0123" });
    expect(Object.keys(e).sort()).toEqual(["pincode", "quantity", "width_mm"]);
  });

  it("checks files before upload", () => {
    const zip = new File(["PK"], "board.zip");
    expect(checkFile(zip, 25)).toBeNull();
    expect(checkFile(new File(["x"], "board.rar"), 25)).toMatch(/\.zip/);
    expect(checkFile(new File([new Uint8Array(2 * 1024 * 1024)], "big.zip"), 1)).toMatch(/limit is 1 MB/);
  });

  it("recolours the preview to the chosen mask, silk and finish", () => {
    const svg = '<g fill="#004200"/><g color="#fff"/><g color="#c93"/>';
    const out = recolour(svg, { mask: "blue", silk: "white", finish: "ENIG" });
    expect(out).toContain('fill="#163f87"');
    expect(out).toContain('color="#d9b45a"');
    expect(recolour(svg, { mask: "white", silk: "black", finish: "HASL_LF" })).toContain('color="#111"');
  });
});
