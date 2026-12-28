import { act, cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, expect, test } from "vitest";

import { authStore } from "@/lib/auth-store";
import { queryClient } from "@/lib/query-client";

import { openRoute } from "./router";

const ORG = "11111111-1111-4111-8111-111111111111";
const CLIENT = "22222222-2222-4222-8222-222222222222";
const INVOICE = "44444444-4444-4444-8444-444444444444";
const NOW = "2026-04-01T00:00:00Z";

let role = "owner";
const posted: { path: string; body: unknown }[] = [];
let issueGate: Promise<void> = Promise.resolve();

const client = {
  id: CLIENT, name: "Acme Pvt Ltd", legal_name: null, gstin: null, pan: null, state_code: "27",
  billing_address: null, email: "ap@acme.in", payment_terms_days: 30, default_tds_section: null,
  default_tds_rate_bps: null, status: "active", created_at: NOW, updated_at: NOW,
};
const settings = {
  name: "Studio", legal_name: null, gstin: null, pan: null, state_code: "27", address: null,
  invoice_prefix: "DSG", default_payment_terms_days: 30, default_gst_rate_bps: 1800,
  default_sac: "998314", bank_details: null, invoice_footer: null, brand_color: null, website: null, contact_phone: null, contact_email: null, signatory_name: null, logo_url: null,
};
const line = {
  id: "l1", line_no: 1, project_id: null, period_start: null, description: "Design work",
  sac_code: "998314", quantity: "2.500", unit_price_paise: 10001, taxable_paise: 25003,
  gst_rate_bps: 1800, cgst_paise: 2250, sgst_paise: 2250, igst_paise: 0,
};
const draft = {
  id: INVOICE, client_id: CLIENT, client_name: "Acme Pvt Ltd", status: "draft", number: null,
  fy_label: null, issue_date: null, due_date: null, place_of_supply_state_code: "27",
  tax_mode: "intra", reverse_charge: false, subtotal_paise: 25003, cgst_paise: 2250,
  sgst_paise: 2250, igst_paise: 0, total_paise: 29503, notes: null, issued_at: null,
  voided_at: null, void_reason: null, has_pdf: false, created_at: NOW, lines: [line],
};
const issued = { ...draft, status: "issued", number: "DSG/26-27/00001", issue_date: "2026-04-01", due_date: "2026-05-01", issued_at: NOW };
let current: Record<string, unknown> = draft;

const server = setupServer(
  http.post("*/api/v1/auth/refresh", () => HttpResponse.json({ access_token: "t", token_type: "bearer", expires_in: 900 })),
  http.get("*/api/v1/me", () =>
    HttpResponse.json({
      user: { id: "u1", email: "me@example.com", full_name: "Me" },
      memberships: [{ org_id: ORG, org_name: "Studio", org_slug: "studio", role, status: "active", org_suspended: false }],
    }),
  ),
  http.get(`*/api/v1/orgs/${ORG}/settings`, () => HttpResponse.json(settings)),
  http.get(`*/api/v1/orgs/${ORG}/clients`, () => HttpResponse.json({ items: [client], total: 1, page: 1, limit: 100 })),
  http.get(`*/api/v1/orgs/${ORG}/clients/${CLIENT}`, () => HttpResponse.json(client)),
  http.get(`*/api/v1/orgs/${ORG}/projects`, () => HttpResponse.json({ items: [], total: 0, page: 1, limit: 100 })),
  http.get(`*/api/v1/orgs/${ORG}/invoices`, () =>
    HttpResponse.json({ items: [], next_cursor: null }),
  ),
  http.get(`*/api/v1/orgs/${ORG}/invoices/${INVOICE}`, () => HttpResponse.json(current)),
  http.get(`*/api/v1/orgs/${ORG}/invoices/${INVOICE}/preview`, () => {
    posted.push({ path: "preview", body: null });
    return new HttpResponse(new Uint8Array([0x25, 0x50, 0x44, 0x46]), { headers: { "Content-Type": "application/pdf" } });
  }),
  http.get(`*/api/v1/orgs/${ORG}/invoices/${INVOICE}/credit-notes`, () => HttpResponse.json([])),
  http.post(`*/api/v1/orgs/${ORG}/invoices`, async ({ request }) => {
    posted.push({ path: "create", body: await request.json() });
    return HttpResponse.json(draft, { status: 201 });
  }),
  http.post(`*/api/v1/orgs/${ORG}/invoices/${INVOICE}/issue`, async () => {
    posted.push({ path: "issue", body: null });
    await issueGate;
    current = issued;
    return HttpResponse.json(issued);
  }),
  http.post(`*/api/v1/orgs/${ORG}/invoices/${INVOICE}/void`, async ({ request }) => {
    const body = await request.json();
    posted.push({ path: "void", body });
    current = { ...issued, status: "void", voided_at: NOW, void_reason: (body as { reason: string }).reason };
    return HttpResponse.json(current);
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
  posted.length = 0;
  role = "owner";
  current = draft;
  issueGate = Promise.resolve();
});
afterAll(() => {
  server.close();
});

test("the editor previews GST live and saves exact paise and basis points", async () => {
  await openRoute(`/orgs/${ORG}/invoices/new?client=${CLIENT}`);
  fireEvent.click(await screen.findByRole("button", { name: "Add line" }));

  fireEvent.change(await screen.findByLabelText("Description"), { target: { value: "Design work" } });
  fireEvent.change(screen.getByLabelText("Quantity"), { target: { value: "2.5" } });
  fireEvent.change(screen.getByLabelText("Unit price"), { target: { value: "100.01" } });

  const summary = screen.getByLabelText("Invoice totals");
  // 2.5 x 100.01 = 250.025 -> 250.03 taxable; 18% intra = 22.50 + 22.50.
  expect(within(summary).getByText("₹250.03")).toBeInTheDocument();
  expect(within(summary).getAllByText("₹22.50")).toHaveLength(2);
  expect(within(summary).getByText("₹295.03")).toBeInTheDocument();

  // A different place of supply switches to IGST on the full rate.
  fireEvent.change(screen.getByLabelText(/Place of supply/), { target: { value: "29" } });
  expect(within(screen.getByLabelText("Invoice totals")).getByText("IGST")).toBeInTheDocument();
  expect(within(screen.getByLabelText("Invoice totals")).getByText("₹295.04")).toBeInTheDocument();

  fireEvent.click(screen.getByRole("button", { name: "Save draft" }));
  await waitFor(() => { expect(posted).toHaveLength(1); });
  expect(posted[0]?.body).toMatchObject({
    client_id: CLIENT,
    place_of_supply_state_code: "29",
    lines: [{ description: "Design work", quantity: "2.5", unit_price_paise: 10001, gst_rate_bps: 1800, sac_code: "998314", project_id: null }],
  });
});

test("an incomplete line blocks saving and nothing is sent", async () => {
  await openRoute(`/orgs/${ORG}/invoices/new?client=${CLIENT}`);
  fireEvent.click(await screen.findByRole("button", { name: "Add line" }));
  fireEvent.click(screen.getByRole("button", { name: "Save draft" }));
  expect(await screen.findByText("Describe the work")).toBeInTheDocument();
  expect(posted).toHaveLength(0);
});

test("issuing waits for the server: nothing changes optimistically", async () => {
  let release: () => void = () => undefined;
  issueGate = new Promise<void>((resolve) => { release = resolve; });
  await openRoute(`/orgs/${ORG}/invoices/${INVOICE}`);
  expect(await screen.findByRole("heading", { name: "Draft invoice" })).toBeInTheDocument();

  fireEvent.click(screen.getByRole("button", { name: "Issue" }));
  expect(await screen.findByText(/assigns the next invoice number and locks this invoice/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Issue invoice" }));

  await waitFor(() => { expect(posted.map((p) => p.path)).toEqual(["issue"]); });
  // Still a draft on screen while the request is in flight, and the trigger cannot be pressed again.
  expect(screen.getByRole("heading", { name: "Draft invoice" })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Issuing..." })).toBeDisabled();

  await act(async () => { release(); await Promise.resolve(); });
  expect(await screen.findByRole("heading", { name: "DSG/26-27/00001" })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Download PDF" })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Issue" })).not.toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "Edit" })).not.toBeInTheDocument();
});

