import { describe, expect, it } from "vitest";

import { normaliseSpec } from "~/routes/print";

import type { PrintOptions, PrintSpec } from "./types";

const options = {
  technologies: [
    { value: "fdm", label: "FDM", build_mm: [250, 250, 250], dispatch_days: 3, layer_heights: ["0.28", "0.2", "0.12"], infill_options: [15, 20, 40],
      materials: [{ value: "PLA", label: "PLA", colours: ["black", "white"] }, { value: "TPU", label: "TPU", colours: ["black"] }] },
    { value: "resin", label: "Resin", build_mm: [218, 123, 250], dispatch_days: 4, layer_heights: ["0.05", "0.025"], infill_options: [],
      materials: [{ value: "standard", label: "Standard", colours: ["grey", "clear"] }] },
  ],
} as unknown as PrintOptions;

const spec: PrintSpec = { technology: "fdm", material: "PLA", colour: "white", layer_height: "0.2", infill: 20, finish: "standard", quantity: 1, pincode: "" };

describe("3D print settings", () => {
  it("keeps valid choices", () => {
    expect(normaliseSpec(spec, options)).toEqual(spec);
  });
  it("switching technology picks valid material, colour and layer height", () => {
    const r = normaliseSpec({ ...spec, technology: "resin" }, options);
    expect([r.material, r.colour, r.layer_height]).toEqual(["standard", "grey", "0.05"]);
  });
  it("a material without the current colour falls back to its first colour", () => {
    expect(normaliseSpec({ ...spec, material: "TPU" }, options).colour).toBe("black");
  });
});
