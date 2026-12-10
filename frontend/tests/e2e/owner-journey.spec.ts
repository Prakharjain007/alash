import { expect, test } from "@playwright/test";

import { addCrew, fillBooking, monthsFromNow, registerOwner } from "./helpers";

/** The hidden native <select> just before a styled dropdown trigger. */
const NATIVE = "xpath=preceding-sibling::select[1]";

test("studio owner signs up, books a wedding and is warned about a double-booking", async ({ page }) => {
  await registerOwner(page);
  // Sign-in lands on the studio Dashboard; the day's work lives on Today.
  await expect(page.getByRole("heading", { name: "Dashboard", level: 1 })).toBeVisible();
  await expect(page.getByText("Nothing booked in the next 45 days.")).toBeVisible();
  await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Today" }).click();
  await expect(page).toHaveURL(/\/today$/);
  await expect(page.getByRole("heading", { name: "Today", level: 1 })).toBeVisible();
  await expect(page.getByText("Nothing scheduled yet")).toBeVisible();

  await addCrew(page, "Aman Candid", "Candid photographer");

  // First wedding: two functions, crew on the Haldi, one contact.
  await fillBooking(page, "Priya Sharma", [
    { name: "Haldi", date: "2026-12-10", crew: ["Aman Candid"] },
    { name: "Wedding", date: "2026-12-12" },
  ]);
  // fillBooking stops on Review; contacts are their own step.
  await page.getByRole("button", { name: "Edit day-of contacts" }).click();
  await page.getByRole("button", { name: "Add contact" }).click();
  await page.locator("#poc-0-name").fill("Rahul Sharma");
  await page.locator("#poc-0-phone").fill("9811111111");
  await page.locator("#poc-0-relation").locator(NATIVE).selectOption({ label: "Bride's brother" });
  await page.getByRole("button", { name: "Continue to review" }).click();
  await page.getByRole("button", { name: "Save booking" }).click();

  await expect(page).toHaveURL(/\/bookings\/[0-9a-f-]{36}$/);
  await expect(page.getByRole("heading", { name: "Priya Sharma Wedding" })).toBeVisible();
  await expect(
    page.getByRole("list", { name: "Functions of Priya Sharma Wedding" }).getByRole("listitem"),
  ).toHaveCount(2);
  await expect(page.getByText("₹2,00,000")).toBeVisible(); // balance
  await expect(page.getByText("Rahul Sharma")).toBeVisible();
  await expect(
    page.getByRole("link", { name: /Send Haldi details to Aman Candid on WhatsApp/ }),
  ).toHaveAttribute("href", /^https:\/\/wa\.me\/919800000001\?text=/);

  // Second wedding books Aman on the Haldi date: a live warning, then a confirm step.
  await fillBooking(page, "Anita Verma", [{ name: "Sangeet", date: "2026-12-10", crew: ["Aman Candid"] }]);
  await expect(page.getByRole("region", { name: "Booking review" }).getByText("Double-booked")).toBeVisible();
  await expect(
    page
      .getByRole("region", { name: "Booking review" })
      .getByText(/Aman Candid is already booked for Priya Sharma Wedding \(Haldi\)/),
  ).toBeVisible();
  await page.getByRole("button", { name: "Save booking" }).click();
  const confirm = page.getByRole("alertdialog");
  await expect(confirm.getByText("This booking overlaps other work")).toBeVisible();
  await confirm.getByRole("button", { name: "Save anyway" }).click();
  await expect(page.getByRole("heading", { name: "Anita Verma Wedding" })).toBeVisible();

  // Both appear in the list and on the calendar.
  await page.getByRole("link", { name: "Bookings", exact: true }).first().click();
  await expect(page.getByRole("link", { name: "Priya Sharma Wedding" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Anita Verma Wedding" })).toBeVisible();

  await page.goto("/calendar");
  for (let i = 0; i < monthsFromNow("2026-12-01"); i += 1) {
    await page.getByRole("button", { name: "Next month" }).click();
  }
  await expect(page.getByText("December 2026")).toBeVisible();
  await expect(page.getByRole("button", { name: "Haldi: Priya Sharma Wedding" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Sangeet: Anita Verma Wedding" })).toBeVisible();
});

test("owner edits a function, adds crew from the picker and cancels a booking", async ({ page }) => {
  await registerOwner(page);
  await addCrew(page, "Faiz Drone", "Drone operator");
  await addCrew(page, "Kabir Video", "Cinematographer");
  await fillBooking(page, "Meera Iyer", [
    { name: "Engagement", date: "2027-01-15" },
    { name: "Wedding", date: "2027-01-17" },
  ]);
  await page.getByRole("button", { name: "Save booking" }).click();
  await expect(page.getByRole("heading", { name: "Meera Iyer wedding" })).toBeVisible();

  await page.getByRole("button", { name: "Actions for Engagement" }).click();
  await page.getByRole("menuitem", { name: "Edit" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Venue").fill("Leela Palace");
  await dialog.getByRole("button", { name: "Save changes" }).click();
  await expect(page.getByText("Leela Palace").first()).toBeVisible();

  // Add crew to the Wedding from the multi-select picker.
  await page.getByRole("button", { name: "Add crew to Wedding" }).click();
  const picker = page.getByRole("dialog");
  await picker.getByRole("checkbox", { name: /Faiz Drone/ }).check();
  await picker.getByRole("checkbox", { name: /Kabir Video/ }).check();
  await expect(picker.getByText(/2 selected/)).toBeVisible();
  await picker.getByRole("button", { name: "Save crew" }).click();
  await expect(
    page.getByRole("link", { name: "Send Wedding details to Faiz Drone on WhatsApp" }),
  ).toBeVisible();
  await expect(
    page.getByRole("link", { name: "Send Wedding details to Kabir Video on WhatsApp" }),
  ).toBeVisible();

  await page.getByRole("button", { name: "Cancel booking" }).click();
  await page.getByRole("alertdialog").getByRole("button", { name: "Cancel booking" }).click();
  await expect(page.getByText("Cancelled", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Reopen booking" })).toBeVisible();
});
