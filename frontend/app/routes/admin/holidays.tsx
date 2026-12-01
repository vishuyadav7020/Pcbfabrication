import { Crud } from "~/components/admin/Crud";
import { longDate } from "~/lib/quote/format";

type Holiday = { id: string; date: string; name: string };

export default function Holidays() {
  return (
    <Crud<Holiday>
      endpoint="/api/admin/holidays/"
      title="Holiday calendar"
      noun="holiday"
      intro="Non-working days skipped in dispatch-date estimates. Sundays are always skipped. Add festival dates (Holi, Diwali…) each year."
      empty={{ date: "", name: "" }}
      fields={[
        { name: "date", label: "Date", type: "date", required: true },
        { name: "name", label: "Name", required: true, placeholder: "Diwali" },
      ]}
      columns={[
        { label: "Date", render: (h) => <span className="spec">{longDate(h.date)}</span> },
        { label: "Holiday", render: (h) => h.name },
      ]}
    />
  );
}
