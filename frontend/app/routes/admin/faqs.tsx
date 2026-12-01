import { Crud } from "~/components/admin/Crud";

type Faq = { id: string; question: string; answer: string; category: string; sort_order: number; is_published: boolean; show_on_home: boolean };

export default function Faqs() {
  return (
    <Crud<Faq>
      endpoint="/api/admin/faqs/"
      title="FAQ"
      noun="question"
      intro="Questions on the FAQ page. Tick “Show on home page” for the short list on the home page."
      empty={{ question: "", answer: "", category: "General", sort_order: 500, is_published: true, show_on_home: false }}
      fields={[
        { name: "question", label: "Question", required: true, wide: true },
        { name: "answer", label: "Answer", type: "textarea" },
        { name: "category", label: "Category" },
        { name: "sort_order", label: "Sort order (lower first)", type: "number" },
        { name: "is_published", label: "Published", type: "checkbox" },
        { name: "show_on_home", label: "Show on home page", type: "checkbox" },
      ]}
      columns={[
        { label: "Question", render: (f) => <span className="font-medium">{f.question}</span> },
        { label: "Category", render: (f) => f.category },
        { label: "Published", render: (f) => (f.is_published ? "Yes" : <span className="text-muted">No</span>) },
        { label: "Home", render: (f) => (f.show_on_home ? "Yes" : "") },
      ]}
    />
  );
}
