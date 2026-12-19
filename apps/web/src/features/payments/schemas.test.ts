import { describe, expect, it } from "vitest";

import { checkAllocations, toAllocations } from "./schemas";

const open = [
  { id: "a", number: "X/26-27/00001", outstanding_paise: 118000 },
  { id: "b", number: "X/26-27/00002", outstanding_paise: 5000 },
];

describe("allocation drafts", () => {
  it("drops blank rows and keeps cash and TDS", () => {
    expect(toAllocations({ a: { cash: 108000, tds: 10000 }, b: { cash: undefined, tds: undefined } })).toEqual([
      { invoice_id: "a", cash_paise: 108000, tds_paise: 10000 },
    ]);
  });

  it("accepts a full settlement", () => {
    expect(checkAllocations(108000, open, { a: { cash: 108000, tds: 10000 } })).toBeNull();
  });

  it("rejects more cash than the payment holds, but not TDS", () => {
    expect(checkAllocations(100, open, { a: { cash: 101, tds: undefined } })).toMatch(/more than the payment/);
    expect(checkAllocations(100, open, { a: { cash: 100, tds: 10000 } })).toBeNull();
  });

  it("rejects more than is outstanding on an invoice", () => {
    expect(checkAllocations(999999, open, { b: { cash: 5000, tds: 1 } })).toMatch(/outstanding on X\/26-27\/00002/);
  });
});
