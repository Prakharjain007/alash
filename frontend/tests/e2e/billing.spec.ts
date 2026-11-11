import { expect, test } from "@playwright/test";

import { createBooking, openBookingTab, registerOwner } from "./helpers";

test("billing is passcode-locked; owner raises a GST invoice and records a payment", async ({ page }) => {
  await registerOwner(page, { studio: "Rangoli Studio" });
  const bookingUrl = await createBooking(page, "Tara Mehta");

  // Set a billing passcode, then billing pages ask for it.
  await page.goto("/settings/billing");
  await page.getByLabel("Passcode", { exact: true }).fill("4826");
  await page.getByRole("button", { name: "Set passcode" }).click();
  await expect(page.getByText("Billing passcode saved")).toBeVisible();

  await page.reload();
  const locked = page.getByRole("heading", { name: "Billing is locked" });
  const letterheads = page.getByRole("heading", { name: "Letterheads" });
  await expect(locked.or(letterheads)).toBeVisible();
  if (await locked.isVisible()) {
    await page.getByLabel("Passcode", { exact: true }).fill("0000");
    await page.getByRole("button", { name: "Unlock billing" }).click();
    await expect(locked).toBeVisible();
    await page.getByLabel("Passcode", { exact: true }).fill("4826");
    await page.getByRole("button", { name: "Unlock billing" }).click();
  }

  // GST needs the letterhead's state.
  await page.getByRole("button", { name: "Edit" }).first().click();
  const profile = page.getByRole("dialog");
  await profile.getByLabel("State").selectOption({ label: "Maharashtra" });
  await profile.getByRole("button", { name: "Save letterhead" }).click();
  await expect(page.getByText(/Maharashtra/).first()).toBeVisible();

  await page.goto("/billing/invoices/new");

  // ₹10,000 + 18% GST (same state, so CGST + SGST) = ₹11,800.
  await page.getByLabel("Bill to").selectOption({ label: "Tara Mehta" });
  await page.getByLabel("Description").first().fill("Pre-wedding shoot");
  await page.getByLabel("Price (₹)").first().fill("10000");
  await page.getByLabel("GST rate").first().selectOption("18");
  await expect(page.getByText("₹11,800").first()).toBeVisible();
  await page.getByRole("button", { name: "Create invoice" }).click();

  await expect(page).toHaveURL(/\/billing\/invoices\/[0-9a-f-]{36}$/);
  await expect(page.getByText("₹11,800").first()).toBeVisible();
  await expect(page.getByRole("link", { name: "Download PDF" })).toBeVisible();

  await page.getByRole("button", { name: "Record payment" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Amount (₹)").fill("11800");
  await dialog.getByRole("button", { name: "Record payment" }).click();
  await expect(page.getByText(/^Paid$/).first()).toBeVisible();

  // From the booking: the invoice is filled from the booking and counts the advance already received.
  await page.goto(bookingUrl);
  await openBookingTab(page, "Money");
  await page.getByRole("link", { name: "Create invoice" }).click();
  await expect(page.getByLabel("Description").first()).toHaveValue(/Wedding photography: Tara Mehta wedding/);
  await expect(page.getByLabel("Price (₹)").first()).toHaveValue("250000");
  const received = page.getByRole("list", { name: "Payments received" });
  await expect(received.getByRole("checkbox")).toBeChecked();
  await expect(page.getByText("₹50,000").first()).toBeVisible();
  await page.getByRole("button", { name: "Create invoice" }).click();
  await expect(page).toHaveURL(/\/billing\/invoices\/[0-9a-f-]{36}$/);
  await expect(page.getByText("Part paid").first()).toBeVisible();

  // A payment recorded on the Billing page is for the client's booking, so the booking counts it.
  await page.goto("/billing");
  await page.getByRole("button", { name: "Record payment" }).first().click();
  const pay = page.getByRole("dialog");
  await pay.getByLabel("Client").selectOption({ label: "Tara Mehta" });
  await expect(pay.getByLabel("For booking")).not.toHaveValue("");
  await pay.getByLabel("Amount (₹)").fill("1000");
  await pay.getByRole("button", { name: "Record payment" }).click();
  await expect(page.getByText(/Payment recorded/)).toBeVisible();
  await page.goto(bookingUrl);
  await openBookingTab(page, "Money");
  await expect(page.getByText("₹51,000").first()).toBeVisible();

  // Locking straight away hides billing again.
  await page.goto("/billing");
  await page.getByRole("button", { name: "Lock billing now" }).click();
  await expect(page.getByRole("heading", { name: "Billing is locked" })).toBeVisible();
});
