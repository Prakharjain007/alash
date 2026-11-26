import { expect, test } from "@playwright/test";

import { registerOwner } from "./helpers";

test("the studio app is usable on a phone", async ({ page }) => {
  await registerOwner(page);
  await page.getByRole("button", { name: "Open menu" }).click();
  // New studios start in solo mode, which hides Crew and Team; Clients is always in the menu.
  await page.getByRole("link", { name: "Clients" }).click();
  await expect(page.getByRole("heading", { name: "Clients", level: 1 })).toBeVisible();
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(0);
});
