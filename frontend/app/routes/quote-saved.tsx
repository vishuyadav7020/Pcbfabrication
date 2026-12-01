import { useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router";

import { PageHeader } from "~/components/PageHeader";
import { BoardPreview } from "~/components/quote/BoardPreview";
import { PriceSummary } from "~/components/quote/PriceSummary";
import { api, ApiError } from "~/lib/api";
import { longDate } from "~/lib/quote/format";
import type { BoardSvgs } from "~/lib/quote/preview";
import type { SavedQuote } from "~/lib/quote/types";

export const meta = () => [{ title: "Saved quote · Tamric PCBs" }, { name: "robots", content: "noindex" }];

const FINISH: Record<string, string> = { HASL_LF: "HASL lead-free", ENIG: "ENIG" };

export default function SavedQuotePage() {
  const { id } = useParams();
  const [params] = useSearchParams();
  const key = params.get("key") ?? "";
  const [quote, setQuote] = useState<SavedQuote | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [svgs, setSvgs] = useState<BoardSvgs | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewError, setPreviewError] = useState<string | null>(null);

  useEffect(() => {
    const q = encodeURIComponent(key);
    api<SavedQuote>(`/api/quotes/${id}/?key=${q}`)
      .then((data) => {
        setQuote(data);
        if (!data.upload) return;
        setPreviewLoading(true);
        return api<{ url: string }>(`/api/quotes/${id}/download/?key=${q}`)
          .then(async ({ url }) => {
            const res = await fetch(url);
            if (!res.ok) throw new Error("download failed");
            const { renderBoardFromZip } = await import("~/lib/quote/preview");
            setSvgs(await renderBoardFromZip(await res.arrayBuffer()));
          })
          .catch(() => setPreviewError("Preview unavailable."))
          .finally(() => setPreviewLoading(false));
      })
      .catch((e: ApiError) =>
        setError(e.status === 404 ? "We couldn't find that quote. Check the link, including the part after “key=”." : e.message),
      );
  }, [id, key]);

  if (error) {
    return (
      <div className="container-page py-20 text-center">
        <h1 className="text-3xl">Quote not found</h1>
        <p className="mt-2 text-muted">{error}</p>
        <Link to="/quote" className="btn btn-primary mt-6">Start a new quote</Link>
      </div>
    );
  }
  if (!quote) return <p role="status" className="container-page py-20 text-center text-muted">Loading quote…</p>;

  const s = quote.spec;
  const rows: [string, string][] = [
    ["Layers", String(s.layers)],
    ["Size", `${s.width_mm} × ${s.height_mm} mm`],
    ["Quantity", String(s.quantity)],
    ["Thickness", `${s.thickness_mm} mm`],
    ["Copper", `${s.copper_oz} oz`],
    ["Finish", FINISH[s.finish] ?? s.finish],
    ["Mask / silkscreen", `${s.mask_colour} / ${s.silk_colour}`],
    ["Electrical test", s.electrical_test ? "Yes" : "No"],
    ["Lane", s.lane === "express" ? "Express (India)" : "Economy (overseas)"],
    ["Delivery pincode", s.pincode || "—"],
  ];

  return (
    <>
      <PageHeader eyebrow={`Quote ${quote.reference}`} title="Your saved quote">
        {quote.expired ? (
          <span className="text-danger">This quote expired on {new Date(quote.expires_at).toLocaleDateString("en-IN")}. Prices may have changed.</span>
        ) : (
          <>Valid until {new Date(quote.expires_at).toLocaleDateString("en-IN", { day: "numeric", month: "long", year: "numeric" })}.</>
        )}
      </PageHeader>
      <div className="container-page grid gap-8 py-10 lg:grid-cols-[1.3fr_1fr]">
        <div className="space-y-6">
          {quote.upload && (
            <BoardPreview svgs={svgs} loading={previewLoading} error={previewError} mask={s.mask_colour} silk={s.silk_colour} finish={s.finish} />
          )}
          <div className="card overflow-hidden">
            <table className="w-full text-sm">
              <caption className="border-b border-line px-4 py-3 text-left font-semibold">Specifications</caption>
              <tbody>
                {rows.map(([k, v]) => (
                  <tr key={k} className="border-b border-line/60 last:border-0">
                    <th scope="row" className="w-1/2 px-4 py-2 text-left font-normal text-muted">{k}</th>
                    <td className="spec px-4 py-2 capitalize">{v}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {quote.upload && <p className="text-sm text-muted">Files: <span className="spec">{quote.upload.filename}</span></p>}
        </div>
        <aside className="card space-y-4 p-5 sm:p-6 lg:self-start">
          <h2 className="text-xl">Price</h2>
          {quote.result.dispatch[s.lane] && (
            <p className="spec text-sm">dispatch by {longDate(quote.result.dispatch[s.lane]!)}</p>
          )}
          <PriceSummary result={quote.result} pending={false} error={null} />
          <p className="text-xs text-muted">Priced with rate card v{quote.rate_card_version}. Prices are locked for the validity period.</p>
          {quote.status === "PRICED" || quote.status === "MANUAL_PRICED" ? (
            <Link to={`/checkout/${id}?key=${encodeURIComponent(key)}`} className="btn btn-primary w-full">
              {quote.expired ? "Re-price & checkout" : "Proceed to checkout"}
            </Link>
          ) : quote.status === "ORDERED" ? (
            <Link to="/account" className="btn btn-outline w-full">Ordered: view in dashboard</Link>
          ) : (
            <p className="text-sm text-muted">We'll email you a manual price within one working day.</p>
          )}
          <Link to="/quote" className="block text-center text-sm text-accent-text underline">Start a new quote</Link>
        </aside>
      </div>
    </>
  );
}
