import { Link } from "react-router";

import { FaqList } from "~/components/FaqList";
import { HeroBoard, ServiceIcon, TraceDivider } from "~/components/PcbArt";
import { AUDIENCE, LANES, SERVICES, STEPS } from "~/lib/content";
import { useSite } from "~/lib/context";
import { pageMeta } from "~/lib/meta";
import { SEED_FAQS, type Faq } from "~/lib/seed";
import { useLive } from "~/lib/useLive";

export const meta = () =>
  pageMeta(
    "LaminixPCB",
    "PCB fabrication and FDM/resin 3D printing from Gurugram: upload Gerbers or STL files, get an instant quote, and receive parts checked by an engineer, inspected and shipped with a GST invoice.",
  );

function SectionHead({ eyebrow, title, intro }: { eyebrow: string; title: string; intro?: string }) {
  return (
    <div className="max-w-2xl">
      <p className="eyebrow">{eyebrow}</p>
      <h2 className="mt-2 text-3xl sm:text-4xl">{title}</h2>
      {intro && <p className="mt-3 text-lg text-muted">{intro}</p>}
    </div>
  );
}

export default function Home() {
  const site = useSite();
  const { data: faqs } = useLive<Faq[]>("/api/faqs/?home=1", SEED_FAQS.filter((f) => f.show_on_home));

  return (
    <>
      {/* Hero */}
      <section className="bg-hero text-hero-fg">
        <div className="container-page grid items-center gap-10 py-14 sm:py-20 lg:grid-cols-[1.1fr_1fr]">
          <div>
            <p className="eyebrow !text-[#e2a676]">PCB fabrication &amp; 3D printing · Gurugram, India</p>
            <h1 className="mt-3 text-4xl sm:text-5xl lg:text-6xl">
              Your Gerbers, checked by an engineer and built right the first time
            </h1>
            <p className="mt-5 max-w-xl text-lg text-hero-fg/80">
              Upload your design, get an instant price, and we handle the rest: DFM review, fabrication with vetted partner
              factories, incoming inspection, and delivery with a GST invoice.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link to="/quote" className="btn bg-[#9a5222] text-white hover:bg-[#7f431b]">
                Get an instant PCB quote
              </Link>
              <Link to="/3d-printing" className="btn border-[1.5px] border-white/30 text-hero-fg hover:border-white">
                3D printing
              </Link>
              <Link to="/how-it-works" className="btn border-[1.5px] border-white/30 text-hero-fg hover:border-white">
                How it works
              </Link>
            </div>
            <dl className="spec mt-10 grid max-w-lg grid-cols-3 gap-4 text-sm">
              {[
                ["1–6", "layers"],
                ["5/5", "mil trace/space"],
                ["100%", "DFM checked"],
              ].map(([v, l]) => (
                <div key={l} className="border-l-2 border-copper pl-3">
                  <dt className="sr-only">{l}</dt>
                  <dd className="text-2xl font-medium text-white">{v}</dd>
                  <dd className="text-hero-fg/70">{l}</dd>
                </div>
              ))}
            </dl>
          </div>
          <HeroBoard className="mx-auto w-full max-w-lg drop-shadow-2xl" />
        </div>
      </section>

      {/* Services */}
      <section className="container-page py-16 sm:py-20" aria-labelledby="services">
        <SectionHead eyebrow="Services" title="One partner from design file to delivered part" />
        <ul className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-5" id="services">
          {SERVICES.map((s) => (
            <li key={s.title} className="card relative p-5">
              <ServiceIcon kind={s.icon} className="h-10 w-10 text-accent-text" />
              <h3 className="mt-4 text-lg">{s.title}</h3>
              <p className="mt-1.5 text-sm text-muted">{s.body}</p>
              {"to" in s && s.to && (
                <Link to={s.to} className="mt-3 inline-block text-sm font-semibold text-accent-text underline">Get a 3D print quote</Link>
              )}
              {s.soon && (
                <span className="spec absolute right-4 top-4 rounded-full border border-line px-2 py-0.5 text-xs text-muted">
                  coming soon
                </span>
              )}
            </li>
          ))}
        </ul>
      </section>

      <TraceDivider className="container-page h-6 text-line" />

      {/* Process */}
      <section className="container-page py-16 sm:py-20" aria-labelledby="process">
        <SectionHead eyebrow="Process" title="Five steps, fully tracked" intro="You see every status change in your dashboard and by email." />
        <ol className="mt-10 grid gap-4 md:grid-cols-5" id="process">
          {STEPS.map((s) => (
            <li key={s.n} className="card p-5">
              <span className="spec text-2xl text-accent-text">{s.n}</span>
              <h3 className="mt-2 text-lg">{s.title}</h3>
              <p className="mt-1.5 text-sm text-muted">{s.body}</p>
            </li>
          ))}
        </ol>
      </section>

      {/* Lanes */}
      <section className="bg-surface py-16 sm:py-20" aria-labelledby="lanes">
        <div className="container-page">
          <SectionHead
            eyebrow="Lanes"
            title="Express or Economy: you choose speed or price"
            intro="Both lanes get the same engineer review and incoming inspection."
          />
          <div className="mt-10 grid gap-5 md:grid-cols-2" id="lanes">
            {LANES.map((l) => (
              <article key={l.key} className="card overflow-hidden !bg-bg">
                <div className={`h-1.5 ${l.key === "express" ? "bg-copper" : "bg-mask"}`} />
                <div className="p-6">
                  <div className="flex items-baseline justify-between gap-3">
                    <h3 className="text-2xl">{l.name}</h3>
                    <span className="spec text-sm text-muted">{l.where}</span>
                  </div>
                  <dl className="spec mt-4 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
                    <dt className="text-muted">dispatch</dt>
                    <dd>{l.dispatch}</dd>
                    <dt className="text-muted">best for</dt>
                    <dd className="font-sans">{l.best}</dd>
                  </dl>
                  <ul className="mt-4 space-y-1.5 text-sm">
                    {l.points.map((p) => (
                      <li key={p} className="flex gap-2">
                        <span aria-hidden="true" className="text-accent-text">▸</span>
                        {p}
                      </li>
                    ))}
                  </ul>
                </div>
              </article>
            ))}
          </div>
          <p className="mt-4 text-sm text-muted">Dispatch times are estimates in working days (Monday–Saturday, excluding holidays).</p>
        </div>
      </section>

      {/* Audience */}
      <section className="container-page py-16 sm:py-20" aria-labelledby="audience">
        <SectionHead eyebrow="Who it's for" title="Built for people who design boards" />
        <ul className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-4" id="audience">
          {AUDIENCE.map((a) => (
            <li key={a.title} className="border-l-2 border-copper pl-4">
              <h3 className="text-lg">{a.title}</h3>
              <p className="mt-1 text-sm text-muted">{a.body}</p>
            </li>
          ))}
        </ul>
      </section>

      {/* FAQ */}
      <section className="container-page pb-16 sm:pb-20" aria-labelledby="faq">
        <div className="grid gap-8 lg:grid-cols-[1fr_1.6fr]">
          <div>
            <SectionHead eyebrow="FAQ" title="Common questions" />
            <Link to="/faq" className="mt-4 inline-block font-semibold text-accent-text underline">
              See all questions
            </Link>
          </div>
          <FaqList faqs={faqs} />
        </div>
      </section>

      {/* CTA */}
      <section className="container-page">
        <div className="flex flex-col items-start gap-5 rounded-2xl bg-mask p-8 text-white sm:flex-row sm:items-center sm:justify-between sm:p-10">
          <div>
            <h2 className="text-2xl sm:text-3xl">Ready when your Gerbers are</h2>
            <p className="mt-1 text-white/80">Upload a ZIP and see your price in under a minute.</p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Link to="/quote" className="btn bg-white text-mask hover:bg-[#eef3ee]">
              Get a quote
            </Link>
            <a href={site.whatsapp_url} className="btn border-[1.5px] border-white/40 text-white hover:border-white" rel="noopener">
              WhatsApp us
            </a>
          </div>
        </div>
      </section>
    </>
  );
}
