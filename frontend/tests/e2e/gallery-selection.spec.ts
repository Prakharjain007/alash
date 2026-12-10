import { expect, test } from "@playwright/test";

import { createBooking, gallerySettings, openBookingTab, registerOwner, solidPng } from "./helpers";

/** The hidden native <select> just before a styled dropdown trigger. */
const NATIVE = "xpath=preceding-sibling::select[1]";

test("owner uploads and shares a gallery; the couple picks photos and submits", async ({ page, browser }) => {
  await registerOwner(page);
  const bookingUrl = await createBooking(page, "Meera Joshi");

  // Upload three synthetic images into the function's folder.
  const files = (
    [
      [200, 40, 40],
      [40, 160, 60],
      [40, 60, 200],
    ] as [number, number, number][]
  ).map((rgb, i) => ({
    name: `IMG_000${i + 1}.png`,
    mimeType: "image/png",
    buffer: solidPng(64, 48, rgb),
  }));
  await openBookingTab(page, "Photos");
  await page.context().grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.getByRole("button", { name: "Copy Slate Cull connection code" }).click();
  await expect(page.getByText("Connection code copied. Paste it in Slate Cull.")).toBeVisible();
  const connection = await page.evaluate(() => navigator.clipboard.readText());
  const cullBookings = await page.request.get("/api/v1/cull/bookings?q=Meera+Joshi", {
    headers: { Authorization: `Bearer ${connection}` },
  });
  expect(cullBookings.ok()).toBeTruthy();
  expect((await cullBookings.json()).items).toEqual([
    expect.objectContaining({ client_name: "Meera Joshi" }),
  ]);
  await page.getByRole("button", { name: "Copy booking link for Slate Cull" }).click();
  await expect
    .poll(() => page.evaluate(() => navigator.clipboard.readText()))
    .toBe(new URL(`${bookingUrl}?tab=photos`, page.url()).href);
  await page.locator('section[aria-labelledby="photos"] input[id^="files-"]').setInputFiles(files);
  await expect(page.getByText("3 of 3 uploaded")).toBeVisible({ timeout: 30_000 });

  // Gallery tab: the status bar asks for a PIN first (Gallery settings opens on it), then shares.
  await openBookingTab(page, "Gallery");
  await page.getByRole("button", { name: "Set a PIN", exact: true }).click();
  const access = gallerySettings(page);
  await access.getByLabel("Set a PIN (6 digits)").fill("246813");
  await access.getByRole("button", { name: "Save PIN" }).click();
  await expect(page.getByText("PIN saved").first()).toBeVisible();
  await openBookingTab(page, "Gallery");
  const gallery = page.locator('section[aria-labelledby="gallery"]');
  await page.getByRole("button", { name: "Share the gallery" }).click();
  await expect(gallery.getByRole("button", { name: "Stop sharing the gallery" })).toBeVisible();

  // The couple's personal selection link is in their WhatsApp button in Album selection (step 2).
  await openBookingTab(page, "Selection");
  const selectionTab = page.locator('section[aria-labelledby="selection"]');
  await expect(selectionTab.getByText("0 of 1", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Picks and download", exact: true }).click();
  await expect(
    page.locator('section[aria-labelledby="picks"]').getByText("Nothing picked yet"),
  ).toBeVisible();
  const href = await selectionTab.getByRole("link", { name: "WhatsApp" }).first().getAttribute("href");
  const link = decodeURIComponent(href ?? "").match(
    /https?:\/\/[^\s]+\/g\/[A-Za-z0-9]+\?s=[A-Za-z0-9_-]+/,
  )?.[0];
  expect(link).toBeTruthy();
  const selection = new URL(link!);

  const couple = await (await browser.newContext()).newPage();
  await couple.goto(selection.pathname + selection.search);
  await expect(couple.getByRole("heading", { name: "Meera Joshi wedding" })).toBeVisible();
  await couple.getByLabel("PIN").fill("111111");
  await couple.getByRole("button", { name: "Open gallery" }).click();
  await expect(couple.getByText("That PIN isn't right.")).toBeVisible();
  await couple.getByLabel("PIN").fill("246813");
  await couple.getByRole("button", { name: "Open gallery" }).click();

  await expect(couple.getByRole("button", { name: /Open IMG_000/ })).toHaveCount(3);
  await couple
    .getByRole("button", { name: /Open IMG_000/ })
    .first()
    .click();
  const viewer = couple.getByRole("dialog", { name: "Photo 1 of 3" });
  await viewer.getByRole("button", { name: "Selected" }).click();
  await expect(viewer.getByRole("button", { name: "Selected" })).toHaveAttribute("aria-pressed", "true");
  await viewer.getByRole("button", { name: "Next photo" }).click();
  await couple
    .getByRole("dialog", { name: "Photo 2 of 3" })
    .getByRole("button", { name: "Important" })
    .click();
  await couple.getByRole("button", { name: "Close" }).click();
  await expect(couple.getByText(/^2\s*picked$/)).toBeVisible();

  // Filter to my picks, then submit.
  await couple.getByLabel("Show").locator(NATIVE).selectOption("selected");
  await expect(couple.getByRole("button", { name: /Open IMG_000/ })).toHaveCount(1);
  await couple.getByRole("button", { name: "Submit selection" }).click();
  await couple.getByRole("alertdialog").getByRole("button", { name: "Submit selection" }).click();
  await expect(couple.getByText("Thank you. The studio has your selection.")).toBeVisible();
  await expect(couple.getByRole("button", { name: "Submit selection" })).toHaveCount(0);

  // The studio sees the submission and everyone's picks together in Album selection (step 2).
  await page.reload();
  const sel = page.locator('section[aria-labelledby="selection"]');
  await expect(sel.getByText("1 of 1")).toBeVisible();
  // Everyone's picks shows counts only (no photos) and the selection as a Drive download.
  // With everyone submitted, step 4 is the one that opens.
  const picks = page.locator('section[aria-labelledby="picks"]');
  await expect(picks.getByRole("img")).toHaveCount(0);
  for (const label of ["Important", "Selected"]) {
    await expect(
      picks
        .locator("dl > div")
        .filter({ hasText: new RegExp(`^${label}`) })
        .first(),
    ).toContainText("1");
  }
  await expect(picks.getByRole("heading", { name: "Download the selection" })).toBeVisible();
  // No Google Drive is connected in tests: the copy reports that nothing is in Drive yet.
  await picks.getByRole("button", { name: "Copy to Drive" }).click();
  await expect(
    page.getByText(/aren't in Drive yet|None of these photos are in Drive yet/).first(),
  ).toBeVisible();

  // The studio sees the submitted picks and a notification.
  await page.goto(`${bookingUrl}?tab=selection`); // old link: opens Album selection
  await expect(page.getByText(/1 selected, 1 important, 0 removed\. Submitted/)).toBeVisible();
  await page
    .getByRole("button", { name: /Notifications, \d+ unread/ })
    .first()
    .click();
  await expect(
    page
      .getByRole("dialog")
      .getByText(/finished selecting/)
      .first(),
  ).toBeVisible();
});
