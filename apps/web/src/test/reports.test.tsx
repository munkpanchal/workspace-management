import { QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, renderHook, screen, waitFor, within } from "@testing-library/react";
import type { ReactNode } from "react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, expect, test, vi } from "vitest";

import { auditKeys } from "@/features/audit/queries";
import { useIssueInvoice } from "@/features/invoices/mutations";
import { useSaveCost } from "@/features/projects/mutations";
import { reportKeys } from "@/features/reports/queries";
import { usePauseRetainer } from "@/features/retainers/mutations";
import { authStore } from "@/lib/auth-store";
import { queryClient } from "@/lib/query-client";

import { openRoute } from "./router";

const ORG = "11111111-1111-4111-8111-111111111111";
const CLIENT = "22222222-2222-4222-8222-222222222222";
const PROJECT = "33333333-3333-4333-8333-333333333333";
const INVOICE = "44444444-4444-4444-8444-444444444444";
const RETAINER = "77777777-7777-4777-8777-777777777777";
const NOW = "2026-04-01T10:00:00Z";

let role = "owner";
let marginStatus = 200;
let drafts: object[] = [];
const requests: { path: string; query: Record<string, string>; auth: string | null }[] = [];

const aging = {
  as_of: "2026-04-20",
  totals: { current: 100000, d1_30: 250000, d31_60: 0, d61_90: 0, d90_plus: 750000, total: 1100000 },
  clients: [
    {
      client_id: CLIENT, client_name: "Acme Pvt Ltd", current: 100000, d1_30: 250000, d31_60: 0, d61_90: 0, d90_plus: 750000, total: 1100000,
      invoices: [
        { invoice_id: INVOICE, number: "DSG/26-27/00001", due_date: "2026-01-01", outstanding_paise: 750000, days_overdue: 109, bucket: "d90_plus" },
        { invoice_id: "55555555-5555-4555-8555-555555555555", number: "DSG/26-27/00002", due_date: "2026-04-30", outstanding_paise: 100000, days_overdue: 0, bucket: "current" },
      ],
    },
  ],
};
const revenue = {
  months: ["2026-02-01", "2026-03-01"],
  clients: [{ client_id: CLIENT, client_name: "Acme Pvt Ltd", by_month: [1050000, 50000], total_paise: 1100000 }],
  totals_by_month: [1050000, 50000],
  total_paise: 1100000,
};
const margin = {
  totals: { revenue_taxable_paise: 750000, cost_paise: 1000000, margin_paise: -250000, margin_pct: -33.33 },
  projects: [
    { project_id: PROJECT, code: "WEB1", name: "Website", status: "active", client_id: CLIENT, client_name: "Acme Pvt Ltd", revenue_taxable_paise: 750000, cost_paise: 1000000, margin_paise: -250000, margin_pct: -33.33 },
    { project_id: "66666666-6666-4666-8666-666666666666", code: "NEW", name: "Idle", status: "active", client_id: CLIENT, client_name: "Acme Pvt Ltd", revenue_taxable_paise: 0, cost_paise: 0, margin_paise: 0, margin_pct: null },
  ],
};
const mrr = { mrr_paise: 7000000, active_count: 2, paused_count: 1, items: [{ retainer_id: "77777777-7777-4777-8777-777777777777", client_id: CLIENT, client_name: "Acme Pvt Ltd", title: "Monthly SEO", monthly_amount_paise: 5000000 }] };

const entry = (id: number, action: string, extra: object = {}) => ({
  id, created_at: NOW, action, entity_type: "invoice", entity_id: INVOICE,
  actor: { id: "u1", full_name: "Asha Rao", email: "asha@example.com" }, changes: { notes: { old: null, new: "Thanks" } }, request_id: "r", ...extra,
});

const invoice = { id: INVOICE, client_id: CLIENT, client_name: "Acme Pvt Ltd", status: "draft", number: null, issue_date: null, due_date: null, subtotal_paise: 100000, total_paise: 118000, created_at: NOW };
const payment = { id: "88888888-8888-4888-8888-888888888888", client_id: CLIENT, client_name: "Acme Pvt Ltd", received_on: "2026-04-10", method: "upi", reference: null, amount_paise: 300000, allocated_paise: 250000, unapplied_paise: 50000, created_at: NOW };
const project = { id: PROJECT, client_id: CLIENT, client_name: "Acme Pvt Ltd", code: "WEB1", name: "Website", billing_type: "fixed", status: "active", budget_paise: 0, start_date: null, end_date: "2026-06-30", created_at: NOW };

