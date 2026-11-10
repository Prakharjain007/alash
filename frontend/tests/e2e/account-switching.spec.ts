import { expect, test } from "@playwright/test";

import { lastMessageTo, registerOwner } from "./helpers";

test("someone in two studios switches between them; unverified emails can get a new link", async ({
  page,
  browser,
  request,
}) => {
  await registerOwner(page, { studio: "Marigold Weddings" });

  // An editor who already runs their own studio.
  const editor = await (await browser.newContext()).newPage();
  const editorEmail = await registerOwner(editor, { name: "Neha Iyer", studio: "Neha Edits" });

  // The unverified-email banner, and asking for a fresh link.
  const banner = editor.getByText(/Confirm your email address/);
  await expect(banner).toBeVisible();
  await editor.getByRole("button", { name: "Send a new link" }).click();
  await expect(editor.getByText("We've sent a new confirmation link.")).toBeVisible();
  await lastMessageTo(request, editorEmail);

  // With one studio there is nothing to switch.
  await expect(editor.getByLabel("Switch studio")).toHaveCount(0);

  // Marigold invites Neha as an editor; she accepts while signed in.
  await page.goto("/team");
  await page.getByRole("button", { name: "Invite member" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Email").fill(editorEmail);
  await dialog.getByLabel("Role").selectOption("editor");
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
  await expect(switcher).toHaveValue(/.+/);
  await switcher.selectOption({ label: "Neha Edits (owner)" });
  await expect(editor).toHaveURL(/\/dashboard/);
  await expect(sidebar.getByText("Neha Edits", { exact: true })).toBeVisible();
  await expect(sidebar.getByLabel("Switch studio").locator("option:checked")).toHaveText(
    "Neha Edits (owner)",
  );
});
