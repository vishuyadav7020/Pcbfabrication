import { Crud } from "~/components/admin/Crud";

type Courier = { id: string; name: string; tracking_url_template: string; phone: string; notes: string; is_active: boolean; orders: number; example_url: string };

export default function Couriers() {
  return (
    <Crud<Courier>
      endpoint="/api/admin/couriers/"
      title="Couriers"
      noun="courier"
      intro={<>
        Couriers you can choose when shipping an order. Put <code className="spec">{"{tracking}"}</code> in the tracking link where the
        tracking number goes, and customers get a working “Track parcel” button. Removing a courier that past orders used hides it
        instead, so those orders keep their tracking details.
      </>}
      empty={{ name: "", tracking_url_template: "", phone: "", notes: "", is_active: true }}
      fields={[
        { name: "name", label: "Courier name", required: true, placeholder: "e.g. Delhivery" },
        { name: "phone", label: "Phone / account manager (optional)" },
        { name: "tracking_url_template", label: "Tracking link template", wide: true, placeholder: "https://courier.example/track/{tracking}",
          hint: "Copy a tracking link from the courier's website and replace the number with {tracking}. Leave empty if they have no link." },
        { name: "notes", label: "Notes (optional)", wide: true, placeholder: "Pickup days, account number, rates…" },
        { name: "is_active", label: "Available when shipping", type: "checkbox" },
      ]}
      columns={[
        { label: "Courier", render: (c) => <span className="font-medium">{c.name}</span> },
        { label: "Tracking link", render: (c) => c.tracking_url_template
            ? <span className="spec break-all text-xs">{c.tracking_url_template}</span>
            : <span className="text-xs text-accent-text">Not set: customers see the number only</span> },
        { label: "Orders", render: (c) => <span className="spec">{c.orders}</span> },
        { label: "Status", render: (c) => c.is_active ? <span className="text-ok">Active</span> : <span className="text-muted">Hidden</span> },
      ]}
      confirmRemove={(c) => c.orders
        ? `${c.name} is used by ${c.orders} order(s). It will be hidden from the list (not deleted) so those orders keep their tracking. Continue?`
        : `Remove ${c.name}?`}
    />
  );
}
