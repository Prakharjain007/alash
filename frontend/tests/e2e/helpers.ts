import zlib from "node:zlib";

import { expect, type APIRequestContext, type Page } from "@playwright/test";

/** The hidden native <select> just before a styled dropdown trigger. */
const NATIVE = "xpath=preceding-sibling::select[1]";

export const PASSWORD = "correct-horse-battery";

let counter = 0;
export function uniqueEmail(prefix: string): string {
  counter += 1;
  return `${prefix}.${Date.now()}.${counter}@example.com`;
}

type OutboxItem = { channel: string; to: string; subject: string; body: string };

/** Reads the dev-only outbox (console email/SMS) exposed by the e2e API. */
export async function lastMessageTo(
  request: APIRequestContext,
  to: string,
  body?: RegExp,
): Promise<OutboxItem> {
  let found: OutboxItem | undefined;
  await expect
    .poll(async () => {
      const items = (await (await request.get("/api/v1/dev/outbox")).json()) as OutboxItem[];
      found = items.find((m) => m.to === to && (!body || body.test(m.body)));
      return Boolean(found);
    })
    .toBe(true);
  return found!;
}

/** Sign-up finishes from the emailed link: open it in the same browser, which signs in. */
export async function openSignUpLink(page: Page, email: string) {
  await expect(page.getByRole("heading", { name: "Check your email" })).toBeVisible();
  const mail = await lastMessageTo(page.request, email, /verify-email\?signup=/);
  const url = new URL(mail.body.match(/https?:\/\/\S+verify-email\?signup=[\w-]+/)![0]);
  await page.goto(url.pathname + url.search);
}

export async function registerOwner(page: Page, opts: { name?: string; studio?: string } = {}) {
  const email = uniqueEmail("owner");
  await page.goto("/register");
  await page.getByLabel("Your name").fill(opts.name ?? "Rohit Verma");
  await page.getByLabel("Studio name").fill(opts.studio ?? "Lens & Light Studio");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
  await openSignUpLink(page, email);
  await expect(page).toHaveURL(/\/onboarding/);
  await expect(page.getByRole("heading", { name: "Add your logo" })).toBeVisible();
  await page.getByRole("button", { name: "Skip for now" }).click();
  await expect(page.getByRole("heading", { name: "Where can clients follow you?" })).toBeVisible();
  await page.getByRole("button", { name: "Skip for now" }).click();
  await expect(page.getByRole("heading", { name: "Choose your plan" })).toBeVisible();
  await page.getByRole("button", { name: "Decide later" }).click();
  await page.getByRole("button", { name: "Go to my studio" }).click();
  await expect(page).toHaveURL(/\/dashboard/);
  return email;
}

export async function addCrew(page: Page, name: string, role: string) {
  await page.goto("/crew");
  await page.getByRole("button", { name: "Add crew member" }).first().click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Name").fill(name);
  await dialog.getByLabel("Role", { exact: true }).locator(NATIVE).selectOption({ label: role });
  await dialog.getByLabel("Mobile (for WhatsApp)").fill("9800000001");
  await dialog.getByLabel("Daily rate (₹)").fill("8000");
  await dialog.getByRole("button", { name: "Add crew member" }).click();
  await expect(page.getByRole("cell", { name, exact: true })).toBeVisible();
}

export type FunctionInput = { name: string; date: string; crew?: string[]; team?: string[] };

