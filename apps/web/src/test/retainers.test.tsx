import { cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, expect, test } from "vitest";

import { authStore } from "@/lib/auth-store";
import { queryClient } from "@/lib/query-client";

import { openRoute } from "./router";

const ORG = "11111111-1111-4111-8111-111111111111";
const CLIENT = "22222222-2222-4222-8222-222222222222";
const RET = "66666666-6666-4666-8666-666666666666";
const DRAFT = "77777777-7777-4777-8777-777777777777";
const NOW = "2026-04-01T00:00:00Z";

let role = "owner";
let missed = [{ retainer_id: RET, retainer_title: "Monthly SEO", client_id: CLIENT, client_name: "Acme Pvt Ltd", period_start: "2026-01-01" }];
let drafts = [{ id: DRAFT, client_id: CLIENT, client_name: "Acme Pvt Ltd", status: "draft", number: null, total_paise: 5900000, created_at: NOW }];
let issueGate: Promise<void> = Promise.resolve();
const sent: { path: string; body: unknown }[] = [];

const client = {
  id: CLIENT, name: "Acme Pvt Ltd", legal_name: null, gstin: null, pan: null, state_code: "27", billing_address: null,
  email: null, payment_terms_days: 30, default_tds_section: null, default_tds_rate_bps: null, status: "active",
  created_at: NOW, updated_at: NOW,
};
const retainer = {
  id: RET, client_id: CLIENT, client_name: "Acme Pvt Ltd", project_id: null, title: "Monthly SEO", monthly_amount_paise: 5000000,
  gst_rate_bps: 1800, sac_code: "998314", billing_day: 5, start_date: "2026-01-01", end_date: null, status: "active",
  auto_issue: false, periods_billed: 3, created_at: NOW,
};
const periods = [
  { period_start: "2026-04-01", state: "billed", invoice_id: DRAFT, invoice_number: null, invoice_status: "draft" },
  { period_start: "2026-02-01", state: "skipped", invoice_id: null, invoice_number: null, invoice_status: null },
  { period_start: "2026-01-01", state: "missed", invoice_id: null, invoice_number: null, invoice_status: null },
];

