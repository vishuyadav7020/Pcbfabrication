import { Crud, Stars } from "~/components/admin/Crud";

type Fab = { id: string; name: string; contact_name: string; email: string; phone: string; country: string; lanes: string[];
  capabilities: string; lead_time_days: number; notes: string; is_active: boolean; rating_avg: number | null; rating_count: number; orders: number };

export default function Fabs() {
  return (
    <Crud<Fab>
      endpoint="/api/admin/fabs/"
      title="Partner fabs"
      noun="partner fab"
      intro="Factories and print shops you place orders with. Rate each batch on the order page once it arrives for inspection; the average shows here."
      empty={{ name: "", contact_name: "", email: "", phone: "", country: "India", lanes: ["express"], capabilities: "", lead_time_days: 5, notes: "", is_active: true }}
      fields={[
        { name: "name", label: "Factory name", required: true },
        { name: "country", label: "Country" },
        { name: "contact_name", label: "Contact person" },
        { name: "email", label: "Email" },
        { name: "phone", label: "Phone / WeChat / WhatsApp" },
        { name: "lead_time_days", label: "Typical lead time (working days)", type: "number" },
        { name: "lanes", label: "Services", type: "multiselect", options: [
          { value: "express", label: "PCB Express (India)" }, { value: "economy", label: "PCB Economy (overseas)" },
          { value: "fdm", label: "3D printing: FDM" }, { value: "resin", label: "3D printing: resin" }] },
        { name: "is_active", label: "Active", type: "checkbox" },
        { name: "capabilities", label: "Capabilities", type: "textarea", placeholder: "Max 6 layers, 4/4 mil, 0.2 mm drill, ENIG, all mask colours" },
        { name: "notes", label: "Notes", type: "textarea", placeholder: "Payment terms, quality history, shipping method…" },
      ]}
      columns={[
        { label: "Factory", render: (f) => <><span className="font-medium">{f.name}</span><span className="block text-xs text-muted">{f.country}{f.contact_name ? ` · ${f.contact_name}` : ""}</span></> },
        { label: "Lanes", render: (f) => <span className="spec text-xs">{f.lanes.join(", ")}</span> },
        { label: "Lead time", render: (f) => <span className="spec">{f.lead_time_days} d</span> },
        { label: "Quality", render: (f) => <><Stars value={f.rating_avg} /><span className="block text-xs text-muted">{f.rating_count} rating(s)</span></> },
        { label: "Orders", render: (f) => <span className="spec">{f.orders}</span> },
        { label: "Status", render: (f) => f.is_active ? <span className="text-ok">Active</span> : <span className="text-muted">Inactive</span> },
      ]}
      confirmRemove={(f) => f.orders ? `${f.name} has ${f.orders} order(s), so it will be marked inactive instead of deleted. Continue?` : `Remove ${f.name}?`}
    />
  );
}
