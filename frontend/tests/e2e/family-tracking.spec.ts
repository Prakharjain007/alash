import { expect, test } from "@playwright/test";

import { createBooking, openBookingTab, registerOwner } from "./helpers";

test("a payment plan shows on the family's link; their \"I've paid\" becomes a payment once approved", async ({
  page,
  browser,
}) => {
  await registerOwner(page, { studio: "Neem Studio" });
  const bookingUrl = await createBooking(page, "Kavya Rao", "2027-02-20");

  // The studio splits the total into instalments (the starter plan: 30% / 50% / the rest).
  await openBookingTab(page, "Money");
  await page.getByRole("button", { name: "Set up a plan" }).click();
  await expect(page.getByLabel("Instalment 1 name")).toHaveValue("Advance");
  await page.getByRole("button", { name: "Save plan" }).click();
  await expect(page.getByText("Payment plan saved")).toBeVisible();
  await expect(page.getByText("Before the wedding")).toBeVisible();

  // The booking link is the family's tracking page.
  await page.getByRole("button", { name: "Share link" }).click();
  const link = await page.getByRole("textbox", { name: "Share link" }).inputValue();
  await page.keyboard.press("Escape");

  const family = await (await browser.newContext()).newPage();
  await family.goto(link);
  await expect(family.getByText("Booking confirmed")).toBeVisible();
  await expect(family.getByRole("list", { name: "Payment plan" }).getByText("Advance")).toBeVisible();

  await family.getByRole("button", { name: "I've paid" }).click();
  await family.getByLabel("Your name").fill("Kavya Rao");
  await family.getByLabel("Amount paid").fill("25000");
  await family.getByLabel("Transaction reference (UTR)").fill("UTR778899");
  await family.getByRole("button", { name: "Send to the studio" }).click();
  await expect(family.getByText("Waiting for the studio")).toBeVisible();

  // The studio checks it and approves it: a payment with a receipt.
  await page.goto(bookingUrl);
  await openBookingTab(page, "Money");
  await expect(page.getByRole("heading", { name: "Reported by the family" })).toBeVisible();
  await expect(page.getByText(/UTR778899/)).toBeVisible();
  await page.getByRole("button", { name: "Approve", exact: true }).click();
  await page.getByRole("button", { name: "Approve and record" }).click();
  await expect(page.getByText("Payment recorded, with its receipt.")).toBeVisible();
  // ₹50,000 advance at booking + ₹25,000 reported = ₹75,000, which fills the Advance instalment.
  await expect(page.getByText("₹75,000").first()).toBeVisible();

  await family.reload();
  await expect(family.getByText("Confirmed", { exact: true })).toBeVisible();

  // Invoices can use a template; the design page says only new invoices change.
  await page.goto("/settings/billing");
  await expect(page.getByText(/Invoices already issued keep the look they went out with/)).toBeVisible();
  await page.getByText("Monsoon", { exact: true }).click();
  await expect(page.getByRole("button", { name: "Use the classic invoice instead" })).toBeVisible();
  await page.getByRole("button", { name: "Save invoice design" }).click();
  await expect(page.getByText("Invoice design saved")).toBeVisible();
});