function track(request: Request) {
  const u = new URL(request.url);
  requests.push({ path: u.pathname, query: Object.fromEntries(u.searchParams), auth: request.headers.get("authorization") });
}

const server = setupServer(
  http.post("*/api/v1/auth/refresh", () => HttpResponse.json({ access_token: "t", token_type: "bearer", expires_in: 900 })),
  http.get("*/api/v1/me", () =>
    HttpResponse.json({
      user: { id: "u1", email: "me@example.com", full_name: "Me" },
      memberships: [{ org_id: ORG, org_name: "Studio", org_slug: "studio", role, status: "active", org_suspended: false }],
    }),
  ),
  http.get(`*/api/v1/orgs/${ORG}/reports/aging`, () => HttpResponse.json(aging)),
  http.get(`*/api/v1/orgs/${ORG}/reports/revenue`, () => HttpResponse.json(revenue)),
  http.get(`*/api/v1/orgs/${ORG}/reports/margin`, () =>
    marginStatus === 200 ? HttpResponse.json(margin) : HttpResponse.json({ error: { code: "boom", message: "Database unavailable" } }, { status: marginStatus }),
  ),
  http.get(`*/api/v1/orgs/${ORG}/reports/retainers`, () => HttpResponse.json(mrr)),
  http.get(`*/api/v1/orgs/${ORG}/invoices`, ({ request }) =>
    HttpResponse.json({ items: new URL(request.url).searchParams.get("from_retainer") === "true" ? drafts : [invoice], next_cursor: null }),
  ),
  http.get(`*/api/v1/orgs/${ORG}/payments`, () => HttpResponse.json({ items: [payment], next_cursor: null })),
  http.get(`*/api/v1/orgs/${ORG}/projects`, () => HttpResponse.json({ items: [project], total: 1, page: 1, limit: 5 })),
  http.get(`*/api/v1/orgs/${ORG}/retainers/missed`, () => HttpResponse.json({ items: [] })),
  http.get(`*/api/v1/orgs/${ORG}/exports/invoices.csv`, ({ request }) => {
    track(request);
    return new HttpResponse("number\r\nDSG/1\r\n", { headers: { "content-type": "text/csv; charset=utf-8", "content-disposition": 'attachment; filename="invoices-2026-04-20.csv"' } });
  }),
  http.post(`*/api/v1/orgs/${ORG}/invoices/${INVOICE}/issue`, () => HttpResponse.json({ id: INVOICE, status: "issued" })),
  http.post(`*/api/v1/orgs/${ORG}/retainers/${RETAINER}/pause`, () => HttpResponse.json({ id: RETAINER, status: "paused" })),
  http.post(`*/api/v1/orgs/${ORG}/projects/${PROJECT}/costs`, () => HttpResponse.json({ id: "c1" }, { status: 201 })),
  http.get(`*/api/v1/orgs/${ORG}/audit-log`, ({ request }) => {
    track(request);
    const cursor = new URL(request.url).searchParams.get("cursor");
    return cursor
      ? HttpResponse.json({ items: [entry(1, "create", { changes: {} })], next_cursor: null })
      : HttpResponse.json({ items: [entry(3, "update"), entry(2, "update", { actor: null, entity_type: "retainer", entity_id: PROJECT })], next_cursor: "page2" });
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
  requests.length = 0;
  role = "owner";
  marginStatus = 200;
  drafts = [];
  vi.restoreAllMocks();
});
afterAll(() => {
  server.close();
});

test("the dashboard shows overdue money, MRR, revenue and the weakest project margins", async () => {
  await openRoute(`/orgs/${ORG}`);
  expect(await within(await screen.findByRole("region", { name: "Outstanding" })).findByText("₹11,000.00")).toBeInTheDocument();
  // Not yet due money (and the invoice with zero days overdue) is left out of "overdue".
  expect(await within(screen.getByRole("region", { name: "Overdue" })).findByText("₹10,000.00")).toBeInTheDocument();
  const overdue = screen.getByRole("region", { name: "Overdue invoices" });
  expect(await within(overdue).findByText("DSG/26-27/00001")).toBeInTheDocument();
  expect(within(overdue).queryByText("DSG/26-27/00002")).not.toBeInTheDocument();

  const mrrBox = screen.getByRole("region", { name: "Retainer MRR" });
  expect(await within(mrrBox).findByText("₹70,000.00")).toBeInTheDocument();
  expect(within(mrrBox).getByText(/1 paused/)).toBeInTheDocument();

  const rev = screen.getByRole("region", { name: "Revenue" });
  expect(await within(rev).findByText("₹11,000.00")).toBeInTheDocument();

  const marginBox = screen.getByRole("region", { name: "Project margin" });
  expect(await within(marginBox).findByText("WEB1 Website")).toBeInTheDocument();
  expect(within(marginBox).getByText("-33.33%")).toBeInTheDocument();
  expect(within(marginBox).queryByText("NEW Idle")).not.toBeInTheDocument();
});

test("the dashboard shows the running month beside the last full one, ageing, top clients and payments", async () => {
  await openRoute(`/orgs/${ORG}`);
  const month = await screen.findByRole("region", { name: "Revenue this month" });
  expect(await within(month).findByText("₹500.00")).toBeInTheDocument();
  expect(within(month).getByText("₹10,500.00")).toBeInTheDocument();
  expect(await within(screen.getByRole("region", { name: "Outstanding by age" })).findByText("₹7,500.00")).toBeInTheDocument();
  expect(await within(screen.getByRole("region", { name: "Top clients" })).findByText("100%")).toBeInTheDocument();
  const payments = screen.getByRole("region", { name: "Recent payments" });
  expect(await within(payments).findByText("₹3,000.00")).toBeInTheDocument();
  expect(within(payments).getByText(/unapplied/)).toHaveTextContent("₹500.00 unapplied");
});

test("the revenue chart can be read month by month with the arrow keys", async () => {
  await openRoute(`/orgs/${ORG}`);
  const chart = await screen.findByRole("group", { name: /Revenue chart/ });
  fireEvent.focus(chart);
  expect(within(chart).getByText("Mar 26, so far")).toBeInTheDocument();
  fireEvent.keyDown(chart, { key: "ArrowLeft" });
  expect(within(chart).getByText("Feb 26")).toBeInTheDocument();
  expect(within(chart).getByText("₹10,500.00")).toBeInTheDocument();
  fireEvent.keyDown(chart, { key: "Escape" });
  expect(within(chart).queryByText("Feb 26")).not.toBeInTheDocument();
});

test("retainer drafts are announced only when some are waiting", async () => {
  await openRoute(`/orgs/${ORG}`);
  await screen.findByText("WEB1 Website");
  expect(screen.queryByRole("link", { name: "Review drafts" })).not.toBeInTheDocument();
  cleanup();
  queryClient.clear();
  drafts = [invoice, { ...invoice, id: "99999999-9999-4999-8999-999999999999" }];
  await openRoute(`/orgs/${ORG}`);
  expect(await screen.findByText("2 retainer drafts")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Review drafts" })).toBeInTheDocument();
});

test("one failing widget shows its own error and leaves the others working", async () => {
  marginStatus = 403;
  vi.spyOn(console, "error").mockImplementation(() => undefined);
  await openRoute(`/orgs/${ORG}`);
  const marginBox = await screen.findByRole("region", { name: "Project margin" });
  expect(await within(marginBox).findByRole("alert")).toHaveTextContent("do not have permission");
  const mrrBox = screen.getByRole("region", { name: "Retainer MRR" });
  expect(await within(mrrBox).findByText("₹70,000.00")).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "Studio" })).toBeInTheDocument();
});

