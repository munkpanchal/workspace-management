import { describe, expect, test } from "vitest";

import { suggestedTds, lineTax, parseQuantityMilli, sumTotals } from "./gst";

// The same fixtures the API's test_gst.py checks, so the preview cannot drift from the server.
describe("lineTax", () => {
  test.each([
    ["2.5", 10001, 1800, true, { taxable: 25003, cgst: 2250, sgst: 2250, igst: 0 }],
    ["2.5", 10001, 1800, false, { taxable: 25003, cgst: 0, sgst: 0, igst: 4501 }],
    ["1", 101, 1800, true, { taxable: 101, cgst: 9, sgst: 9, igst: 0 }],
    ["1", 101, 1800, false, { taxable: 101, cgst: 0, sgst: 0, igst: 18 }],
    ["1", 50, 1800, true, { taxable: 50, cgst: 5, sgst: 5, igst: 0 }], // 4.5 rounds up
    ["1", 10, 500, true, { taxable: 10, cgst: 0, sgst: 0, igst: 0 }], // 0.25
    ["1", 10, 500, false, { taxable: 10, cgst: 0, sgst: 0, igst: 1 }], // 0.5 rounds up
    ["0.335", 100, 0, true, { taxable: 34, cgst: 0, sgst: 0, igst: 0 }], // 33.5 rounds up
    ["1", 12345, 1200, true, { taxable: 12345, cgst: 741, sgst: 741, igst: 0 }],
    ["1", 12345, 1200, false, { taxable: 12345, cgst: 0, sgst: 0, igst: 1481 }],
  ])("%s x %i at %i bps (intra=%s)", (quantity, price, rate, intra, expected) => {
    expect(lineTax({ quantity, unitPricePaise: price, rateBps: rate }, intra)).toEqual(expected);
  });

  test("an incomplete line has no tax yet", () => {
    expect(lineTax({ quantity: "", unitPricePaise: 100, rateBps: 1800 }, true)).toBeNull();
    expect(lineTax({ quantity: "1", unitPricePaise: undefined, rateBps: 1800 }, true)).toBeNull();
    expect(lineTax({ quantity: "1", unitPricePaise: 100, rateBps: undefined }, true)).toBeNull();
  });

  test("large amounts stay exact", () => {
    const t = lineTax({ quantity: "999999999.999", unitPricePaise: 10_000_000_000_000, rateBps: 1800 }, false);
    expect(t?.taxable).toBe(9999999999990000000000);
  });
});

test("parseQuantityMilli", () => {
  expect(parseQuantityMilli("2.5")).toBe(2500n);
  expect(parseQuantityMilli("0.001")).toBe(1n);
  for (const bad of ["0", "-1", "1.2345", "abc", "", "1e3"]) expect(parseQuantityMilli(bad)).toBeNull();
});

test("totals are plain sums of the line values with no round-off", () => {
  const a = lineTax({ quantity: "1", unitPricePaise: 101, rateBps: 1800 }, true);
  const b = lineTax({ quantity: "2.5", unitPricePaise: 10001, rateBps: 500 }, true);
  const t = sumTotals([a, b, null]);
  expect(t).toEqual({ subtotal: 25104, cgst: 9 + 625, sgst: 9 + 625, igst: 0, total: 25104 + 2 * 634 });
});

describe("suggestedTds", () => {
  test.each([
    [100000, 1000, 10000],
    [25003, 1000, 2500],
    [25005, 1000, 2501],
    [101, 200, 2],
    [50, 100, 1],
    [0, 1000, 0],
    [100000, 0, 0],
  ])("%i paise at %i bps is %i", (taxable, rate, expected) => {
    expect(suggestedTds(taxable, rate)).toBe(expected);
  });
});
