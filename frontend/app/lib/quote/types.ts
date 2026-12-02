export type Lane = "express" | "economy";

export interface QuoteOptions {
  layers: number[];
  quantities: number[];
  thicknesses: string[];
  copper_oz: number[];
  finishes: { value: string; label: string }[];
  mask_colours: string[];
  silk_colours: string[];
  lanes: { value: Lane; label: string }[];
  max_upload_mb: number;
  quote_valid_days: number;
  rate_card_version: number;
  rate_card_placeholder: boolean;
  limits: { min_drill_mm: number; min_trace_mm: number };
}

export interface Analysis {
  copper_layers: number;
  width_mm: number;
  height_mm: number;
  size_from_outline: boolean;
  min_trace_mm: number | null;
  min_drill_mm: number | null;
  max_drill_mm: number | null;
  holes: number;
  layers_found: string[];
  files: { name: string; layer: string; copper: boolean; error: string | null }[];
  ignored: string[];
  warnings: string[];
}

export interface UploadInfo {
  id: string;
  kind?: "gerber" | "model";
  status: "PENDING" | "READY" | "FAILED";
  filename: string;
  size: number | null;
  error: string | null;
  analysis: Analysis | null;
}

export interface Spec {
  layers: number;
  width_mm: number;
  height_mm: number;
  quantity: number;
  thickness_mm: string;
  copper_oz: number;
  finish: string;
  mask_colour: string;
  silk_colour: string;
  lane: Lane;
  electrical_test: boolean;
  pincode: string;
}

export interface PriceLine {
  code: string;
  label: string;
  amount: number;
}

export interface PriceResult {
  status: "priced" | "manual";
  lane: Lane;
  quantity: number;
  manual_reasons: string[];
  warnings: string[];
  lines: PriceLine[];
  goods_total: number;
  shipping: number | null;
  shipping_zone: string | null;
  taxable_value: number;
  gst_pct: number;
  gst: number;
  total: number;
  per_board: number;
  area_cm2_per_board: number;
  weight_g: number;
  dispatch: Partial<Record<string, string>>; // PCB lane or 3D technology -> ISO date
  rate_card_placeholder: boolean;
  rate_card_version?: number;
}

export interface SavedQuote {
  id?: string;
  key?: string;
  reference: string;
  service: "pcb" | "print3d";
  title: string;
  summary: string[][];
  status: string;
  spec: Spec & Record<string, unknown>;
  result: PriceResult;
  rate_card_version: number;
  created_at: string;
  expires_at: string;
  expired: boolean;
  upload: UploadInfo | null;
  notes: string;
}

export const DEFAULT_SPEC: Spec = {
  layers: 2,
  width_mm: 50,
  height_mm: 50,
  quantity: 10,
  thickness_mm: "1.6",
  copper_oz: 1,
  finish: "HASL_LF",
  mask_colour: "green",
  silk_colour: "white",
  lane: "express",
  electrical_test: true,
  pincode: "",
};