test("a project manager gets recent work, and no report widgets or requests", async () => {
  role = "project_manager";
  const seen: string[] = [];
  server.events.on("request:start", ({ request }) => { seen.push(new URL(request.url).pathname); });
  await openRoute(`/orgs/${ORG}`);
  expect(await screen.findByRole("heading", { name: "Studio" })).toBeInTheDocument();
  expect(screen.queryByRole("region", { name: "Overdue invoices" })).not.toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "Reports" })).not.toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "Audit log" })).not.toBeInTheDocument();
  expect(await within(screen.getByRole("region", { name: "Recent invoices" })).findByText("Draft")).toBeInTheDocument();
  expect(await within(screen.getByRole("region", { name: "Active projects" })).findByText("WEB1 Website")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "New project" })).toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "New invoice" })).not.toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "Record payment" })).not.toBeInTheDocument();
  expect(seen.some((p) => p.includes("/reports/") || p.endsWith("/payments"))).toBe(false);
});

test("the reports page lists revenue by client and month, margin with n/a for no revenue, and MRR", async () => {
  await openRoute(`/orgs/${ORG}/reports`);
  const rev = await screen.findByRole("region", { name: "Revenue by client and month" });
  expect(await within(rev).findByText("Feb 26")).toBeInTheDocument();
  expect(within(rev).getAllByText("₹10,500.00").length).toBeGreaterThan(0);
  const marginBox = screen.getByRole("region", { name: "Project margin" });
  expect(await within(marginBox).findByText("NEW Idle")).toBeInTheDocument();
  expect(within(marginBox).getByText("n/a")).toBeInTheDocument();
  expect(await within(screen.getByRole("region", { name: "Retainer MRR" })).findByText("Monthly SEO")).toBeInTheDocument();
});

