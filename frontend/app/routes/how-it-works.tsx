import { Link } from "react-router";

import { PageHeader } from "~/components/PageHeader";
import { LANES, STEPS } from "~/lib/content";
import { pageMeta } from "~/lib/meta";

export const meta = () =>
  pageMeta("How it works", "From Gerber upload to delivered boards: instant quote, engineer DFM review, partner fabrication, inspection and dispatch.", "/how-it-works");

const STATUSES = [
  ["PENDING_DFM", "Order placed; an engineer is reviewing your files."],
  ["DFM_ISSUES", "We found something to fix. You upload corrected files or approve as-is."],
  ["APPROVED", "Design approved for fabrication."],
  ["IN_FABRICATION", "Being made by a partner fab."],
  ["QC_INSPECTION", "Arrived in Gurugram for incoming inspection."],
  ["SHIPPED", "On its way, with a tracking number."],
  ["DELIVERED", "Delivered. Your GST invoice is in your dashboard."],
];

export default function HowItWorks() {
  return (
    <>
      <PageHeader eyebrow="How it works" title="From Gerber to delivered board">
        We're not a factory: we're the engineering and quality layer between you and the factory, so you get the right boards the first time.
      </PageHeader>
      <div className="container-page py-12">
        <ol className="relative space-y-6 border-l-2 border-line pl-6 sm:pl-8">
          {STEPS.map((s) => (
            <li key={s.n} className="relative">
              <span aria-hidden="true" className="absolute -left-[2.15rem] top-1 grid h-6 w-6 place-items-center rounded-full border-2 border-copper bg-bg sm:-left-[2.65rem]">
                <span className="h-2 w-2 rounded-full bg-copper" />
              </span>
              <p className="spec text-sm text-accent-text">STEP {s.n}</p>
              <h2 className="text-xl">{s.title}</h2>
              <p className="mt-1 max-w-2xl text-muted">{s.body}</p>
            </li>
          ))}
        </ol>

        <section className="mt-16" aria-labelledby="statuses">
          <h2 id="statuses" className="text-2xl">Order statuses you'll see</h2>
          <dl className="mt-4 divide-y divide-line rounded-xl border border-line bg-surface">
            {STATUSES.map(([code, text]) => (
              <div key={code} className="grid gap-1 p-4 sm:grid-cols-[14rem_1fr]">
                <dt className="spec text-sm font-medium text-accent-text">{code}</dt>
                <dd className="text-sm">{text}</dd>
              </div>
            ))}
          </dl>
        </section>

        <section className="mt-16 grid gap-5 md:grid-cols-2" aria-label="Lanes">
          {LANES.map((l) => (
            <div key={l.key} className="card p-6">
              <h2 className="text-xl">{l.name} <span className="spec text-sm font-normal text-muted">· {l.where}</span></h2>
              <p className="spec mt-2 text-sm">dispatch: {l.dispatch}</p>
              <p className="mt-2 text-sm text-muted">Best for {l.best.toLowerCase()}.</p>
            </div>
          ))}
        </section>

        <div className="mt-12 flex flex-wrap gap-3">
          <Link to="/quote" className="btn btn-primary">Get a quote</Link>
          <Link to="/faq" className="btn btn-outline">Read the FAQ</Link>
        </div>
      </div>
    </>
  );
}
