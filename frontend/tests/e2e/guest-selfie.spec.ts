import { readFileSync } from "node:fs";

import { expect, test } from "@playwright/test";

import {
  createBooking,
  gallerySettings,
  lastMessageTo,
  openBookingTab,
  openSettingsGroup,
  registerOwner,
  solidPng,
} from "./helpers";

// Synthetic colour blocks stand in for faces (FACE_PROVIDER=mock): same colour = sure match, near colour = maybe.
const RED: [number, number, number] = [200, 40, 40];
const NEAR_RED: [number, number, number] = [150, 40, 40];
const BLUE: [number, number, number] = [40, 60, 200];

test("a guest signs in on WhatsApp, consents, is matched by selfie and can forget themselves", async ({
  page,
  browser,
}) => {
  await registerOwner(page);
  await createBooking(page, "Kavya Rao");
  const gallery = page.locator('section[aria-labelledby="gallery"]');
  const access = gallerySettings(page);
  await openBookingTab(page, "Access");
  await openSettingsGroup(page, "Guest selfie search");
  await access.getByText("Selfie photo search for guests").click();
  await expect(access.getByText("On for this event.")).toBeVisible();
  await openSettingsGroup(page, "Downloads");
  await access.getByText("Guests can download (2048 px)").click();
  await expect(access.getByRole("switch", { name: "Guests can download (2048 px)" })).toBeChecked();
  await openBookingTab(page, "Photos");
  await page.locator('section[aria-labelledby="photos"] input[id^="files-"]').setInputFiles(
    [RED, NEAR_RED, BLUE].map((rgb, i) => ({
      name: `DSC_10${i}.png`,
      mimeType: "image/png",
      buffer: solidPng(64, 48, rgb),
    })),
  );
  await expect(page.getByText("3 of 3 uploaded")).toBeVisible({ timeout: 30_000 });
  await openBookingTab(page, "Gallery");
  await expect(page.getByRole("button", { name: "Share the gallery" })).toHaveCount(0);
  await page.getByRole("button", { name: "Set a PIN", exact: true }).click();
  await access.getByLabel("Set a PIN (6 digits)").fill("864213");
  await access.getByRole("button", { name: "Save PIN" }).click();
  await expect(page.getByText("PIN saved").first()).toBeVisible();
  await openBookingTab(page, "Gallery");
  await page.getByRole("button", { name: "Share the gallery" }).click();
  await expect(gallery.getByRole("button", { name: "Stop sharing the gallery" })).toBeVisible();

  // Open the sharing panel to reach the venue poster.
  await page.getByText("Share gallery links", { exact: true }).click();
  await expect(page.getByRole("link", { name: "QR poster", exact: true })).toHaveCount(1);
  await page.getByRole("link", { name: "QR poster", exact: true }).click();
  // The poster has other large lines too; the event code is the one that is six digits.
  const eventCode = (
    await page
      .locator("article p.font-display")
      .filter({ hasText: /^\s*\d{6}\s*$/ })
      .innerText()
  ).trim();
  expect(eventCode).toMatch(/^\d{6}$/);

  const guest = await (await browser.newContext()).newPage();
  await guest.goto("/guest");
  await guest.getByLabel("Event code from the poster").fill(eventCode);
  await guest.getByRole("button", { name: "Continue" }).click();
  await expect(guest.getByText("Find your photos", { exact: true })).toBeVisible();
  await expect(guest.getByRole("heading", { name: "Kavya Rao wedding" })).toBeVisible();

  // Consent comes first (DPDP), with no sign-in; the button stays off until the box is ticked.
  await expect(guest.getByText(/deleted as soon as the search finishes/)).toBeVisible();
  await expect(guest.getByRole("button", { name: "Agree and continue" })).toBeDisabled();
  await guest.getByLabel(/I agree to/).check();
  await guest.getByRole("button", { name: "Agree and continue" }).click();
  await expect(guest.getByRole("heading", { name: "Take your selfie" })).toBeVisible();
  await expect(guest.getByRole("button", { name: "Start camera" })).toBeVisible();

  // The camera step needs a real face, so post the two selfies the way the page does after liveness passes.
  const selfie = { name: "front.png", mimeType: "image/png", buffer: solidPng(64, 64, RED) };
  const matched = await guest.request.post(`/api/v1/guest/${eventCode}/match`, {
    multipart: { selfie_front: selfie, selfie_turn: { ...selfie, name: "turn.png" }, liveness: "passed" },
  });
  expect(matched.ok()).toBe(true);
  await guest.reload();

  await expect(guest.getByRole("heading", { name: "Here are your photos" })).toBeVisible();
  await expect(guest.getByRole("heading", { name: /Your photos\s*1/ })).toBeVisible();
  await expect(guest.getByRole("heading", { name: /Maybe you\s*1/ })).toBeVisible();
  await guest.getByRole("button", { name: "This is me" }).click();
  await expect(guest.getByRole("heading", { name: /Your photos\s*2/ })).toBeVisible();
  await expect(guest.getByRole("heading", { name: /Maybe you/ })).toHaveCount(0);
  // "Find more" searches again with the guest's own photos; nothing else in this event looks like them.
  await guest.getByRole("button", { name: "Find more of my photos" }).click();
  await expect(guest.getByText("No more photos of you found.")).toBeVisible();
  await expect(guest.getByRole("heading", { name: /Your photos\s*2/ })).toBeVisible();

  // Saving everything asks the guest to sign in first; the photos found stay found.
  await guest.getByRole("button", { name: "Download all" }).click();
  const signIn = guest.getByRole("dialog");
  await signIn.getByLabel("Your name").fill("Ishaan");
  await signIn.getByLabel("WhatsApp number").fill("9876501234");
  await signIn.getByRole("button", { name: "Send code on WhatsApp" }).click();
  const message = await lastMessageTo(guest.request, "+919876501234");
  const otp = message.body.match(/\d{6}$/)![0];
  await signIn.getByLabel("Code").fill(otp);
  await signIn.getByRole("button", { name: "Continue" }).click();
  await expect(guest.getByRole("heading", { name: "Ishaan, here are your photos" })).toBeVisible();
  await expect(guest.getByRole("heading", { name: /Your photos\s*2/ })).toBeVisible();

  // Download all: the phone packs the photos it was shown into a ZIP; nothing is zipped on the server.
  const [zip] = await Promise.all([
    guest.waitForEvent("download"),
    guest.getByRole("button", { name: "Download all" }).click(),
  ]);
  expect(zip.suggestedFilename()).toBe("Kavya Rao wedding - my photos.zip");
  const bytes = readFileSync(await zip.path());
  expect(bytes.subarray(0, 2).toString()).toBe("PK");
  expect(bytes.readUInt16LE(bytes.length - 12)).toBe(2); // two photos in the archive
  await expect(guest.getByText(/Your photos are in a ZIP file/)).toBeVisible();

  await guest.getByRole("button", { name: "Send to my WhatsApp" }).click();
  await expect(guest.getByText("Sent. Check WhatsApp for your link.")).toBeVisible();

  await expect(guest.getByRole("heading", { name: "Planning a wedding or an event?" })).toBeVisible();
  await guest.getByRole("button", { name: "Enquire" }).click();
  const enquiry = guest.getByRole("dialog");
  await enquiry.getByLabel("Your name").fill("Ishaan");
  await enquiry.getByLabel("Mobile").fill("9876501234");
  await enquiry.getByLabel("Event date").fill("14/02/2027");
  await enquiry.getByLabel("Message").fill("Engagement in Indore");
  await enquiry.getByRole("button", { name: "Send enquiry" }).click();
  await expect(guest.getByText(/will get back to you/)).toBeVisible();

  guest.once("dialog", (d) => void d.accept());
  await guest.getByRole("button", { name: "Forget me" }).click();
  await expect(guest.getByText("Done. We've deleted your details for this event.")).toBeVisible();
  await expect(guest.getByRole("button", { name: "Agree and continue" })).toBeVisible();

  // The enquiry lands in the studio's Leads list.
  await page.goto("/leads");
  const lead = page.getByRole("list", { name: "Leads" }).getByRole("listitem").filter({ hasText: "Ishaan" });
  await expect(lead.getByRole("heading", { name: "Ishaan" })).toBeVisible();
  await expect(lead.getByRole("definition").filter({ hasText: "Guest selfie page" })).toBeVisible();
  await expect(lead.getByRole("definition").filter({ hasText: "14 Feb 2027" })).toBeVisible();
});