test("voiding needs a reason, then shows it", async () => {
  current = issued;
  await openRoute(`/orgs/${ORG}/invoices/${INVOICE}`);
  fireEvent.click(await screen.findByRole("button", { name: "Void" }));
  fireEvent.click(await screen.findByRole("button", { name: "Void invoice" }));
  expect(await screen.findByText(/Give a reason/)).toBeInTheDocument();
  expect(posted).toHaveLength(0);

  fireEvent.change(screen.getByLabelText("Reason"), { target: { value: "Sent to the wrong client" } });
  fireEvent.click(screen.getByRole("button", { name: "Void invoice" }));
  await waitFor(() => { expect(posted).toEqual([{ path: "void", body: { reason: "Sent to the wrong client" } }]); });
  expect(await screen.findByText(/Reason: Sent to the wrong client/)).toBeInTheDocument();
});

test("a viewer can read invoices but sees no actions", async () => {
  role = "viewer";
  await openRoute(`/orgs/${ORG}/invoices/${INVOICE}`);
  await screen.findByRole("heading", { name: "Draft invoice" });
  for (const name of ["Issue", "Delete", "Void", "Send"]) {
    expect(screen.queryByRole("button", { name })).not.toBeInTheDocument();
  }
  expect(screen.queryByRole("link", { name: "Edit" })).not.toBeInTheDocument();

  cleanup();
  const router = await openRoute(`/orgs/${ORG}/invoices/new`);
  // The new-invoice page bounces roles that cannot write back to the list.
  await waitFor(() => { expect(router.state.location.pathname).toBe(`/orgs/${ORG}/invoices`); });
  expect(screen.queryByRole("link", { name: "New invoice" })).not.toBeInTheDocument();
});

test("a draft can be previewed without issuing it, and an issued invoice has no preview button", async () => {
  URL.createObjectURL = () => "blob:draft";
  URL.revokeObjectURL = () => undefined;
  await openRoute(`/orgs/${ORG}/invoices/${INVOICE}`);
  fireEvent.click(await screen.findByRole("button", { name: "Preview" }));
  expect(await screen.findByTitle("Draft preview")).toHaveAttribute("src", "blob:draft");
  expect(posted.map((p) => p.path)).toEqual(["preview"]);

  cleanup();
  queryClient.clear(); // the draft is cached; the issued copy must be fetched
  current = issued;
  await openRoute(`/orgs/${ORG}/invoices/${INVOICE}`);
  await screen.findByRole("button", { name: "Download PDF" });
  expect(screen.queryByRole("button", { name: "Preview" })).not.toBeInTheDocument();
});