test("an export is downloaded with the bearer token under the server's file name", async () => {
  const clicks: string[] = [];
  vi.spyOn(URL, "createObjectURL").mockReturnValue("blob:csv");
  const revoke = vi.spyOn(URL, "revokeObjectURL").mockImplementation(() => undefined);
  vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) { clicks.push(this.download); });
  await openRoute(`/orgs/${ORG}/reports`);
  fireEvent.click(await screen.findByRole("button", { name: "Export invoices" }));
  await waitFor(() => { expect(clicks).toEqual(["invoices-2026-04-20.csv"]); });
  expect(requests[0]?.auth).toBe("Bearer t");
  expect(revoke).toHaveBeenCalledWith("blob:csv");
});

test("the audit log loads older entries with the cursor and shows what changed", async () => {
  await openRoute(`/orgs/${ORG}/audit`);
  const list = await screen.findByRole("list", { name: "Audit log" });
  expect(within(list).getAllByText("notes: empty to Thanks")).toHaveLength(2);
  expect(within(list).getByText("by Asha Rao")).toBeInTheDocument();
  expect(within(list).getByText("by the system")).toBeInTheDocument();

  fireEvent.click(screen.getByRole("button", { name: "Load older entries" }));
  await waitFor(() => { expect(within(list).getAllByRole("listitem").filter((li) => li.tagName === "LI" && li.parentElement === list)).toHaveLength(3); });
  expect(requests.map((r) => r.query["cursor"])).toEqual([undefined, "page2"]);
  expect(screen.queryByRole("button", { name: "Load older entries" })).not.toBeInTheDocument();
});

test("filtering the audit log by record type asks the server for just that type", async () => {
  await openRoute(`/orgs/${ORG}/audit`);
  await screen.findByRole("list", { name: "Audit log" });
  fireEvent.change(screen.getByLabelText("Record type"), { target: { value: "payment" } });
  await waitFor(() => { expect(requests.some((r) => r.query["entity_type"] === "payment")).toBe(true); });
});

test("finance cannot open the audit log and is sent back to the dashboard", async () => {
  role = "finance";
  await openRoute(`/orgs/${ORG}/audit`);
  expect(await screen.findByRole("heading", { name: "Studio" })).toBeInTheDocument();
  expect(requests.filter((r) => r.path.endsWith("/audit-log"))).toHaveLength(0);
});

// The spec lists what each money action refreshes. A cached receivables report that survives an
// issue showed "nothing outstanding" right after an invoice went out, so each one is checked.
test.each([
  ["issuing an invoice", () => useIssueInvoice(ORG, INVOICE)],
  ["pausing a retainer", () => usePauseRetainer(ORG, RETAINER)],
  ["saving a project cost", () => useSaveCost(ORG, PROJECT, null)],
] as const)("%s marks the cached reports and audit log stale", async (_name, useAction) => {
  const wrapper = ({ children }: { children: ReactNode }) => <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>;
  const keys = [reportKeys.aging(ORG, undefined), reportKeys.revenue(ORG), reportKeys.margin(ORG), reportKeys.retainers(ORG), auditKeys.feed(ORG, undefined)];
  keys.forEach((k) => { queryClient.setQueryData(k, {}); });
  const { result } = renderHook(useAction as () => { mutateAsync: (v?: never) => Promise<unknown> }, { wrapper });
  await act(async () => {
    await result.current.mutateAsync(
      (_name === "saving a project cost" ? { vendor_name: "V", category: "c", amount_paise: 1, incurred_on: "2026-04-01", description: null } : undefined) as never,
    );
  });
  keys.forEach((k) => { expect(queryClient.getQueryState(k)?.isInvalidated, JSON.stringify(k)).toBe(true); });
});
