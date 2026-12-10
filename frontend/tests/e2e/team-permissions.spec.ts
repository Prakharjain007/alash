import { expect, test } from "@playwright/test";

import { fillBooking, lastMessageTo, openSignUpLink, PASSWORD, registerOwner, uniqueEmail } from "./helpers";

/** The hidden native <select> just before a styled dropdown trigger. */
const NATIVE = "xpath=preceding-sibling::select[1]";

test("a photographer joins by invitation and sees only their assigned work", async ({
  page,
  browser,
  request,
}) => {
  await registerOwner(page, { studio: "Shutter Stories" });

  // Owner invites a photographer.
  const photographerEmail = uniqueEmail("photographer");
  await page.goto("/team");
  await page.getByRole("button", { name: "Invite member" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Email").fill(photographerEmail);
  await dialog.getByLabel("Role").locator(NATIVE).selectOption("photographer");
  await dialog.getByRole("button", { name: "Send invitation" }).click();
  await expect(page.getByText(photographerEmail, { exact: true })).toBeVisible();

  // Photographer opens the emailed link in their own browser and creates an account.
  const message = await lastMessageTo(request, photographerEmail);
  const link = message.body.match(/https?:\/\/\S+\/invite\/[\w-]+/)![0];
  const other = await browser.newContext();
  const staff = await other.newPage();
  await staff.goto(new URL(link).pathname);
  await expect(staff.getByRole("heading", { name: "Join Shutter Stories" })).toBeVisible();
  await staff.getByRole("link", { name: "Create an account to join" }).click();
  await staff.getByLabel("Your name").fill("Pooja Rao");
  await staff.getByLabel("Email").fill(photographerEmail);
  await staff.getByLabel("Password").fill(PASSWORD);
  await staff.getByRole("button", { name: "Create account" }).click();
  await openSignUpLink(staff, photographerEmail); // the link returns to the invitation
  await staff.getByRole("button", { name: "Join Shutter Stories" }).click();
  await expect(staff).toHaveURL(/\/dashboard/);

  // Owner books two weddings; Pooja is assigned only to the second one's Wedding function.
  await fillBooking(page, "Kavya Nair", [{ name: "Wedding", date: "2027-02-01" }]);
  await page.getByRole("button", { name: "Save booking" }).click();
  await expect(page.getByRole("heading", { name: "Kavya Nair Wedding" })).toBeVisible();
  await fillBooking(page, "Sana Khan", [
    { name: "Mehendi", date: "2027-02-10" },
    { name: "Wedding", date: "2027-02-11", team: ["Pooja Rao"] },
  ]);
  await page.getByRole("button", { name: "Save booking" }).click();
  await expect(page.getByRole("heading", { name: "Sana Khan Wedding" })).toBeVisible();

  // Photographer's view: no client list, no money, only the assigned function.
  await staff.goto("/bookings");
  const nav = staff.getByRole("navigation", { name: "Main" });
  await expect(nav.getByRole("link", { name: "Clients" })).toHaveCount(0);
  // Settings shows personal data rights only; studio-wide settings are hidden.
  await staff.getByRole("link", { name: "Settings", exact: true }).click();
  await expect(staff.getByRole("heading", { name: "Settings", level: 1 })).toBeVisible();
  await expect(staff.getByRole("link", { name: /^Data and privacy/ })).toBeVisible();
  await expect(staff.getByRole("link", { name: /^Studio profile/ })).toHaveCount(0);
  await staff.goto("/bookings");
  await expect(staff.getByRole("link", { name: "Sana Khan Wedding" })).toBeVisible();
  await expect(staff.getByRole("link", { name: "Kavya Nair Wedding" })).toHaveCount(0);
  await expect(staff.getByRole("columnheader", { name: "Total" })).toHaveCount(0);
  await expect(staff.getByRole("link", { name: "New booking" })).toHaveCount(0);

  await staff.getByRole("link", { name: "Sana Khan Wedding" }).click();
  const strip = staff.getByRole("list", { name: "Functions of Sana Khan Wedding" });
  await expect(strip.getByRole("listitem")).toHaveCount(1);
  await expect(strip.getByRole("listitem")).toHaveAccessibleName(/Wedding/);
  await expect(staff.getByText("Balance")).toHaveCount(0);
  await expect(staff.getByRole("button", { name: "Edit booking" })).toHaveCount(0);

  // Going straight to a page they can't use shows the API's refusal, not data.
  await staff.goto("/clients");
  await expect(staff.getByText("Couldn't load this")).toBeVisible();
  await expect(staff.getByText("You don't have permission to do this.")).toBeVisible();

  await other.close();
});
