import { Crud } from "~/components/admin/Crud";

type Cap = { id: string; category: string; parameter: string; value: string; notes: string; sort_order: number; is_active: boolean };

export default function Capabilities() {
  return (
    <Crud<Cap>
      endpoint="/api/admin/capabilities/"
      title="Capabilities"
      noun="capability"
      intro="Rows on the public Capabilities page. Changes appear on the site immediately. Instant-quote limits are set in the rate card."
      empty={{ category: "Board", parameter: "", value: "", notes: "", sort_order: 500, is_active: true }}
      fields={[
        { name: "category", label: "Category", required: true, placeholder: "Board, Copper, Drilling, Finish…" },
        { name: "parameter", label: "Parameter", required: true },
        { name: "value", label: "Supported", required: true },
        { name: "notes", label: "Notes" },
        { name: "sort_order", label: "Sort order (lower first)", type: "number" },
        { name: "is_active", label: "Shown on the site", type: "checkbox" },
      ]}
      columns={[
        { label: "Category", render: (c) => c.category },
        { label: "Parameter", render: (c) => <span className="font-medium">{c.parameter}</span> },
        { label: "Supported", render: (c) => <span className="spec">{c.value}</span> },
        { label: "Order", render: (c) => <span className="spec">{c.sort_order}</span> },
        { label: "Shown", render: (c) => (c.is_active ? "Yes" : <span className="text-muted">No</span>) },
      ]}
    />
  );
}
