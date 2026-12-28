import { cleanup, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, expect, test } from "vitest";

import { authStore } from "@/lib/auth-store";
import { queryClient } from "@/lib/query-client";

import { openRoute } from "./router";

const ORG = "11111111-1111-4111-8111-111111111111";
const CLIENT = "22222222-2222-4222-8222-222222222222";
const INVOICE = "44444444-4444-4444-8444-444444444444";
const PAYMENT = "55555555-5555-4555-8555-555555555555";
const NOW = "2026-04-01T00:00:00Z";

let role = "owner";
let paymentFails: { status: number; code: string; message: string } | null = null;
const posted: { path: string; key: string | null; body: unknown }[] = [];

const client = {
  id: CLIENT, name: "Acme Pvt Ltd", legal_name: null, gstin: null, pan: null, state_code: "27",
  billing_address: null, email: "ap@acme.in", payment_terms_days: 30, default_tds_section: "194J",
  default_tds_rate_bps: 1000, status: "active", created_at: NOW, updated_at: NOW,
};
const summary = {
  id: INVOICE, client_id: CLIENT, client_name: "Acme Pvt Ltd", status: "issued", number: "DSG/26-27/00001",
  fy_label: "2026-27", issue_date: "2026-04-01", due_date: "2026-05-01", place_of_supply_state_code: "27",
  tax_mode: "intra", reverse_charge: false, subtotal_paise: 100000, cgst_paise: 9000, sgst_paise: 9000,
  igst_paise: 0, total_paise: 118000, notes: null, issued_at: NOW, voided_at: null, void_reason: null,
  has_pdf: true, created_at: NOW,
};
const balances = {
  credited_paise: 0, paid_cash_paise: 0, tds_settled_paise: 0, outstanding_paise: 118000,
  payment_status: "unpaid", days_overdue: 12,
};
const payment = {
  id: PAYMENT, client_id: CLIENT, client_name: "Acme Pvt Ltd", received_on: "2026-04-10", method: "bank_transfer",
  reference: null, amount_paise: 108000, allocated_paise: 108000, unapplied_paise: 0, created_at: NOW, notes: null,
  allocations: [{ id: "a1", invoice_id: INVOICE, invoice_number: "DSG/26-27/00001", cash_paise: 108000, tds_paise: 10000, created_at: NOW }],
};

const server = setupServer(
  http.post("*/api/v1/auth/refresh", () => HttpResponse.json({ access_token: "t", token_type: "bearer", expires_in: 900 })),
  http.get("*/api/v1/me", () =>
    HttpResponse.json({
      user: { id: "u1", email: "me@example.com", full_name: "Me" },
      memberships: [{ org_id: ORG, org_name: "Studio", org_slug: "studio", role, status: "active", org_suspended: false }],
    }),
  ),
  http.get(`*/api/v1/orgs/${ORG}/clients`, () => HttpResponse.json({ items: [client], total: 1, page: 1, limit: 100 })),
  http.get(`*/api/v1/orgs/${ORG}/clients/${CLIENT}`, () => HttpResponse.json(client)),
  http.get(`*/api/v1/orgs/${ORG}/invoices`, () =>
    HttpResponse.json({ items: [{ ...summary, ...balances }], next_cursor: null }),
  ),
  http.get(`*/api/v1/orgs/${ORG}/payments/${PAYMENT}`, () => HttpResponse.json(payment)),
  http.post(`*/api/v1/orgs/${ORG}/payments`, async ({ request }) => {
    posted.push({ path: "payment", key: request.headers.get("Idempotency-Key"), body: await request.json() });
    if (paymentFails) {
      const { status, code, message } = paymentFails;
      return HttpResponse.json({ error: { code, message, details: null } }, { status });
    }
    return HttpResponse.json(payment, { status: 201 });
  }),
  http.get(`*/api/v1/orgs/${ORG}/invoices/${INVOICE}`, () =>
    HttpResponse.json({ ...summary, ...(role === "owner" ? balances : {}), lines: [] }),
  ),
  http.get(`*/api/v1/orgs/${ORG}/invoices/${INVOICE}/credit-notes`, () => HttpResponse.json([])),
  http.post(`*/api/v1/orgs/${ORG}/invoices/${INVOICE}/credit-notes`, async ({ request }) => {
    posted.push({ path: "credit", key: null, body: await request.json() });
    return HttpResponse.json({ id: "cn1" }, { status: 201 });
  }),
  http.get(`*/api/v1/orgs/${ORG}/reports/aging`, () =>
    HttpResponse.json({
      as_of: "2026-04-13",
      totals: { current: 0, d1_30: 118000, d31_60: 0, d61_90: 0, d90_plus: 5000, total: 123000 },
      clients: [
        {
          client_id: CLIENT, client_name: "Acme Pvt Ltd", current: 0, d1_30: 118000, d31_60: 0, d61_90: 0, d90_plus: 5000, total: 123000,
          invoices: [{ invoice_id: INVOICE, number: "DSG/26-27/00001", due_date: "2026-04-01", outstanding_paise: 118000, days_overdue: 12, bucket: "d1_30" }],
        },
      ],
    }),
  ),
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
  paymentFails = null;
});
afterAll(() => {
  server.close();
});

