const TARGET_STEPS = 4;

/**
 * Round tick values covering every value and zero, lowest first. Credit notes can push a month
 * below zero, so the axis is not assumed to start there.
 */
export function axisTicks(values: number[]): number[] {
  const low = Math.min(0, ...values);
  const high = Math.max(0, ...values);
  if (low === high) return [0, 1];
  const raw = (high - low) / TARGET_STEPS;
  const magnitude = 10 ** Math.floor(Math.log10(raw));
  const step = ([1, 2, 2.5, 5].find((m) => m * magnitude >= raw) ?? 10) * magnitude;
  const first = Math.floor(low / step);
  const count = Math.ceil(high / step) - first;
  return Array.from({ length: count + 1 }, (_, i) => (first + i) * step);
}
