import { longDate, rupees } from "~/lib/quote/format";
import type { Lane, PriceResult, QuoteOptions } from "~/lib/quote/types";

type Props = {
  result: PriceResult | null;
  pending: boolean;
  error: string | null;
  lane: Lane;
  options: QuoteOptions;
  onLane: (lane: Lane) => void;
};

export function LanePicker({ result, lane, options, onLane }: Pick<Props, "result" | "lane" | "options" | "onLane">) {
  return (
    <fieldset>
      <legend className="field-label">Lane</legend>
      <div className="grid gap-2 sm:grid-cols-2">
        {options.lanes.map((l) => {
          const date = result?.dispatch[l.value];
          const active = lane === l.value;
          return (
            <label
              key={l.value}
              className={`cursor-pointer rounded-xl border-[1.5px] p-3 has-[:focus-visible]:outline has-[:focus-visible]:outline-3 has-[:focus-visible]:outline-[var(--focus)] ${
                active ? "border-brand bg-brand/5" : "border-line bg-surface hover:border-accent"
              }`}
            >
              <input type="radio" name="lane" className="sr-only" checked={active} onChange={() => onLane(l.value)} />
              <span className="flex items-center justify-between gap-2">
                <span className="font-semibold">{l.label}</span>
                <span aria-hidden="true" className={`h-4 w-4 rounded-full border-2 ${active ? "border-brand bg-brand" : "border-line"}`} />
              </span>
              <span className="spec mt-1 block text-sm text-muted">{date ? `dispatch by ${longDate(date)}` : "—"}</span>
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}

export function PriceSummary({ result, pending, error, unit = "board" }: Pick<Props, "result" | "pending" | "error"> & { unit?: "board" | "part" }) {
  if (error) {
    return <p role="alert" className="rounded-lg border border-danger/40 bg-danger/10 p-3 text-sm text-danger">{error}</p>;
  }
  if (!result) {
    return <p className="text-sm text-muted">{pending ? "Calculating…" : "Fill in your specs to see a price."}</p>;
  }
  if (result.status === "manual") {
    return (
      <div className="rounded-xl border border-copper/50 bg-copper/10 p-4" role="status">
        <p className="font-semibold">Manual quote needed: we'll email you within one working day.</p>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-sm">
          {result.manual_reasons.map((r) => <li key={r}>{r}</li>)}
        </ul>
        <p className="mt-2 text-sm text-muted">Save the quote with your email and an engineer will price it for you.</p>
      </div>
    );
  }
  return (
    <div aria-live="polite" aria-busy={pending} className={pending ? "opacity-60 transition-opacity" : ""}>
      <table className="w-full text-sm">
        <caption className="sr-only">Price breakdown</caption>
        <tbody>
          {result.lines.map((l) => (
            <tr key={l.code} className="border-b border-line/60">
              <th scope="row" className="py-1.5 pr-3 text-left font-normal">{l.label}</th>
              <td className="spec py-1.5 text-right">{rupees(l.amount)}</td>
            </tr>
          ))}
          <tr className="border-b border-line/60">
            <th scope="row" className="py-1.5 pr-3 text-left font-normal">
              Shipping{result.shipping_zone ? ` (${result.shipping_zone}, ~${(result.weight_g / 1000).toFixed(2)} kg)` : ""}
            </th>
            <td className="spec py-1.5 text-right">{result.shipping == null ? "add pincode" : rupees(result.shipping)}</td>
          </tr>
          <tr>
            <th scope="row" className="pt-2 pr-3 text-left font-normal text-muted">Taxable value</th>
            <td className="spec pt-2 text-right text-muted">{rupees(result.taxable_value)}</td>
          </tr>
          <tr>
            <th scope="row" className="py-1 pr-3 text-left font-normal text-muted">GST ({result.gst_pct}%)</th>
            <td className="spec py-1 text-right text-muted">{rupees(result.gst)}</td>
          </tr>
        </tbody>
      </table>
      <div className="mt-3 flex items-end justify-between border-t-2 border-fg pt-3">
        <div>
          <p className="text-sm text-muted">Total incl. GST</p>
          <p className="spec text-3xl font-medium">{rupees(result.total)}</p>
        </div>
        <p className="spec text-right text-sm text-muted">
          {rupees(result.per_board)}
          <br />
          per {unit}
        </p>
      </div>
      {result.warnings.length > 0 && (
        <ul className="mt-3 space-y-1 text-sm text-muted">
          {result.warnings.map((w) => <li key={w}>• {w}</li>)}
        </ul>
      )}
    </div>
  );
}
