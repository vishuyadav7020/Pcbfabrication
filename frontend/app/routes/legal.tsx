import { data, Link } from "react-router";

import { PageHeader } from "~/components/PageHeader";
import { useSite } from "~/lib/context";
import { LEGAL_DOCS, type LegalKey } from "~/lib/legal";
import { pageMeta } from "~/lib/meta";

import type { Route } from "./+types/legal";

function getDoc(key: string | undefined) {
  if (!key || !(key in LEGAL_DOCS)) throw data(null, { status: 404 });
  return LEGAL_DOCS[key as LegalKey];
}

export function loader({ params }: Route.LoaderArgs) {
  getDoc(params.doc);
  return null;
}

export function clientLoader({ params }: Route.ClientLoaderArgs) {
  getDoc(params.doc);
  return null;
}

export const meta = ({ params }: Route.MetaArgs) => {
  const doc = LEGAL_DOCS[params.doc as LegalKey];
  return doc ? pageMeta(doc.title, doc.summary, `/legal/${params.doc}`) : [{ title: "Not found · Tamric PCBs" }];
};

export default function Legal({ params }: Route.ComponentProps) {
  const site = useSite();
  const doc = getDoc(params.doc);
  return (
    <>
      <PageHeader eyebrow="Policy" title={doc.title}>
        <span className="spec text-sm">Last updated {doc.updated}</span>
      </PageHeader>
      <div className="container-page grid gap-10 py-10 lg:grid-cols-[14rem_1fr]">
        <nav aria-label="Policies" className="text-sm lg:sticky lg:top-24 lg:self-start">
          <ul className="flex flex-wrap gap-2 lg:flex-col">
            {(Object.keys(LEGAL_DOCS) as LegalKey[]).map((k) => (
              <li key={k}>
                <Link
                  to={`/legal/${k}`}
                  aria-current={k === params.doc ? "page" : undefined}
                  className={`block rounded-md px-3 py-2 ${k === params.doc ? "bg-surface-2 font-semibold" : "hover:text-accent-text"}`}
                >
                  {LEGAL_DOCS[k].title}
                </Link>
              </li>
            ))}
          </ul>
        </nav>
        <article className="prose-legal max-w-3xl">
          <p role="note" className="!mb-6 rounded-lg border border-copper/50 bg-copper/10 p-4 text-sm">
            <strong>Draft: to be reviewed by a lawyer.</strong> This policy is a working draft and is not yet legal advice.
            Business details shown are placeholders.
          </p>
          {doc.body(site)}
        </article>
      </div>
    </>
  );
}
