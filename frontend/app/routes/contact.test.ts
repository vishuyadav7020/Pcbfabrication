import { describe, expect, it } from "vitest";

import { validate } from "./contact";

const ok = { name: "Asha", email: "asha@example.com", phone: "", message: "Need 10 boards please", consent: true };

describe("contact form validation", () => {
  it("accepts a valid form", () => {
    expect(validate(ok)).toEqual({});
  });

  it("flags every invalid field with a helpful message", () => {
    const e = validate({ name: "A", email: "nope", phone: "abc", message: "short", consent: false });
    expect(Object.keys(e).sort()).toEqual(["consent", "email", "message", "name", "phone"]);
    expect(e.phone).toMatch(/\+91/);
  });

  it("allows an Indian phone number with spaces", () => {
    expect(validate({ ...ok, phone: "+91 98765 43210" })).toEqual({});
  });
});
