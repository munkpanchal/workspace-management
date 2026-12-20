// Money is integer paise everywhere. Typed rupee amounts are parsed with string handling only,
// so 0.1 + 0.2 style float errors cannot reach an invoice.

// Up to 11 whole-rupee digits keeps the result under the API's 10^13 paise ceiling.
const RUPEES = /^\d{1,11}(\.\d{0,2})?$/;
const PERCENT = /^\d{1,3}(\.\d{0,2})?$/;

/** "1,500.5" -> 150050. Returns null for anything that is not a plain non-negative amount. */
export function parseRupeesToPaise(input: string): number | null {
  const cleaned = input.trim().replaceAll(",", "");
  if (!RUPEES.test(cleaned)) return null;
  const [whole = "0", fraction = ""] = cleaned.split(".");
  return Number(whole) * 100 + Number(fraction.padEnd(2, "0"));
}

/** 150050 -> "1500.50", 150000 -> "1500". For editable fields. */
export function paiseToInput(paise: number): string {
  const whole = Math.trunc(paise / 100);
  const fraction = String(paise % 100).padStart(2, "0");
  return fraction === "00" ? String(whole) : `${String(whole)}.${fraction}`;
}

const inr = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" });

export function formatPaise(paise: number): string {
  // Divide as a string-safe step: paise is an integer, so this is exact to two decimals.
  return inr.format(paise / 100);
}

const compact = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 });

/** 25000000 -> "₹2.5L". For chart axes only. Intl's own en-IN compact form writes thousands as "T". */
export function formatPaiseCompact(paise: number): string {
  const rupees = Math.abs(paise) / 100;
  const [divisor, unit] = rupees >= 1e7 ? [1e7, "Cr"] : rupees >= 1e5 ? [1e5, "L"] : rupees >= 1e3 ? [1e3, "K"] : [1, ""];
  return `${paise < 0 ? "-" : ""}₹${compact.format(rupees / divisor)}${unit}`;
}

/** "10" -> 1000 basis points, "7.5" -> 750. Null when invalid or above 100%. */
export function parsePercentToBps(input: string): number | null {
  const cleaned = input.trim();
  if (!PERCENT.test(cleaned)) return null;
  const [whole = "0", fraction = ""] = cleaned.split(".");
  const bps = Number(whole) * 100 + Number(fraction.padEnd(2, "0"));
  return bps <= 10000 ? bps : null;
}

export function bpsToInput(bps: number): string {
  return paiseToInput(bps); // same two-decimal scaling
}

export function formatBps(bps: number): string {
  return `${paiseToInput(bps)}%`;
}
