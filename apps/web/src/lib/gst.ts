// A preview of the server's GST arithmetic for the invoice editor. The API recomputes everything
// when the invoice is saved and issued, and its numbers are the ones that count. BigInt keeps
// large amounts exact; there is no floating point anywhere.

export interface LineInput {
  /** Decimal text with up to three places, for example "2.5". */
  quantity: string;
  unitPricePaise: number | undefined;
  rateBps: number | undefined;
}

export interface LineTax {
  taxable: number;
  cgst: number;
  sgst: number;
  igst: number;
}

export interface Totals {
  subtotal: number;
  cgst: number;
  sgst: number;
  igst: number;
  total: number;
}

const QTY = /^\d{1,9}(\.\d{0,3})?$/;

/** "2.5" -> 2500n (thousandths), or null when it is not a valid quantity. */
export function parseQuantityMilli(text: string): bigint | null {
  const t = text.trim();
  if (!QTY.test(t)) return null;
  const [whole = "0", frac = ""] = t.split(".");
  const milli = BigInt(whole) * 1000n + BigInt(frac.padEnd(3, "0"));
  return milli > 0n ? milli : null;
}

// round half up of n / d for non-negative n and positive d
const divRound = (n: bigint, d: bigint): bigint => (2n * n + d) / (2n * d);

/** Null when the line is not complete enough to price. */
export function lineTax(line: LineInput, intra: boolean): LineTax | null {
  const milli = parseQuantityMilli(line.quantity);
  if (milli === null || line.unitPricePaise === undefined || line.rateBps === undefined) return null;
  const taxable = divRound(milli * BigInt(line.unitPricePaise), 1000n);
  const rate = BigInt(line.rateBps);
  if (intra) {
    const half = Number(divRound(taxable * rate, 20000n));
    return { taxable: Number(taxable), cgst: half, sgst: half, igst: 0 };
  }
  return { taxable: Number(taxable), cgst: 0, sgst: 0, igst: Number(divRound(taxable * rate, 10000n)) };
}

export function sumTotals(lines: (LineTax | null)[]): Totals {
  const t = { subtotal: 0, cgst: 0, sgst: 0, igst: 0 };
  for (const l of lines) {
    if (!l) continue;
    t.subtotal += l.taxable;
    t.cgst += l.cgst;
    t.sgst += l.sgst;
    t.igst += l.igst;
  }
  return { ...t, total: t.subtotal + t.cgst + t.sgst + t.igst };
}

/** TDS is on the taxable value, never on GST: round half up of taxable x rate / 10000 (paise). */
export function suggestedTds(taxablePaise: number, rateBps: number): number {
  return Number((BigInt(taxablePaise) * BigInt(rateBps) * 2n + 10000n) / 20000n);
}
