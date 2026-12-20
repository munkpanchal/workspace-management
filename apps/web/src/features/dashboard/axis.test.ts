import { expect, test } from "vitest";

import { axisTicks } from "./axis";

test.each([
  ["nothing billed", [0, 0], [0, 1]],
  ["round steps above the peak", [1050000, 50000], [0, 500000, 1000000, 1500000]],
  ["a month below zero keeps zero on a tick", [400, -150], [-200, 0, 200, 400]],
])("%s", (_name, values, expected) => {
  expect(axisTicks(values)).toEqual(expected);
});
