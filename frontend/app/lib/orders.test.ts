import { describe, expect, it } from "vitest";

import { safeNext } from "./auth";
import { timelineIndex } from "./orders";

describe("login redirect safety", () => {
  it("allows same-site paths only", () => {
    expect(safeNext("/checkout/abc?key=1")).toBe("/checkout/abc?key=1");
    expect(safeNext(null)).toBe("/account");
    expect(safeNext("https://evil.example")).toBe("/account");
    expect(safeNext("//evil.example")).toBe("/account");
    expect(safeNext("/\\evil.example")).toBe("/account");
  });
});

describe("order timeline", () => {
  it("maps statuses to steps, with DFM issues on the review step", () => {
    expect(timelineIndex("PENDING_DFM")).toBe(0);
    expect(timelineIndex("DFM_ISSUES")).toBe(0);
    expect(timelineIndex("SHIPPED")).toBe(4);
    expect(timelineIndex("CANCELLED")).toBe(-1);
  });
});
