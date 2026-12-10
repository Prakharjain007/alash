import { expect, test } from "@playwright/test";

import { registerOwner } from "./helpers";

/** The hidden native <select> just before a styled dropdown trigger. */
const NATIVE = "xpath=preceding-sibling::select[1]";

test("booking wizard validates on blur and copies editable family contacts", async ({ page }) => {
  await registerOwner(page);
  await page.goto("/bookings/new");
  await expect(page.getByRole("button", { name: "Booking", exact: true })).toHaveAttribute(
    "aria-current",
    "step",
  );
  await page
    .getByRole("navigation", { name: "Booking steps" })
    .getByRole("button", { name: "Payment", exact: true })
    .click();
  await expect(page.getByText("Choose a client", { exact: true }).last()).toBeVisible();
  await expect(
    page.locator('[data-sonner-toaster][data-y-position="top"][data-x-position="right"]'),
  ).toContainText("Check the highlighted fields");
  await page.getByRole("button", { name: "New client" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.locator("#client-name").fill("Mira Sharma");
  await dialog.locator("#client-phone").fill("123");
  await dialog.locator("#client-email").fill("bad-email");
  await expect(dialog.getByText("Enter a 10-digit mobile number")).toBeVisible();
  await dialog.locator("#client-phone").fill("9812345678");
  await expect(dialog.getByText("Enter a valid email address")).toBeVisible();
  await expect(dialog.getByText("Enter a 10-digit mobile number")).toHaveCount(0);
  await dialog.locator("#client-email").fill("mira@example.com");
  for (const [index, name] of ["Ravi Sharma", "Isha Sharma"].entries()) {
    await dialog.getByRole("button", { name: "Add family contact" }).click();
    await dialog.locator(`#cc-${index}-name`).fill(name);
    await dialog.locator(`#cc-${index}-phone`).fill(`981234567${index}`);
  }
  await dialog.getByRole("button", { name: "Add client", exact: true }).click();
  await expect(page.getByLabel("Booking name")).toHaveValue("Mira Sharma wedding");
  await page.getByRole("button", { name: "Continue to functions" }).click();
  await expect(page.getByRole("heading", { name: "Dates, venues and crew" })).toBeFocused();
  await page.getByLabel("Function name", { exact: true }).locator(NATIVE).selectOption({ label: "Wedding" });
  await page.locator("#fn-0-date").fill("letters");
  await expect(page.locator("#fn-0-date")).toHaveValue("");
  await page.locator("#fn-0-date").fill("31/02/2030");
  await page.getByRole("button", { name: "Continue to payment" }).click();
  await expect(page.getByRole("heading", { name: "Dates, venues and crew" })).toBeVisible();
  await page.locator("#fn-0-date").fill("08/12/2030");
  await page.getByText("Date is tentative", { exact: true }).click();
  await expect(page.getByRole("checkbox", { name: "Date is tentative" })).toBeChecked();
  await page.locator("#fn-0-start").fill("10:15 am");
  await page.getByRole("button", { name: "Add function" }).click();
  await page
    .getByLabel("Function name", { exact: true })
    .nth(1)
    .locator(NATIVE)
    .selectOption({ label: "Haldi" });
  await page.locator("#fn-1-date").fill("08/12/2030");
  await page.locator("#fn-1-start").fill("10:15 am");
  await expect(page.getByText(/Schedule overlap with/)).toHaveCount(2);
  await page.locator("#fn-1-start").fill("11:15 am");
  await expect(page.getByText(/Schedule overlap with/)).toHaveCount(0);
  await page.locator("#fn-0-start").fill("11:15 am");
  await expect(page.getByText(/Schedule overlap with/)).toHaveCount(2);
  await page.locator("#fn-0-venue").fill("Garden Hall");
  await page.getByRole("button", { name: "Continue to payment" }).click();
  await page.getByLabel("Total (₹)").fill("₹25,000.50abc");
  await expect(page.getByLabel("Total (₹)")).toHaveValue("25,000.50");
  await page.getByLabel("Advance paid (₹)").fill("₹1000abc");
  await expect(page.getByLabel("Advance paid (₹)")).toHaveValue("1000");
  await page.getByRole("button", { name: "Continue to contacts" }).click();
  await expect(page.locator("#poc-0-name")).toHaveValue("Ravi Sharma");
  await expect(page.locator("#poc-1-name")).toHaveValue("Isha Sharma");
  await page.locator("#poc-0-name").fill("Ravi Kumar");
  await page.getByRole("button", { name: "Remove contact 2" }).click();
  await page.getByRole("button", { name: "Back", exact: true }).click();
  await page.getByRole("button", { name: "Continue to contacts" }).click();
  await expect(page.locator("#poc-0-name")).toHaveValue("Ravi Kumar");
  await expect(page.locator("#poc-1-name")).toHaveCount(0);
  await page.getByRole("button", { name: "Continue to review" }).click();
  const review = page.getByRole("region", { name: "Booking review" });
  await expect(review.getByText("Garden Hall")).toBeVisible();
  await expect(review.getByText("Ravi Kumar")).toBeVisible();
  await expect(review.getByText("₹25,000.50")).toBeVisible();
  await page.getByRole("button", { name: "Save booking" }).click();
  await expect(page).toHaveURL(/\/bookings\/[0-9a-f-]{36}$/);
  await expect(page.getByText("Garden Hall", { exact: true }).first()).toBeVisible();
  await expect(page.getByText("Not set", { exact: true })).toBeVisible();
  const tabs = page.getByRole("navigation", { name: "Booking sections" });
  const strip = page.getByRole("list", { name: "Functions of Mira Sharma Wedding" });
  const [tabsBox, stripBox] = await Promise.all([tabs.boundingBox(), strip.boundingBox()]);
  // The function strip lives in the booking header, above the section tabs (2026-12-11).
  expect(stripBox!.y).toBeLessThan(tabsBox!.y);
});
