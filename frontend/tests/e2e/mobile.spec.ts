import { expect, test } from "@playwright/test";

import { registerOwner } from "./helpers";

test("the studio app is usable on a phone", async ({ page }) => {
  await registerOwner(page);
  await page.getByRole("button", { name: "Open menu" }).click();
  await page.getByRole("link", { name: "Crew" }).click();
  await expect(page.getByRole("heading", { name: "Crew" })).toBeVisible();
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(0);
});
