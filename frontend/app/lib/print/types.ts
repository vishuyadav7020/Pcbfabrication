import type { PriceResult } from "../quote/types";

export type Technology = "fdm" | "resin";

export interface PrintOptions {
  technologies: {
    value: Technology;
    label: string;
    build_mm: [number, number, number];
    dispatch_days: number;
    layer_heights: string[];
    infill_options: number[];
    materials: { value: string; label: string; colours: string[] }[];
  }[];
  finishes: { value: string; label: string }[];
  quantities: number[];
  max_upload_mb: number;
  quote_valid_days: number;
  rate_card_version: number;
  rate_card_placeholder: boolean;
}

export interface ModelAnalysis {
  kind: "model";
  format: string;
  triangles: number;
  x_mm: number;
  y_mm: number;
  z_mm: number;
  volume_cm3: number;
  surface_cm2: number;
  watertight: boolean;
  warnings: string[];
}

export interface PrintSpec {
  technology: Technology;
  material: string;
  colour: string;
  layer_height: string;
  infill: number;
  finish: string;
  quantity: number;
  pincode: string;
}

export type PrintResult = PriceResult;

export const MATERIAL_COLOUR: Record<string, string> = {
  black: "#2a2a2a",
  white: "#ededea",
  grey: "#8a8f94",
  red: "#b3261e",
  blue: "#1f4e9c",
  clear: "#cfe3f5",
};
