import { expect, test } from "@playwright/test";

import { fillBooking, registerOwner } from "./helpers";

/** The hidden native <select> just before a styled dropdown trigger. */
const NATIVE = "xpath=preceding-sibling::select[1]";

test("a query gets a quotation from the maker, survives closing midway, is sent and then booked", async ({
  page,
}) => {
  await registerOwner(page, { studio: "Kesar Studio" });

  // Query stage: saving opens the Quotation tab.
  await fillBooking(page, "Nisha Kapoor", [
    { name: "Haldi", date: "2027-01-14" },
    { name: "Wedding", date: "2027-01-15" },
  ]);
  await page.getByRole("button", { name: "Payment", exact: true }).click();
  await page.getByLabel("Advance paid (₹)").fill("");
  await page.getByRole("button", { name: "Booking", exact: true }).click();
  await page.getByRole("radio", { name: /Query/ }).check();
  await page.getByRole("button", { name: "Continue to functions" }).click();
  await page.getByRole("button", { name: "Continue to payment" }).click();
  await page.getByRole("button", { name: "Continue to contacts" }).click();
  await page.getByRole("button", { name: "Continue to review" }).click();
  await page.getByRole("button", { name: "Save booking" }).click();
  await expect(page).toHaveURL(/\/bookings\/[0-9a-f-]{36}\?tab=quotation$/);

  // The maker opens in a large window, filled in from the booking.
  await page.getByRole("button", { name: "Make quotation" }).click();
  // A new studio has no letterhead yet: the first quotation asks for it; carry on without.
  await page
    .getByRole("dialog", { name: /Add your letterhead before this quotation/ })
    .getByRole("button", { name: "Not now" })
    .click();
  const maker = page.getByRole("dialog", { name: "Quotation maker" });
  await expect(maker.getByText(/14 Jan 2027/)).toBeVisible();
  await expect(maker.getByLabel("Package price (₹)")).toHaveValue("250000");

  // What's included, with counts.
  await maker.getByRole("button", { name: "Add to Haldi" }).click();
  await maker.getByLabel("Haldi item 1").locator(NATIVE).selectOption({ label: "Candid Photographer" });
  await maker.getByRole("button", { name: "More: Candid Photographer count" }).click();
  await expect(maker.getByRole("textbox", { name: "Candid Photographer count" })).toHaveValue("2");
  // Counts can be typed too.
  await maker.getByRole("textbox", { name: "Candid Photographer count" }).fill("3");
  await expect(maker.getByRole("textbox", { name: "Candid Photographer count" })).toHaveValue("3");
  await maker.getByRole("button", { name: "Add to Wedding" }).click();
  await maker
    .getByLabel("Wedding item 1")
    .locator(NATIVE)
    .selectOption({ label: "Traditional Photographer" });

  // Deliverables: add, count and reorder.
  await maker.getByRole("button", { name: "Add deliverable" }).click();
  await maker
    .getByLabel("Deliverable 1")
    .locator(NATIVE)
    .selectOption({ label: "Full program highlights (approx. 7-8 min)" });
  await maker.getByRole("button", { name: "Add deliverable" }).click();
  await maker.getByLabel("Deliverable 2").locator(NATIVE).selectOption({ label: "Instagram reels" });
  for (let i = 0; i < 3; i++)
    await maker.getByRole("button", { name: "More: Instagram reels count" }).click();
  await maker.getByRole("button", { name: "Move Instagram reels up" }).click();
  await expect(maker.getByLabel("Deliverable 1").locator(NATIVE)).toHaveValue("Instagram reels");

  // Complimentary items get their own list.
  await maker.getByRole("button", { name: "Add complimentary item" }).click();
  await maker.getByLabel("Complimentary item 1").locator(NATIVE).selectOption({ label: "Mini album" });

  // One price for the event: a 10% discount works out the rupees.
  await maker.getByLabel("Discount (%)").fill("10");
  await expect(maker.getByLabel("Discount (₹)")).toHaveValue("25000");
  await maker.getByLabel("GST", { exact: true }).locator(NATIVE).selectOption("0");

  // Add-ons: one listed as optional, one the family chose (added to the total).
  await maker.getByRole("button", { name: "Add add-on" }).click();
  await maker
    .getByLabel("Add-on 1", { exact: true })
    .locator(NATIVE)
    .selectOption({ label: "Extra album sheets" });
  await maker.getByLabel("Extra album sheets price in rupees").fill("400");
  await expect(maker.getByLabel("Extra album sheets per")).toHaveValue("per sheet");
  await expect(maker.getByRole("textbox", { name: "Extra album sheets quantity" })).toHaveValue("10");
  await maker.getByRole("button", { name: "Add add-on" }).click();
  await maker
    .getByLabel("Add-on 2", { exact: true })
    .locator(NATIVE)
    .selectOption({ label: "Pre-wedding (photos + video)" });
  await maker.getByLabel("Pre-wedding (photos + video) price in rupees").fill("25000");
  const chosen = maker.getByRole("list", { name: "Add-ons in this quotation" }).getByRole("listitem").nth(1);
  await chosen.getByRole("checkbox", { name: "Family chose it" }).click();
  // The side panel names each add-on with its price.
  await expect(maker.getByText("Optional add-ons")).toBeVisible();
  await expect(maker.getByText("10 x ₹400 per sheet")).toBeVisible();
  // ₹2,50,000 - ₹25,000 + ₹25,000 = ₹2,50,000
  await expect(maker.getByText("₹2,50,000").first()).toBeVisible();

  // Notes only print in the PDF; the payment policy and T&C come from the billing profile.
  await maker.getByRole("button", { name: "Add note" }).click();
  await maker
    .getByLabel("Note 1", { exact: true })
    .fill("Travel and stay for the team are arranged by the host");
  await expect(maker.getByLabel(/Payment term/)).toHaveCount(0);
  await expect(maker.getByRole("link", { name: "billing profile" })).toBeVisible();
  await expect(maker.getByText("Ready to send")).toBeVisible();
  await maker.getByRole("button", { name: "Save and close" }).click();
  await expect(page.getByText("Quotation draft saved")).toBeVisible();
  await expect(page.getByText("Draft, not sent")).toBeVisible();

  // Closing midway keeps the draft.
  await page.getByRole("button", { name: "Open quotation maker" }).click();
  await expect(maker.getByLabel("Discount (₹)")).toHaveValue("25000");
  await expect(maker.getByLabel("Deliverable 1").locator(NATIVE)).toHaveValue("Instagram reels");
  await maker.getByLabel("Bride").fill("Nisha");
  await maker.getByLabel("Groom").fill("Rohan");
  await page.keyboard.press("Escape");
  await expect(maker).toHaveCount(0);
  await page.getByRole("button", { name: "Open quotation maker" }).click();
  await expect(maker.getByLabel("Groom")).toHaveValue("Rohan");
  await maker.getByRole("button", { name: "Save and close" }).click();

  // Sending locks the version.
  await page.getByRole("button", { name: /^Send version \d+ to client$/ }).click();
  const share = page.getByRole("dialog");
  await expect(share.getByRole("link", { name: /WhatsApp/ })).toBeVisible();
  await share.getByRole("button", { name: "Close" }).click();
  await expect(page.getByText(/^Sent \d/).first()).toBeVisible();
  await expect(page.getByRole("button", { name: "Open quotation maker" })).toHaveCount(0);

  // The family agrees: mark booked with the advance.
  await page.getByRole("button", { name: "Mark as booked" }).click();
  const confirm = page.getByRole("dialog", { name: /Mark .* as booked/ });
  await confirm.getByLabel("Advance received (₹)").fill("50000");
  await confirm.getByLabel("Paid by").locator(NATIVE).selectOption({ label: "UPI" });
  await confirm.getByRole("button", { name: "Mark as booked" }).click();
  await expect(page.getByText("Booked. Advance of ₹50,000 recorded.")).toBeVisible();
  await expect(page.getByText("Agreed, version 1")).toBeVisible();
  await expect(
    page
      .getByRole("link", { name: "Create invoice from accepted quote" })
      .or(page.getByRole("link", { name: "View invoice" })),
  ).toBeVisible();
});
