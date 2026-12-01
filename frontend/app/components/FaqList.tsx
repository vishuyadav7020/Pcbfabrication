import type { Faq } from "~/lib/seed";

/** Accessible accordion built on <details>/<summary> (keyboard support for free). */
export function FaqList({ faqs }: { faqs: Faq[] }) {
  return (
    <div className="divide-y divide-line rounded-xl border border-line bg-surface">
      {faqs.map((f) => (
        <details key={f.question} className="group p-4 sm:p-5">
          <summary className="flex cursor-pointer list-none items-start justify-between gap-4 font-semibold [&::-webkit-details-marker]:hidden">
            <span>{f.question}</span>
            <span aria-hidden="true" className="spec mt-0.5 text-accent-text transition group-open:rotate-45">+</span>
          </summary>
          <p className="mt-3 text-muted">{f.answer}</p>
        </details>
      ))}
    </div>
  );
}
