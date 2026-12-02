/** Static marketing content shared by several pages. */

export const STEPS = [
  {
    n: "01",
    title: "Upload your Gerbers",
    body: "Drop a ZIP exported from KiCad, Altium, EasyEDA or Eagle. We detect layers, board size and drill sizes and pre-fill your specs.",
  },
  {
    n: "02",
    title: "Get an instant price",
    body: "Pick quantity, thickness, finish, colour and lane. You see the full breakdown with GST and an estimated dispatch date.",
  },
  {
    n: "03",
    title: "Engineer DFM review",
    body: "Before anything is made, an engineer checks your design against the factory's limits. Problems are flagged with clear notes.",
  },
  {
    n: "04",
    title: "Fabrication by a partner fab",
    body: "Your order goes to a vetted partner: in India for Express, overseas for Economy. We track it end to end.",
  },
  {
    n: "05",
    title: "Inspection and dispatch",
    body: "Boards come to Gurugram for incoming inspection, then ship to you with tracking and a GST invoice.",
  },
];

export const LANES = [
  {
    key: "express",
    name: "Express",
    where: "Made in India",
    dispatch: "3–6 working days",
    best: "Prototypes, urgent fixes, small batches",
    points: ["Partner fabs in India", "No customs delays", "Higher price per board"],
  },
  {
    key: "economy",
    name: "Economy",
    where: "Made overseas",
    dispatch: "10–15 working days",
    best: "Cost-sensitive and larger quantities",
    points: ["Lowest price per board", "Customs handled by us", "Same DFM review and inspection"],
  },
];

export const SERVICES = [
  { icon: "fab" as const, title: "Bare PCB fabrication", body: "1–6 layer FR-4 boards with HASL or ENIG, in your choice of mask colour." },
  { icon: "dfm" as const, title: "DFM / CAM review", body: "Every order is checked by an engineer before fabrication. No surprises after you've paid." },
  { icon: "qc" as const, title: "Incoming inspection", body: "Boards are inspected in Gurugram before they ship: visual, dimensional and e-test reports." },
  { icon: "print" as const, title: "3D printing", body: "FDM (PLA, PETG, ABS, TPU) and resin prints from your STL, with an instant price.", to: "/3d-printing" },
  { icon: "pcba" as const, title: "PCB assembly", body: "Component sourcing and assembly.", soon: true },
];

export const AUDIENCE = [
  { title: "Hardware startups", body: "Iterate quickly with Express prototypes, then switch to Economy for pilot runs." },
  { title: "Students and makers", body: "Small quantities, clear pricing, and an engineer who explains what to fix." },
  { title: "Colleges and labs", body: "GST invoices, purchase-order friendly, bank transfer for approved institutions." },
  { title: "Product companies", body: "One Indian supplier with DFM, inspection and support, instead of managing factories yourself." },
];
