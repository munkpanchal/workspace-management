import { randomUUID } from "node:crypto";
import { readFile } from "node:fs/promises";

import { expect, test, type Page } from "@playwright/test";

// One flow, start to finish: sign up, set up the books, bill a client, take a payment with TDS
// withheld, and see the receivable clear. Every figure is worked out by hand in a comment.

/** Radix selects are not native, so open the trigger by its label and click the option. */
async function choose(page: Page, label: string, option: string) {
  await page.getByLabel(label, { exact: true }).click();
  await page.getByRole("option", { name: option }).click();
}

const nav = (page: Page, name: string) => page.getByRole("navigation", { name: "Main" }).getByRole("link", { name, exact: true }).click();

test("sign up, bill a client, record a payment with TDS and see the invoice settled", async ({ page }) => {
  // A fresh account per run, so reruns never collide. Nothing here is a real credential.
  const email = `e2e-${randomUUID().slice(0, 8)}@example.com`;
  const password = `Pw-${randomUUID()}`;

  await page.goto("/signup");
  await page.getByLabel("Your name").fill("Asha Rao");
  await page.getByLabel("Organization name").fill("Pixel Studio");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Create organization" }).click();
  // Sign-up lands on the organization picker.
  await page.getByRole("link", { name: /Pixel Studio/ }).click();
  await expect(page.getByRole("heading", { name: "Pixel Studio" })).toBeVisible();

  // Settings: an invoice prefix and the home state are needed before anything can be issued.
  await nav(page, "Settings");
  await page.getByLabel("State code").fill("27");
  await page.getByLabel("Number prefix").fill("PX");
  await page.getByRole("button", { name: "Save settings" }).click();
  await expect(page.getByRole("button", { name: "Save settings" })).toBeEnabled();

  // A client in another state, so GST is charged as IGST. Its default TDS rate is 10%.
  await nav(page, "Clients");
  await page.getByRole("link", { name: "Add client" }).first().click();
  await page.getByLabel("Client name").fill("Acme Pvt Ltd");
  await page.getByLabel("State code").fill("29");
  await page.getByLabel("TDS section").fill("194J");
  await page.getByLabel("TDS rate (%)").fill("10");
  await page.getByRole("button", { name: "Add client" }).click();
  await expect(page.getByRole("heading", { name: "Acme Pvt Ltd" })).toBeVisible();

  await nav(page, "Projects");
  await page.getByRole("link", { name: "Add project" }).first().click();
  await choose(page, "Client", "Acme Pvt Ltd");
  await page.getByLabel("Code").fill("WEB1");
  await page.getByLabel("Project name").fill("Website");
  await page.getByRole("button", { name: "Add project" }).click();
  await expect(page.getByRole("heading", { name: /Website/ })).toBeVisible();

  await nav(page, "Retainers");
  await page.getByRole("link", { name: "New retainer" }).first().click();
  await choose(page, "Client", "Acme Pvt Ltd");
  await page.getByLabel("Title (printed on each invoice)").fill("Monthly SEO");
  await page.getByLabel("Monthly amount, before GST").fill("50000");
  await page.getByRole("button", { name: "Create retainer" }).click();
  await expect(page.getByRole("heading", { name: "Monthly SEO" })).toBeVisible();

  // Invoice: 1 x 1,00,000.00 taxable + 18% IGST 18,000.00 = 1,18,000.00.
  await nav(page, "Invoices");
  await page.getByRole("link", { name: "New invoice" }).first().click();
  await choose(page, "Client", "Acme Pvt Ltd");
  await page.getByRole("button", { name: "Add line" }).click();
  await page.getByLabel("Description").fill("Website design");
  await choose(page, "Project", "WEB1 Website");
  await page.getByLabel("Quantity").fill("1");
  await page.getByLabel("Unit price").fill("100000");
  await page.getByRole("button", { name: "Save draft" }).click();
  // The editor's own preview also shows the total, so wait for the saved draft's Issue button.
  await page.getByRole("button", { name: "Issue", exact: true }).click();
  await page.getByRole("button", { name: "Issue invoice" }).click();
  await expect(page.getByText(/PX\/\d{2}-\d{2}\/00001/).first()).toBeVisible();
  await expect(page.getByText("₹1,18,000.00").first()).toBeVisible();
  const invoiceUrl = page.url();

  // Before the payment the whole amount is outstanding.
  await nav(page, "Receivables");
  const owed = page.getByRole("region", { name: "Acme Pvt Ltd invoices" });
  await expect(owed.getByText("₹1,18,000.00")).toBeVisible();

  // Payment: the client withholds 10% TDS on the taxable value (10,000.00) and pays the rest
  // in cash (1,18,000.00 - 10,000.00 = 1,08,000.00). Both settle the invoice.
  await nav(page, "Payments");
  await page.getByRole("link", { name: "Record payment" }).first().click();
  await choose(page, "Client", "Acme Pvt Ltd");
  await page.getByLabel("Amount received").fill("108000");
  await page.getByLabel(/^Cash for PX/).fill("108000");
  await page.getByLabel(/^TDS for PX/).fill("10000");
  await page.getByRole("button", { name: "Record payment" }).click();
  await expect(page.getByText("₹1,08,000.00").first()).toBeVisible();

  await nav(page, "Receivables");
  await expect(page.getByText("Nothing outstanding")).toBeVisible();
  await page.goto(invoiceUrl);
  await expect(page.getByText("paid", { exact: true })).toBeVisible();
  await expect(page.getByText("Outstanding").locator("..").getByText("₹0.00")).toBeVisible();

  // Reports: revenue is the taxable value, GST is never counted.
  await nav(page, "Reports");
  const revenue = page.getByRole("region", { name: "Revenue by client and month" });
  await expect(revenue.getByText("₹1,00,000.00").first()).toBeVisible();
  const margin = page.getByRole("region", { name: "Project margin" });
  await expect(margin.getByText("WEB1 Website")).toBeVisible();
  await expect(page.getByRole("region", { name: "Retainer MRR" }).getByText("₹50,000.00").first()).toBeVisible();

  // The CSV streams through Nginx, comes with a BOM and holds this organization's client.
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export clients" }).click();
  const file = await download;
  expect(file.suggestedFilename()).toMatch(/^clients-\d{4}-\d{2}-\d{2}\.csv$/);
  const bytes = await readFile(await file.path());
  expect([...bytes.subarray(0, 3)]).toEqual([0xef, 0xbb, 0xbf]);
  expect(bytes.toString("utf8")).toContain("Acme Pvt Ltd");

  // The audit log recorded the money changes, newest first.
  await nav(page, "Audit log");
  const log = page.getByRole("list", { name: "Audit log" });
  await expect(log.getByText("payment", { exact: true }).first()).toBeVisible();
  await expect(log.getByText("invoice", { exact: true }).first()).toBeVisible();
});