async function fillPayment() {
  await openRoute(`/orgs/${ORG}/payments/new?client_id=${CLIENT}`);
  fireEvent.change(await screen.findByLabelText("Amount received"), { target: { value: "1080" } });
  expect(await screen.findByLabelText("Cash for DSG/26-27/00001")).toBeInTheDocument();
}

test("Settle suggests TDS on the taxable value and the cash that remains", async () => {
  await fillPayment();
  fireEvent.click(screen.getByRole("button", { name: "Settle" }));
  // 10% of the 1000.00 taxable value, not of the 1180.00 total; the rest is cash.
  expect(await screen.findByDisplayValue("100")).toBeInTheDocument();
  expect(screen.getByLabelText("Cash for DSG/26-27/00001")).toHaveValue("1080");
  expect(screen.getByLabelText("TDS for DSG/26-27/00001")).toHaveValue("100");

  fireEvent.click(screen.getByRole("button", { name: "Record payment" }));
  await waitFor(() => { expect(posted).toHaveLength(1); });
  expect(posted[0]?.body).toMatchObject({
    client_id: CLIENT,
    amount_paise: 108000,
    allocations: [{ invoice_id: INVOICE, cash_paise: 108000, tds_paise: 10000 }],
  });
  expect(await screen.findByRole("heading", { name: /Payment of 2026-04-10/ })).toBeInTheDocument();
});

test("a retry after a failure reuses the Idempotency-Key", async () => {
  paymentFails = { status: 500, code: "internal_error", message: "Something went wrong" };
  await fillPayment();
  fireEvent.click(screen.getByRole("button", { name: "Record payment" }));
  await waitFor(() => { expect(posted).toHaveLength(1); });
  await screen.findByRole("button", { name: "Record payment" });

  paymentFails = null;
  fireEvent.click(screen.getByRole("button", { name: "Record payment" }));
  await waitFor(() => { expect(posted).toHaveLength(2); });
  expect(posted[0]?.key).toBeTruthy();
  expect(posted[1]?.key).toBe(posted[0]?.key);
});

test("applying more cash than was received is caught before anything is sent", async () => {
  await fillPayment();
  fireEvent.change(screen.getByLabelText("Cash for DSG/26-27/00001"), { target: { value: "1080.01" } });
  fireEvent.click(screen.getByRole("button", { name: "Record payment" }));
  expect(await screen.findByText("The cash applied is more than the payment amount")).toBeInTheDocument();
  expect(posted).toHaveLength(0);
});

test("the API's over-allocation message is shown on the form", async () => {
  paymentFails = { status: 409, code: "over_allocated", message: "That is more than the 118000 paise outstanding on the invoice" };
  await fillPayment();
  fireEvent.click(screen.getByRole("button", { name: "Record payment" }));
  expect(await screen.findByText(/more than the 118000 paise outstanding/)).toBeInTheDocument();
});

test("the invoice shows balances and raises a credit note in paise and basis points", async () => {
  await openRoute(`/orgs/${ORG}/invoices/${INVOICE}`);
  const panel = await screen.findByRole("region", { name: "Payment" });
  expect(within(panel).getByText("12 days overdue")).toBeInTheDocument();
  expect(within(panel).getByText("₹1,180.00")).toBeInTheDocument();

  fireEvent.click(await screen.findByRole("button", { name: "Raise credit note" }));
  fireEvent.change(await screen.findByLabelText("Amount before GST"), { target: { value: "250.03" } });
  fireEvent.change(screen.getByLabelText("Reason"), { target: { value: "Scope reduced" } });
  fireEvent.click(screen.getByRole("button", { name: "Issue credit note" }));
  await waitFor(() => { expect(posted).toHaveLength(1); });
  expect(posted[0]?.body).toEqual({ taxable_paise: 25003, gst_rate_bps: 1800, reason: "Scope reduced" });
});

test("roles without payment access get no balances and no payment actions", async () => {
  role = "viewer";
  await openRoute(`/orgs/${ORG}/invoices/${INVOICE}`);
  expect(await screen.findByRole("heading", { name: "DSG/26-27/00001" })).toBeInTheDocument();
  expect(screen.queryByRole("region", { name: "Payment" })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Raise credit note" })).not.toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "Payments" })).not.toBeInTheDocument();
});

test("receivables shows each bucket and the grand total", async () => {
  await openRoute(`/orgs/${ORG}/receivables`);
  const table = (await screen.findAllByRole("table"))[0];
  if (!table) throw new Error("no table");
  expect(within(table).getByText("1-30 days")).toBeInTheDocument();
  expect(within(table).getAllByText("₹1,230.00")).toHaveLength(2); // client row and grand total
  expect(within(table).getAllByText("₹1,180.00").length).toBeGreaterThan(0);
  expect(screen.getByRole("link", { name: "DSG/26-27/00001" })).toBeInTheDocument();
});
