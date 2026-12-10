import { expect, test } from "@playwright/test";

import { lastMessageTo, registerOwner } from "./helpers";

/** The hidden native <select> just before a styled dropdown trigger. */
const NATIVE = "xpath=preceding-sibling::select[1]";

test("someone in two studios switches between them", async ({ page, browser, request }) => {
  await registerOwner(page, { studio: "Marigold Weddings" });

  // An editor who already runs their own studio.
  const editor = await (await browser.newContext()).newPage();
  const editorEmail = await registerOwner(editor, { name: "Neha Iyer", studio: "Neha Edits" });

  // Signing up through the emailed link confirmed the address: no "confirm your email" banner.
  await expect(editor.getByText(/Confirm your email address/)).toHaveCount(0);

  // With one studio there is nothing to switch.
  await expect(editor.getByLabel("Switch studio")).toHaveCount(0);

  // Marigold invites Neha as an editor; she accepts while signed in.
  await page.goto("/team");
  await page.getByRole("button", { name: "Invite member" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Email").fill(editorEmail);
  await dialog.getByLabel("Role").locator(NATIVE).selectOption("editor");
  await dialog.getByRole("button", { name: "Send invitation" }).click();
  await expect(page.getByText(editorEmail, { exact: true })).toBeVisible();
  const invite = await lastMessageTo(request, editorEmail, /\/invite\//);
  const link = invite.body.match(/https?:\/\/\S+\/invite\/[\w-]+/)![0];
  await editor.goto(new URL(link).pathname);
  await editor.getByRole("button", { name: "Join Marigold Weddings" }).click();
  await expect(editor).toHaveURL(/\/dashboard/);

  // Now in Marigold, with a way back to her own studio.
  const sidebar = editor.locator("aside");
  await expect(sidebar.getByText("Marigold Weddings", { exact: true })).toBeVisible();
  const switcher = sidebar.getByLabel("Switch studio");
  await expect(switcher.locator(NATIVE)).toHaveValue(/.+/);
  await switcher.locator(NATIVE).selectOption({ label: "Neha Edits (owner)" });
  await expect(editor).toHaveURL(/\/dashboard/);
  await expect(sidebar.getByText("Neha Edits", { exact: true })).toBeVisible();
  await expect(sidebar.getByLabel("Switch studio").locator(NATIVE).locator("option:checked")).toHaveText(
    "Neha Edits (owner)",
  );
});
