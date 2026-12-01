const inr = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", minimumFractionDigits: 2 });

/** Paise → "₹1,234.56" with Indian digit grouping. */
export function rupees(paise: number): string {
  return inr.format(paise / 100);
}

export function longDate(iso: string): string {
  return new Date(`${iso}T00:00:00`).toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short", year: "numeric" });
}

export function fileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

export const COLOUR_SWATCH: Record<string, string> = {
  green: "#1d5c34",
  black: "#151515",
  blue: "#1f4e9c",
  red: "#a3201f",
  white: "#f2f2ee",
};