const server = setupServer(
  http.post("*/api/v1/auth/refresh", () => HttpResponse.json({ access_token: "t", token_type: "bearer", expires_in: 900 })),
  http.get("*/api/v1/me", () =>
    HttpResponse.json({
      user: { id: "u1", email: "me@example.com", full_name: "Me" },
      memberships: [{ org_id: ORG, org_name: "Studio", org_slug: "studio", role, status: "active", org_suspended: false }],
    }),
  ),
  http.get(`*/api/v1/orgs/${ORG}/settings`, () =>
    HttpResponse.json({ name: "Studio", legal_name: null, gstin: null, pan: null, state_code: "27", address: null, invoice_prefix: "DSG", default_payment_terms_days: 30, default_gst_rate_bps: 1800, default_sac: "998314", bank_details: null, invoice_footer: null, brand_color: null, website: null, contact_phone: null, contact_email: null, signatory_name: null, logo_url: null }),
  ),
  http.get(`*/api/v1/orgs/${ORG}/clients`, () => HttpResponse.json({ items: [client], total: 1, page: 1, limit: 100 })),
  http.get(`*/api/v1/orgs/${ORG}/projects`, () => HttpResponse.json({ items: [], total: 0, page: 1, limit: 100 })),
  http.get(`*/api/v1/orgs/${ORG}/retainers`, () => HttpResponse.json({ items: [retainer], total: 1, page: 1, limit: 100 })),
  http.get(`*/api/v1/orgs/${ORG}/retainers/missed`, () => HttpResponse.json({ items: missed })),
  http.get(`*/api/v1/orgs/${ORG}/retainers/${RET}`, () => HttpResponse.json(retainer)),
  http.get(`*/api/v1/orgs/${ORG}/retainers/${RET}/periods`, () => HttpResponse.json(periods)),
  http.post(`*/api/v1/orgs/${ORG}/retainers`, async ({ request }) => {
    sent.push({ path: "create", body: await request.json() });
    return HttpResponse.json(retainer, { status: 201 });
  }),
  http.post(`*/api/v1/orgs/${ORG}/retainers/${RET}/periods/:period/bill`, ({ params }) => {
    sent.push({ path: "bill", body: params.period });
    missed = [];
    return HttpResponse.json({ invoice_id: DRAFT }, { status: 201 });
  }),
  http.post(`*/api/v1/orgs/${ORG}/retainers/${RET}/periods/:period/skip`, ({ params }) => {
    sent.push({ path: "skip", body: params.period });
    missed = [];
    return new HttpResponse(null, { status: 204 });
  }),
  http.post(`*/api/v1/orgs/${ORG}/retainers/${RET}/pause`, () => {
    sent.push({ path: "pause", body: null });
    return HttpResponse.json({ ...retainer, status: "paused" });
  }),
  http.get(`*/api/v1/orgs/${ORG}/invoices`, ({ request }) => {
    const u = new URL(request.url);
    sent.push({ path: "list", body: Object.fromEntries(u.searchParams) });
    return HttpResponse.json({ items: drafts, next_cursor: null });
  }),
  http.post(`*/api/v1/orgs/${ORG}/invoices/${DRAFT}/issue`, async () => {
    sent.push({ path: "issue", body: null });
    await issueGate;
    drafts = [];
    return HttpResponse.json({ id: DRAFT, status: "issued" });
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
  sent.length = 0;
  role = "owner";
  missed = [{ retainer_id: RET, retainer_title: "Monthly SEO", client_id: CLIENT, client_name: "Acme Pvt Ltd", period_start: "2026-01-01" }];
  drafts = [{ id: DRAFT, client_id: CLIENT, client_name: "Acme Pvt Ltd", status: "draft", number: null, total_paise: 5900000, created_at: NOW }];
  issueGate = Promise.resolve();
});
afterAll(() => {
  server.close();
});

test("the form sends the amount as paise, the rate as basis points and the billing day as a number", async () => {
  await openRoute(`/orgs/${ORG}/retainers/new?client=${CLIENT}`);
  fireEvent.change(await screen.findByLabelText("Title (printed on each invoice)"), { target: { value: "Monthly SEO" } });
  fireEvent.change(screen.getByLabelText("Monthly amount, before GST"), { target: { value: "50000.50" } });
  fireEvent.change(screen.getByLabelText("Billing day of the month (1 to 28)"), { target: { value: "7" } });
  fireEvent.click(screen.getByRole("button", { name: "Create retainer" }));
  await waitFor(() => { expect(sent.filter((s) => s.path === "create")).toHaveLength(1); });
  expect(sent.find((s) => s.path === "create")?.body).toMatchObject({
    client_id: CLIENT,
    title: "Monthly SEO",
    monthly_amount_paise: 5000050,
    gst_rate_bps: 1800,
    sac_code: "998314",
    billing_day: 7,
    project_id: null,
    end_date: null,
    auto_issue: false,
  });
});

test("an invalid billing day blocks saving and nothing is sent", async () => {
  await openRoute(`/orgs/${ORG}/retainers/new?client=${CLIENT}`);
  fireEvent.change(await screen.findByLabelText("Title (printed on each invoice)"), { target: { value: "X" } });
  fireEvent.change(screen.getByLabelText("Monthly amount, before GST"), { target: { value: "100" } });
  fireEvent.change(screen.getByLabelText("Billing day of the month (1 to 28)"), { target: { value: "31" } });
  fireEvent.click(screen.getByRole("button", { name: "Create retainer" }));
  expect(await screen.findByText("A day from 1 to 28")).toBeInTheDocument();
  expect(sent).toHaveLength(0);
});

test("older missed months are listed with bill and skip, and the list refreshes after acting", async () => {
  await openRoute(`/orgs/${ORG}/retainers`);
  const panel = await screen.findByRole("region", { name: "Months that were never billed" });
  expect(within(panel).getByText("January 2026")).toBeInTheDocument();

  fireEvent.click(within(panel).getByRole("button", { name: "Bill now" }));
  await waitFor(() => { expect(sent.find((s) => s.path === "bill")?.body).toBe("2026-01-01"); });
  await waitFor(() => { expect(screen.queryByRole("region", { name: "Months that were never billed" })).not.toBeInTheDocument(); });
});

test("the retainer page shows each month's state and offers the right action", async () => {
  await openRoute(`/orgs/${ORG}/retainers/${RET}`);
  expect(await screen.findByRole("heading", { name: "Monthly SEO" })).toBeInTheDocument();
  const rows = screen.getAllByRole("row");
  expect(within(rows[1] ?? document.body).getByText("April 2026")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Re-open" })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Bill now" })).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Pause" }));
  await waitFor(() => { expect(sent.some((s) => s.path === "pause")).toBe(true); });
});

test("the review inbox lists retainer drafts only and waits for the server before the row goes", async () => {
  let release: () => void = () => undefined;
  issueGate = new Promise<void>((resolve) => { release = resolve; });
  await openRoute(`/orgs/${ORG}/retainers/review`);
  expect(await screen.findByText("Acme Pvt Ltd")).toBeInTheDocument();
  expect(sent.find((s) => s.path === "list")?.body).toMatchObject({ status: "draft", from_retainer: "true" });

  fireEvent.click(screen.getByRole("button", { name: "Issue" }));
  fireEvent.click(await screen.findByRole("button", { name: "Issue invoice" }));
  await waitFor(() => { expect(sent.some((s) => s.path === "issue")).toBe(true); });
  expect(screen.getByText("Acme Pvt Ltd")).toBeInTheDocument(); // not optimistic
  release();
  expect(await screen.findByText("Nothing to review")).toBeInTheDocument();
});

test("a viewer can read retainers but gets no actions", async () => {
  role = "viewer";
  await openRoute(`/orgs/${ORG}/retainers`);
  expect((await screen.findAllByRole("link", { name: "Monthly SEO" })).length).toBeGreaterThan(0);
  expect(screen.queryByRole("button", { name: "Bill now" })).not.toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "New retainer" })).not.toBeInTheDocument();
});
