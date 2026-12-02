import type { PriceResult, Spec, UploadInfo } from "./quote/types";

export interface Address {
  id?: string;
  name: string;
  company: string;
  phone: string;
  line1: string;
  line2: string;
  city: string;
  state_code: string;
  state?: string;
  pincode: string;
  gstin: string;
  is_default?: boolean;
}

export const EMPTY_ADDRESS: Address = {
  name: "", company: "", phone: "", line1: "", line2: "", city: "", state_code: "", pincode: "", gstin: "",
};

export interface OrderSummary {
  reference: string;
  service: "pcb" | "print3d";
  title: string;
  status: string;
  status_label: string;
  payment_status: string;
  total: number;
  quantity: number;
  layers: number;
  size: string;
  lane: string;
  dispatch_estimate: string | null;
  created_at: string;
}

export interface OrderDetail extends OrderSummary {
  spec: Spec & Record<string, unknown>;
  summary: string[][];
  price: PriceResult;
  payment_method: string;
  payment_method_label: string;
  bank_transfer: null | {
    account_name: string; bank_name: string; account_number: string; ifsc: string; upi_id: string;
    reference: string; is_placeholder: boolean;
  };
  shipping_address: Address;
  billing_address: Address;
  gstin: string;
  customer_notes: string;
  files: UploadInfo;
  file_revisions: { upload_id: string; filename: string; at: string; note: string }[];
  events: { from: string; to: string; to_label: string; note: string; by: string; at: string }[];
  comments: { body: string; by: string; at: string; attachment?: { name: string; url: string } | null }[];
  tracking: null | { courier: string; number: string; url: string };
  invoice: null;
  actions: { cancel: boolean; reupload: boolean; approve_as_is: boolean; comment: boolean; reorder: boolean };
}

export interface MyQuote {
  id: string;
  reference: string;
  service: "pcb" | "print3d";
  title: string;
  status: string;
  total: number;
  spec: { layers: number; width_mm: number; height_mm: number; quantity: number; lane: string };
  created_at: string;
  expires_at: string;
  expired: boolean;
}

/** The 5-step customer-facing timeline (cancel/refund shown separately). */
export const TIMELINE = [
  { key: "PENDING_DFM", label: "DFM review" },
  { key: "APPROVED", label: "Approved" },
  { key: "IN_FABRICATION", label: "Fabrication" },
  { key: "QC_INSPECTION", label: "Inspection" },
  { key: "SHIPPED", label: "Shipped" },
  { key: "DELIVERED", label: "Delivered" },
];

export function timelineIndex(status: string): number {
  if (status === "DFM_ISSUES") return 0;
  return TIMELINE.findIndex((s) => s.key === status);
}

export const STATUS_TONE: Record<string, string> = {
  PENDING_DFM: "bg-surface-2 text-fg",
  DFM_ISSUES: "bg-copper/15 text-accent-text",
  APPROVED: "bg-ok/15 text-ok",
  IN_FABRICATION: "bg-brand/15 text-fg",
  QC_INSPECTION: "bg-brand/15 text-fg",
  SHIPPED: "bg-brand/15 text-fg",
  DELIVERED: "bg-ok/15 text-ok",
  CANCELLED: "bg-danger/10 text-danger",
  REFUNDED: "bg-danger/10 text-danger",
};

export function shortDate(iso: string): string {
  return new Date(iso).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}

export function dateTime(iso: string): string {
  return new Date(iso).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
}

export function newIdempotencyKey(): string {
  return (crypto.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(36).slice(2)}`).replace(/[^A-Za-z0-9_-]/g, "");
}

/** Which dispatch date applies: PCB lane or 3D printing technology. */
export function dispatchKey(spec: Record<string, unknown>): string {
  return String(spec.technology ?? spec.lane ?? "");
}
