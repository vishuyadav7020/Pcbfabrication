import { Link } from "react-router";

import { PageHeader } from "~/components/PageHeader";
import { pageMeta } from "~/lib/meta";
import { SEED_CAPABILITIES, type Capability } from "~/lib/seed";
import { useLive } from "~/lib/useLive";

export const meta = () =>
  pageMeta("Capabilities", "Supported PCB specifications: layers, board size, trace/space, drill sizes, finishes and colours.", "/capabilities");

export default function Capabilities() {
  const { data } = useLive<Capability[]>("/api/capabilities/", SEED_CAPABILITIES);
  const groups = data.reduce<Record<string, Capability[]>>((acc, c) => {
    (acc[c.category] ??= []).push(c);
    return acc;
  }, {});

  return (
    <>
      <PageHeader eyebrow="Capabilities" title="What we can build">
        Specs outside these limits aren't a dead end: upload your design and we'll send a manual quote within one working day.
      </PageHeader>
      <div className="container-page space-y-10 py-12">
        {Object.entries(groups).map(([category, rows]) => (
          <section key={category} aria-labelledby={`cap-${category}`}>
            <h2 id={`cap-${category}`} className="text-2xl">{category}</h2>
            <div className="mt-4 overflow-x-auto rounded-xl border border-line">
              <table className="w-full min-w-[34rem] border-collapse bg-surface text-left text-sm">
                <thead className="bg-surface-2">
                  <tr>
                    <th scope="col" className="w-1/3 px-4 py-3 font-semibold">Parameter</th>
                    <th scope="col" className="px-4 py-3 font-semibold">Supported</th>
                    <th scope="col" className="px-4 py-3 font-semibold">Notes</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r) => (
                    <tr key={r.parameter} className="border-t border-line">
                      <th scope="row" className="px-4 py-3 font-medium">{r.parameter}</th>
                      <td className="spec px-4 py-3">{r.value}</td>
                      <td className="px-4 py-3 text-muted">{r.notes || "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        ))}
        <Link to="/quote" className="btn btn-primary">Check my design</Link>
      </div>
    </>
  );
}
