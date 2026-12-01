import { Link } from "react-router";

import { FaqList } from "~/components/FaqList";
import { PageHeader } from "~/components/PageHeader";
import { pageMeta } from "~/lib/meta";
import { SEED_FAQS, type Faq } from "~/lib/seed";
import { useLive } from "~/lib/useLive";

export const meta = () =>
  pageMeta("FAQ", "Answers about Gerber files, DFM review, Express and Economy lanes, payments, GST invoices and refunds.", "/faq");

export default function FaqPage() {
  const { data } = useLive<Faq[]>("/api/faqs/", SEED_FAQS);
  const groups = data.reduce<Record<string, Faq[]>>((acc, f) => {
    (acc[f.category] ??= []).push(f);
    return acc;
  }, {});
  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "FAQPage",
    mainEntity: data.map((f) => ({ "@type": "Question", name: f.question, acceptedAnswer: { "@type": "Answer", text: f.answer } })),
  };

  return (
    <>
      <PageHeader eyebrow="FAQ" title="Frequently asked questions" />
      <div className="container-page space-y-10 py-12">
        {Object.entries(groups).map(([cat, faqs]) => (
          <section key={cat} aria-labelledby={`faq-${cat}`}>
            <h2 id={`faq-${cat}`} className="mb-4 text-2xl">{cat}</h2>
            <FaqList faqs={faqs} />
          </section>
        ))}
        <p className="text-muted">
          Didn't find your answer? <Link to="/contact" className="font-semibold text-accent-text underline">Contact us</Link>.
        </p>
      </div>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }} />
    </>
  );
}
