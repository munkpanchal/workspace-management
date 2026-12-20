import { describe, expect, test } from "vitest";

import { bpsToInput, formatBps, formatPaise, formatPaiseCompact, paiseToInput, parsePercentToBps, parseRupeesToPaise } from "./money";

describe("parseRupeesToPaise", () => {
  test.each([
    ["0", 0],
    ["1", 100],
    ["1.5", 150],
    ["1.50", 150],
    ["1.05", 105],
    ["0.07", 7],
    [".5", null],
    ["1,50,000.25", 15000025],
    [" 12 ", 1200],
    ["1.", 100],
    ["1.234", null],
    ["-5", null],
    ["abc", null],
    ["1e5", null],
    ["", null],
    ["99999999999.99", 9999999999999],
    ["100000000000", null],
  ])("%j -> %j", (input, expected) => {
    expect(parseRupeesToPaise(input)).toBe(expected);
  });

  test("never goes through float arithmetic", () => {
    // 0.1 + 0.2 and 1.15 * 100 are the classic float traps.
    expect(parseRupeesToPaise("0.3")).toBe(30);
    expect(parseRupeesToPaise("1.15")).toBe(115);
    expect(parseRupeesToPaise("4.35")).toBe(435);
  });
});

describe("paiseToInput", () => {
  test.each([
    [0, "0"],
    [150000, "1500"],
    [150050, "1500.50"],
    [7, "0.07"],
    [105, "1.05"],
  ])("%j -> %j", (paise, text) => {
    expect(paiseToInput(paise)).toBe(text);
  });

  test("round-trips", () => {
    for (const p of [0, 1, 99, 100, 12345, 9999999999999]) {
      expect(parseRupeesToPaise(paiseToInput(p))).toBe(p);
    }
  });
});

test("formatPaise uses Indian grouping and the rupee sign", () => {
  expect(formatPaise(15000025)).toBe("₹1,50,000.25");
  expect(formatPaise(0)).toBe("₹0.00");
  expect(formatPaise(123456789)).toBe("₹12,34,567.89");
});

describe("percent and basis points", () => {
  test.each([
    ["10", 1000],
    ["7.5", 750],
    ["0.25", 25],
    ["100", 10000],
    ["100.01", null],
    ["-1", null],
    ["", null],
  ])("%j -> %j", (input, expected) => {
    expect(parsePercentToBps(input)).toBe(expected);
  });
  test("formats back", () => {
    expect(bpsToInput(750)).toBe("7.50");
    expect(formatBps(1000)).toBe("10%");
  });
});

test.each([
  [0, "₹0"],
  [50000, "₹500"],
  [2500000, "₹25K"],
  [25000000, "₹2.5L"],
  [1250000000, "₹1.25Cr"],
  [-5000000, "-₹50K"],
])("formatPaiseCompact(%i) is %s", (paise, expected) => {
  expect(formatPaiseCompact(paise)).toBe(expected);
});
