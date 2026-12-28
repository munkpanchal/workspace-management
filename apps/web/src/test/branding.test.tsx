import { cleanup, fireEvent, screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, expect, test } from "vitest";

import { authStore } from "@/lib/auth-store";
import { queryClient } from "@/lib/query-client";

import { openRoute } from "./router";

const ORG = "11111111-1111-4111-8111-111111111111";

let role = "owner";
let logoUrl: string | null = null;
const sent: { path: string; type?: string | null; body: unknown }[] = [];

const settings = () => ({
  name: "Studio", legal_name: null, gstin: null, pan: null, state_code: "27", address: null,
  invoice_prefix: "DSG", default_payment_terms_days: 30, default_gst_rate_bps: 1800, default_sac: "998314",
  bank_details: null, invoice_footer: null, brand_color: "#F6D246", website: null, contact_phone: null,
  contact_email: null, signatory_name: null, logo_url: logoUrl,
});

const server = setupServer(
  http.post("*/api/v1/auth/refresh", () => HttpResponse.json({ access_token: "t", token_type: "bearer", expires_in: 900 })),
  http.get("*/api/v1/me", () =>
    HttpResponse.json({
      user: { id: "u1", email: "me@example.com", full_name: "Me" },
      memberships: [{ org_id: ORG, org_name: "Studio", org_slug: "studio", role, status: "active", org_suspended: false }],
    }),
  ),
  http.get(`*/api/v1/orgs/${ORG}/settings`, () => HttpResponse.json(settings())),
  http.put(`*/api/v1/orgs/${ORG}/settings`, async ({ request }) => {
    sent.push({ path: "save", body: await request.json() });
    return HttpResponse.json(settings());
  }),
  http.put(`*/api/v1/orgs/${ORG}/settings/logo`, async ({ request }) => {
    sent.push({ path: "logo", type: request.headers.get("content-type"), body: (await request.arrayBuffer()).byteLength });
    logoUrl = "http://files.test/logo.png";
    return HttpResponse.json(settings());
  }),
  http.post(`*/api/v1/orgs/${ORG}/settings/invoice-preview`, async ({ request }) => {
    sent.push({ path: "preview", body: await request.json() });
    return new HttpResponse(new Uint8Array([0x25, 0x50, 0x44, 0x46]), { headers: { "Content-Type": "application/pdf" } });
  }),
  http.delete(`*/api/v1/orgs/${ORG}/settings/logo`, () => {
    sent.push({ path: "remove", body: null });
    logoUrl = null;
    return HttpResponse.json(settings());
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
  logoUrl = null;
});
afterAll(() => {
  server.close();
});

test("uploading a logo sends the raw image with its own content type and shows the preview", async () => {
  await openRoute(`/orgs/${ORG}/settings`);
  const input = await screen.findByLabelText("Logo file");
  const file = new File([new Uint8Array([1, 2, 3, 4])], "logo.png", { type: "image/png" });
  fireEvent.change(input, { target: { files: [file] } });
  await waitFor(() => { expect(sent.filter((s) => s.path === "logo")).toHaveLength(1); });
  expect(sent.find((s) => s.path === "logo")).toMatchObject({ type: "image/png", body: 4 });
  expect(await screen.findByAltText("Current logo")).toHaveAttribute("src", "http://files.test/logo.png");
  expect(await screen.findByRole("button", { name: "Remove" })).toBeInTheDocument();
});

test("a file of the wrong type or size is refused before anything is sent", async () => {
  await openRoute(`/orgs/${ORG}/settings`);
  const input = await screen.findByLabelText("Logo file");
  fireEvent.change(input, { target: { files: [new File(["<svg/>"], "logo.svg", { type: "image/svg+xml" })] } });
  fireEvent.change(input, { target: { files: [new File([new Uint8Array(600 * 1024)], "big.png", { type: "image/png" })] } });
  await new Promise((r) => setTimeout(r, 50));
  expect(sent).toHaveLength(0);
});

test("brand colour is validated and saved with the other fields", async () => {
  await openRoute(`/orgs/${ORG}/settings`);
  const colour = await screen.findByLabelText("Brand colour");
  fireEvent.change(colour, { target: { value: "yellow" } });
  fireEvent.click(screen.getByRole("button", { name: "Save settings" }));
  expect(await screen.findByText("Use a hex colour such as #F6D246")).toBeInTheDocument();
  expect(sent).toHaveLength(0);
  fireEvent.change(colour, { target: { value: "#1e3a8a" } });
  fireEvent.change(screen.getByLabelText("Authorized signatory"), { target: { value: "Mayank Panchal" } });
  fireEvent.click(screen.getByRole("button", { name: "Save settings" }));
  await waitFor(() => { expect(sent.filter((s) => s.path === "save")).toHaveLength(1); });
  expect(sent.find((s) => s.path === "save")?.body).toMatchObject({ brand_color: "#1e3a8a", signatory_name: "Mayank Panchal", website: null });
});

test("a viewer sees the branding but cannot change the logo", async () => {
  role = "viewer";
  logoUrl = "http://files.test/logo.png";
  await openRoute(`/orgs/${ORG}/settings`);
  expect(await screen.findByAltText("Current logo")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Replace" })).toBeNull();
  expect(screen.queryByRole("button", { name: "Remove" })).toBeNull();
});

test("previewing sends the unsaved form values and shows the PDF without saving", async () => {
  URL.createObjectURL = () => "blob:preview";
  URL.revokeObjectURL = () => undefined;
  await openRoute(`/orgs/${ORG}/settings`);
  fireEvent.change(await screen.findByLabelText("Brand colour"), { target: { value: "#1e3a8a" } });
  fireEvent.click(screen.getByRole("button", { name: "Preview invoice" }));
  expect(await screen.findByTitle("Invoice preview")).toHaveAttribute("src", "blob:preview");
  expect(sent.filter((s) => s.path === "preview")).toHaveLength(1);
  expect(sent.find((s) => s.path === "preview")?.body).toMatchObject({ brand_color: "#1e3a8a", name: "Studio" });
  expect(sent.some((s) => s.path === "save")).toBe(false);
});

test("an invalid form blocks the preview and no request is made", async () => {
  await openRoute(`/orgs/${ORG}/settings`);
  fireEvent.change(await screen.findByLabelText("Brand colour"), { target: { value: "yellow" } });
  fireEvent.click(screen.getByRole("button", { name: "Preview invoice" }));
  expect(await screen.findByText("Use a hex colour such as #F6D246")).toBeInTheDocument();
  expect(sent).toHaveLength(0);
});

test("a viewer does not get the preview button", async () => {
  role = "viewer";
  await openRoute(`/orgs/${ORG}/settings`);
  await screen.findByLabelText("Logo file");
  expect(screen.queryByRole("button", { name: "Preview invoice" })).toBeNull();
});
