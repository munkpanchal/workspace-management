import { QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { createMemoryHistory, createRouter, RouterProvider } from "@tanstack/react-router";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, expect, test } from "vitest";

import { authStore } from "@/lib/auth-store";
import { queryClient } from "@/lib/query-client";
import { routeTree } from "@/routeTree.gen";

const ORG = "11111111-1111-4111-8111-111111111111";
const CLIENT = "22222222-2222-4222-8222-222222222222";
const PROJECT = "33333333-3333-4333-8333-333333333333";
const NOW = "2026-04-01T00:00:00Z";

let role = "owner";
const seen: URL[] = [];

const client = {
  id: CLIENT, name: "Acme Pvt Ltd", legal_name: null, gstin: null, pan: null, state_code: null,
  billing_address: null, email: "ap@acme.in", payment_terms_days: 30, default_tds_section: null,
  default_tds_rate_bps: null, status: "active", created_at: NOW, updated_at: NOW,
};
const project = (withCost: boolean) => ({
  id: PROJECT, client_id: CLIENT, client_name: "Acme Pvt Ltd", code: "WEB-1", name: "Website",
  billing_type: "fixed", status: "active", budget_paise: 5000000, start_date: null, end_date: null,
  created_at: NOW, ...(withCost ? { cost_total_paise: 123456 } : {}),
});
const page = <T,>(items: T[], url: URL) => ({
  items, total: 60, page: Number(url.searchParams.get("page") ?? 1), limit: Number(url.searchParams.get("limit") ?? 25),
});

const server = setupServer(
  http.post("*/api/v1/auth/refresh", () => HttpResponse.json({ access_token: "t", token_type: "bearer", expires_in: 900 })),
  http.get("*/api/v1/me", () =>
    HttpResponse.json({
      user: { id: "u1", email: "me@example.com", full_name: "Me" },
      memberships: [{ org_id: ORG, org_name: "Studio", org_slug: "studio", role, status: "active" }],
    }),
  ),
  http.get(`*/api/v1/orgs/${ORG}/clients`, ({ request }) => {
    const url = new URL(request.url);
    seen.push(url);
    return HttpResponse.json(page([client], url));
  }),
  http.get(`*/api/v1/orgs/${ORG}/clients/${CLIENT}`, () => HttpResponse.json(client)),
  http.get(`*/api/v1/orgs/${ORG}/clients/${CLIENT}/contacts`, () => HttpResponse.json([])),
  http.get(`*/api/v1/orgs/${ORG}/projects`, ({ request }) => {
    const url = new URL(request.url);
    seen.push(url);
    return HttpResponse.json(page([project(role === "owner")], url));
  }),
  http.get(`*/api/v1/orgs/${ORG}/projects/${PROJECT}`, ({ request }) => {
    seen.push(new URL(request.url));
    return HttpResponse.json(project(role === "owner"));
  }),
  http.get(`*/api/v1/orgs/${ORG}/projects/${PROJECT}/costs`, ({ request }) => {
    seen.push(new URL(request.url));
    return HttpResponse.json({ items: [], total: 0, page: 1, limit: 25 });
  }),
);

beforeAll(() => {
  server.listen({ onUnhandledFrame: "error" });
});
afterEach(() => {
  cleanup();
  server.resetHandlers();
  queryClient.clear();
  authStore.setToken(null);
  seen.length = 0;
  role = "owner";
});
afterAll(() => {
  server.close();
});

async function open(path: string) {
  authStore.setToken("t"); // signed in; the bootstrap refresh runs only once per page load
  const router = createRouter({
    routeTree,
    history: createMemoryHistory({ initialEntries: [path] }),
    context: { queryClient, auth: authStore },
  });
  render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  await act(async () => {
    await router.load();
  });
  return router;
}

test("list state comes from the URL and changes go back into it", async () => {
  const router = await open(`/orgs/${ORG}/clients?page=2&sort=-name&q=acme`);
  await screen.findByText("Acme Pvt Ltd");

  // The request carries exactly what the URL says.
  const first = seen[0];
  expect(first?.searchParams.get("page")).toBe("2");
  expect(first?.searchParams.get("sort")).toBe("-name");
  expect(first?.searchParams.get("q")).toBe("acme");
  expect(screen.getByText(/Page 2 of 3/)).toBeInTheDocument();

  fireEvent.click(screen.getByRole("button", { name: "Next" }));
  await waitFor(() => { expect(router.state.location.search).toMatchObject({ page: 3, sort: "-name", q: "acme" }); });

  // Sorting resets to page 1 and flips direction, all in the URL.
  fireEvent.click(screen.getByRole("button", { name: /^Name/ }));
  await waitFor(() => { expect(router.state.location.search).toMatchObject({ page: 1 }); });
  expect(seen.at(-1)?.searchParams.get("page")).toBe("1");
});

test("garbage in the URL falls back to defaults instead of failing", async () => {
  await open(`/orgs/${ORG}/clients?page=abc&limit=9999&status=weird`);
  await screen.findByText("Acme Pvt Ltd");
  expect(seen[0]?.searchParams.get("page")).toBe("1");
  expect(seen[0]?.searchParams.get("limit")).toBe("25");
  expect(seen[0]?.searchParams.has("status")).toBe(false);
});

test("a sheet opened from the client hub leaves no overlay or scroll lock behind", async () => {
  const router = await open(`/orgs/${ORG}/clients/${CLIENT}?tab=contacts`);
  fireEvent.click(await screen.findByRole("button", { name: "Add contact" }));
  expect(await screen.findByRole("dialog")).toBeInTheDocument();
  expect(document.body.style.pointerEvents).toBe("none");

  // Navigate away while the sheet is still open, as a link click or back button would.
  await act(async () => {
    await router.navigate({ to: "/orgs/$orgId/projects", params: { orgId: ORG } });
  });
  await screen.findByRole("heading", { name: "Projects" });
  await waitFor(() => { expect(screen.queryByRole("dialog")).not.toBeInTheDocument(); });
  expect(document.body.style.pointerEvents).not.toBe("none");
  expect(document.body.hasAttribute("data-scroll-locked")).toBe(false);
  expect(document.querySelector("[data-slot='sheet-overlay']")).toBeNull();
});

test("a viewer sees no write actions and no cost data", async () => {
  role = "viewer";
  await open(`/orgs/${ORG}/clients`);
  await screen.findByText("Acme Pvt Ltd");
  expect(screen.queryByRole("link", { name: "Add client" })).not.toBeInTheDocument();

  const router = await open(`/orgs/${ORG}/projects/${PROJECT}?tab=costs`);
  await screen.findByRole("heading", { name: /WEB-1/ });
  expect(router.state.location.pathname).toBe(`/orgs/${ORG}/projects/${PROJECT}`);
  expect(screen.queryByRole("tab", { name: "Costs" })).not.toBeInTheDocument();
  expect(screen.queryByText("Total costs")).not.toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "Edit" })).not.toBeInTheDocument();
  // The costs endpoint is never even requested.
  expect(seen.some((u) => u.pathname.endsWith("/costs"))).toBe(false);
});

test("an owner sees cost data and write actions", async () => {
  await open(`/orgs/${ORG}/projects/${PROJECT}`);
  await screen.findByRole("heading", { name: /WEB-1/ });
  expect(screen.getByRole("tab", { name: "Costs" })).toBeInTheDocument();
  expect(within(screen.getByRole("main")).getByText("₹1,234.56")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Edit" })).toBeInTheDocument();
});
