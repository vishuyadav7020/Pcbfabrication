import { describe, expect, it } from "vitest";

import { LEGAL_DOCS } from "./legal";

describe("legal drafts", () => {
  it("has the four required policies", () => {
    expect(Object.keys(LEGAL_DOCS).sort()).toEqual(["privacy", "refunds", "shipping", "terms"]);
  });
});
