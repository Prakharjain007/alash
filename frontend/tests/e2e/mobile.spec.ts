import { expect, test } from "@playwright/test";

import { registerOwner } from "./helpers";

test("the studio app is usable on a phone", async ({ page }) => {
  await registerOwner(page);
  // Start from a fresh page load: after an in-app navigation the browser resumes Tab from where the last click was.
  await page.reload();
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Skip to content" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("main")).toBeFocused();

  const menuButton = page.getByRole("button", { name: "Open menu" });
  await menuButton.click();
  await expect(page.getByRole("dialog", { name: "Menu" })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(menuButton).toBeFocused();

  await menuButton.click();
  // New studios start in solo mode, which hides Crew and Team; Clients is always in the menu.
  await page.getByRole("link", { name: "Clients" }).click();
  await expect(page.getByRole("heading", { name: "Clients", level: 1 })).toBeVisible();
  await expect(page.getByRole("tab", { name: "Lost" })).toBeInViewport();
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(0);
});

test("opens the assistant as a page and confirms a change there", async ({ page }) => {
  await registerOwner(page);
  await page.getByRole("link", { name: "Studio assistant" }).click();
  await expect(page).toHaveURL(/\/assistant$/);
  await expect(page.getByRole("heading", { name: "Studio assistant", level: 1 })).toBeVisible();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Record voice question" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Attach a photo" })).toBeVisible();
  await expect(page.locator('meta[name="viewport"]')).toHaveAttribute(
    "content",
    /interactive-widget=resizes-content/,
  );

  const languages = page.getByRole("button", { name: "Language settings" });
  await expect(languages).toHaveAttribute("aria-expanded", "false");
  await languages.click();
  await expect(page.getByRole("combobox", { name: "Reply in" })).toBeVisible();
  await expect(page.getByRole("combobox", { name: "Spoken language" })).toBeVisible();
  await languages.click();
  await expect(page.getByRole("combobox", { name: "Reply in" })).toBeHidden();

  const composer = page.getByRole("textbox", { name: "Ask the studio assistant" });
  const phoneViewport = page.viewportSize()!;
  await page.setViewportSize({ width: 360, height: 420 });
  await composer.focus();
  await expect(composer).toBeInViewport();
  await expect(page.getByRole("button", { name: "Send question" })).toBeInViewport();
  await page.setViewportSize(phoneViewport);
  await composer.fill("Add a client named Priya Sharma");
  await page.getByRole("button", { name: "Send question" }).click();
  await expect(page.getByRole("heading", { name: "Review changes" })).toBeVisible();
  await page.reload();
  await page.getByRole("button", { name: "Resume review" }).click();
  await page.getByRole("button", { name: "Apply changes" }).click();
  await expect(page.getByText("The client was created.")).toBeVisible();

  await composer.fill("मेरे कितने क्लाइंट्स हैं");
  await page.getByRole("button", { name: "Send question" }).click();
  await expect(page.getByText("आपके स्टूडियो में")).toBeVisible();
  await page.reload();
  await expect(page.getByText("मेरे कितने क्लाइंट्स हैं")).toBeVisible();
  await expect(
    page.getByRole("region", { name: "Action status" }).getByText("Applied", { exact: false }),
  ).toBeVisible();
  await expect(composer).toBeInViewport();
  await page.getByRole("link", { name: "Back to dashboard" }).click();
  await expect(page).toHaveURL(/\/dashboard$/);
});
