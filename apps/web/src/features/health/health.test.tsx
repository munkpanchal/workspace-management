import { useSuspenseQuery } from "@tanstack/react-query";
import { screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { Suspense } from "react";
import { afterAll, afterEach, beforeAll, expect, test } from "vitest";

import { renderWithProviders } from "@/test/render";

import { healthQuery } from "./queries";

const server = setupServer(
  http.get("*/api/v1/healthz", () => HttpResponse.json({ status: "ok" })),
);
beforeAll(() => {
  server.listen({ onUnhandledFrame: "error" });
});
afterEach(() => {
  server.resetHandlers();
});
afterAll(() => {
  server.close();
});

function Status() {
  const { data } = useSuspenseQuery(healthQuery);
  return <p>{data.status}</p>;
}

test("reads /healthz through the typed client", async () => {
  renderWithProviders(
    <Suspense fallback="loading">
      <Status />
    </Suspense>,
  );
  expect(await screen.findByText("ok")).toBeInTheDocument();
});