/** Fills the New booking form, creating the client inline. Returns after the save request. */
export async function fillBooking(page: Page, client: string, functions: FunctionInput[]) {
  await page.goto("/bookings/new");
  await page.getByRole("button", { name: "New client" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Name").fill(client);
  await dialog.getByLabel("Mobile").fill("9812345678");
  await dialog.getByRole("button", { name: "Add client" }).click();
  await expect(page.getByLabel("Booking name")).toHaveValue(`${client} wedding`);
  await page.getByRole("button", { name: "Continue to functions" }).click();
  for (const [i, fn] of functions.entries()) {
    if (i > 0) await page.getByRole("button", { name: "Add function" }).click();
    await page
      .getByLabel("Function name", { exact: true })
      .nth(i)
      .locator(NATIVE)
      .selectOption({ label: fn.name });
    await page.getByLabel("Date", { exact: true }).nth(i).fill(fn.date);
    const item = page.locator("#bf-functions ol > li").nth(i);
    for (const person of fn.crew ?? []) {
      await item
        .getByRole("group", { name: "Crew" })
        .getByRole("button", { name: new RegExp(person) })
        .click();
    }
    for (const person of fn.team ?? []) {
      await item
        .getByRole("group", { name: "Team" })
        .getByRole("button", { name: new RegExp(person) })
        .click();
    }
  }
  await page.getByRole("button", { name: "Continue to payment" }).click();
  await page.getByLabel("Total (₹)").fill("250000");
  await page.getByLabel("Advance paid (₹)").fill("50000");
  await page.getByRole("button", { name: "Continue to contacts" }).click();
  await page.getByRole("button", { name: "Continue to review" }).click();
}

/** A month offset from today's month, for paging the calendar to a fixed date. */
export function monthsFromNow(isoDate: string): number {
  const now = new Date();
  const [y, m] = isoDate.split("-").map(Number);
  return (y - now.getFullYear()) * 12 + (m - 1 - now.getMonth());
}

/** A synthetic solid-colour PNG (test fixture only; never a real photo). */
export function solidPng(width: number, height: number, rgb: [number, number, number]): Buffer {
  const row = Buffer.alloc(1 + width * 3);
  for (let x = 0; x < width; x += 1) row.set(rgb, 1 + x * 3);
  const raw = Buffer.concat(Array.from({ length: height }, () => row));
  const chunk = (type: string, data: Buffer) => {
    const length = Buffer.alloc(4);
    length.writeUInt32BE(data.length);
    const body = Buffer.concat([Buffer.from(type, "ascii"), data]);
    const crc = Buffer.alloc(4);
    crc.writeUInt32BE(zlib.crc32(body));
    return Buffer.concat([length, body, crc]);
  };
  const header = Buffer.alloc(13);
  header.writeUInt32BE(width, 0);
  header.writeUInt32BE(height, 4);
  header.set([8, 2, 0, 0, 0], 8); // 8-bit RGB
  return Buffer.concat([
    Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
    chunk("IHDR", header),
    chunk("IDAT", zlib.deflateSync(raw)),
    chunk("IEND", Buffer.alloc(0)),
  ]);
}

/** Creates a one-function booking and returns its detail page URL. */
export async function createBooking(page: Page, client: string, date = "2026-12-12") {
  await fillBooking(page, client, [{ name: "Wedding", date }]);
  await page.getByRole("button", { name: "Save booking" }).click();
  await expect(page).toHaveURL(/\/bookings\/[0-9a-f-]{36}$/);
  return page.url();
}

/** Opens a tab on the booking page (Functions, Photos, Gallery, Money). */
const GALLERY_STEPS = { Access: "Gallery settings", Gallery: "Sharing", Selection: "Album selection" };

/**
 * Opens a booking tab. Gallery (sharing) and Selection are steps of the Gallery tab; Access opens the
 * Gallery settings side panel there (use `gallerySettings(page)` to reach it).
 */
export async function openBookingTab(
  page: Page,
  name: "Functions" | "Photos" | "Gallery" | "Selection" | "Access" | "Insights" | "Money",
) {
  const settings = gallerySettings(page);
  if (await settings.isVisible()) {
    await page.keyboard.press("Escape");
    await expect(settings).toBeHidden();
  }
  const step = name in GALLERY_STEPS ? GALLERY_STEPS[name as keyof typeof GALLERY_STEPS] : null;
  const tab = step ? "Gallery" : name;
  if (!step || !/tab=gallery/.test(page.url())) {
    await page
      .getByRole("navigation", { name: "Booking sections" })
      .getByRole("link", { name: tab, exact: true })
      .click();
    if (tab !== "Functions") await expect(page).toHaveURL(new RegExp(`tab=${tab.toLowerCase()}`));
  }
  if (name === "Access") {
    await page.getByRole("button", { name: "Gallery settings", exact: true }).click();
    await expect(settings).toBeVisible();
  } else if (step) {
    const header = page.getByRole("button", { name: step, exact: true });
    if ((await header.getAttribute("aria-expanded")) !== "true") await header.click();
  }
}

/** The booking gallery's settings side panel. */
export function gallerySettings(page: Page) {
  return page.getByRole("dialog", { name: "Gallery settings" });
}

/** Opens one group of the gallery settings panel (its title, e.g. "Downloads"). */
export async function openSettingsGroup(page: Page, title: string) {
  const trigger = gallerySettings(page).getByRole("button", { name: new RegExp(`^${title}`) });
  if ((await trigger.getAttribute("aria-expanded")) !== "true") await trigger.click();
}
