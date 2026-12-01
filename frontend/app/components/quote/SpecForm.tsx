import { useId, type ReactNode } from "react";

import { COLOUR_SWATCH } from "~/lib/quote/format";
import type { Analysis, QuoteOptions, Spec } from "~/lib/quote/types";

type Props = {
  spec: Spec;
  options: QuoteOptions;
  analysis: Analysis | null;
  errors: Record<string, string>;
  onChange: (patch: Partial<Spec>) => void;
};

function Group({ label, children, hint }: { label: string; children: ReactNode; hint?: string }) {
  const id = useId();
  return (
    <fieldset aria-describedby={hint ? id : undefined}>
      <legend className="field-label">{label}</legend>
      {children}
      {hint && <p id={id} className="mt-1 text-xs text-muted">{hint}</p>}
    </fieldset>
  );
}

function Chips<T extends string | number>({
  name, value, options, onPick, render,
}: { name: string; value: T; options: T[]; onPick: (v: T) => void; render?: (v: T) => ReactNode }) {
  return (
    <div className="flex flex-wrap gap-2">
      {options.map((o) => (
        <label
          key={String(o)}
          className={`spec cursor-pointer rounded-lg border-[1.5px] px-3 py-2 text-sm has-[:focus-visible]:outline has-[:focus-visible]:outline-3 has-[:focus-visible]:outline-[var(--focus)] ${
            value === o ? "border-brand bg-brand text-brand-fg" : "border-line bg-surface hover:border-accent"
          }`}
        >
          <input type="radio" name={name} className="sr-only" checked={value === o} onChange={() => onPick(o)} />
          {render ? render(o) : String(o)}
        </label>
      ))}
    </div>
  );
}

export function SpecForm({ spec, options, analysis, errors, onChange }: Props) {
  const uid = useId();
  const presetQty = options.quantities.includes(spec.quantity);
  const detectedNote = (field: "layers" | "size") => {
    if (!analysis) return undefined;
    if (field === "layers") return `Detected ${analysis.copper_layers} copper layer${analysis.copper_layers === 1 ? "" : "s"} in your files.`;
    return analysis.size_from_outline
      ? `Measured from your outline: ${analysis.width_mm} × ${analysis.height_mm} mm.`
      : "No outline found: size estimated from copper. Please check.";
  };

  return (
    <div className="space-y-6">
      <Group label="Layers" hint={detectedNote("layers")}>
        <Chips name="layers" value={spec.layers} options={options.layers} onPick={(layers) => onChange({ layers })} />
      </Group>

      <Group label="Board size (mm)" hint={detectedNote("size")}>
        <div className="grid grid-cols-2 gap-3">
          {(["width_mm", "height_mm"] as const).map((k) => (
            <div key={k}>
              <label htmlFor={`${uid}-${k}`} className="text-sm text-muted">{k === "width_mm" ? "Width" : "Height"}</label>
              <input
                id={`${uid}-${k}`}
                className="field spec"
                type="number"
                inputMode="decimal"
                min={1}
                step="0.1"
                value={Number.isFinite(spec[k]) ? spec[k] : ""}
                aria-invalid={errors[k] ? true : undefined}
                onChange={(e) => onChange({ [k]: e.target.valueAsNumber } as Partial<Spec>)}
              />
              {errors[k] && <p className="mt-1 text-sm text-danger">{errors[k]}</p>}
            </div>
          ))}
        </div>
      </Group>

      <Group label="Quantity">
        <div className="flex flex-wrap items-center gap-2">
          <Chips name="qty" value={presetQty ? spec.quantity : -1} options={options.quantities} onPick={(quantity) => onChange({ quantity })} />
          <label className="flex items-center gap-2 text-sm">
            <span className="text-muted">Custom</span>
            <input
              className="field spec !min-h-10 w-24"
              type="number"
              min={1}
              inputMode="numeric"
              aria-label="Custom quantity"
              value={presetQty ? "" : spec.quantity || ""}
              placeholder="e.g. 75"
              aria-invalid={errors.quantity ? true : undefined}
              onChange={(e) => onChange({ quantity: Math.floor(e.target.valueAsNumber) })}
            />
          </label>
        </div>
        {errors.quantity && <p className="mt-1 text-sm text-danger">{errors.quantity}</p>}
      </Group>

      <div className="grid gap-6 sm:grid-cols-2">
        <Group label="Thickness (mm)">
          <Chips name="thickness" value={spec.thickness_mm} options={options.thicknesses} onPick={(thickness_mm) => onChange({ thickness_mm })} />
        </Group>
        <Group label="Copper weight">
          <Chips name="copper" value={spec.copper_oz} options={options.copper_oz} onPick={(copper_oz) => onChange({ copper_oz })} render={(v) => `${v} oz`} />
        </Group>
      </div>

      <Group label="Surface finish">
        <Chips
          name="finish"
          value={spec.finish}
          options={options.finishes.map((f) => f.value)}
          onPick={(finish) => onChange({ finish })}
          render={(v) => options.finishes.find((f) => f.value === v)?.label}
        />
      </Group>

      <div className="grid gap-6 sm:grid-cols-2">
        <Group label="Solder mask colour">
          <Chips
            name="mask"
            value={spec.mask_colour}
            options={options.mask_colours}
            onPick={(mask_colour) => onChange({ mask_colour, silk_colour: mask_colour === "white" ? "black" : spec.silk_colour })}
            render={(c) => (
              <span className="flex items-center gap-1.5 font-sans capitalize">
                <span aria-hidden="true" className="h-3.5 w-3.5 rounded-full border border-black/20" style={{ background: COLOUR_SWATCH[c] }} />
                {c}
              </span>
            )}
          />
        </Group>
        <Group label="Silkscreen colour">
          <Chips name="silk" value={spec.silk_colour} options={options.silk_colours} onPick={(silk_colour) => onChange({ silk_colour })} render={(c) => <span className="font-sans capitalize">{c}</span>} />
        </Group>
      </div>

      <label className="flex items-start gap-3">
        <input type="checkbox" className="mt-1 h-4 w-4 accent-[var(--brand)]" checked={spec.electrical_test} onChange={(e) => onChange({ electrical_test: e.target.checked })} />
        <span>
          <span className="font-semibold">Electrical test (100% flying probe)</span>
          <span className="block text-sm text-muted">Recommended. Catches opens and shorts before boards ship.</span>
        </span>
      </label>

      <div>
        <label htmlFor={`${uid}-pin`} className="field-label">Delivery pincode</label>
        <input
          id={`${uid}-pin`}
          className="field spec max-w-40"
          inputMode="numeric"
          autoComplete="postal-code"
          maxLength={6}
          placeholder="122001"
          value={spec.pincode}
          aria-invalid={errors.pincode ? true : undefined}
          onChange={(e) => onChange({ pincode: e.target.value.replace(/\D/g, "").slice(0, 6) })}
        />
        {errors.pincode && <p className="mt-1 text-sm text-danger">{errors.pincode}</p>}
      </div>
    </div>
  );
}
