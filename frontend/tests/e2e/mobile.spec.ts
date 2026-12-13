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
  await expect(page.getByRole("button", { name: "Add attachment" })).toBeVisible();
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
  await page.getByRole("button", { name: "History" }).click();
  await page.getByRole("menuitem", { name: "Find in chat" }).click();
  await page.getByRole("searchbox", { name: "Search chat messages" }).fill("Priya Sharma");
  await page
    .getByRole("list", { name: "Matching messages" })
    .getByRole("button", { name: /You.*Priya Sharma/ })
    .click();
  await expect(
    page.locator("[data-message-index]").filter({ hasText: "Add a client named Priya Sharma" }),
  ).toBeFocused();
  await page.getByRole("button", { name: "Close chat search" }).click();
  await page.getByRole("link", { name: "Back to dashboard" }).click();
  await expect(page).toHaveURL(/\/dashboard$/);
});
test("opens page context and resumes a named chat on mobile", async ({ page }) => {
  await registerOwner(page);
  await expect(page.getByRole("link", { name: "Ask Slate" })).toHaveAttribute(
    "href",
    "/assistant?from=dashboard",
  );
  await page.keyboard.press("Alt+Shift+A");
  await expect(page).toHaveURL(/\/assistant\?from=dashboard$/);
  const composer = page.getByRole("textbox", { name: "Ask the studio assistant" });
  await expect(composer).toHaveValue("Show pending deliverables");
  await page.keyboard.press("Alt+Shift+A");
  await expect(composer).toBeFocused();

  async function chats() {
    await page.getByRole("button", { name: "History" }).click();
    await page.getByRole("menuitem", { name: "Chats" }).click();
  }

  await chats();
  await page.getByRole("button", { name: "New chat", exact: true }).click();
  await expect(composer).toHaveValue("");
  await composer.fill("How many clients do I have?");
  await page.getByRole("button", { name: "Send question" }).click();
  await page.getByRole("button", { name: "Helpful reply", exact: true }).click();
  await expect(page.getByRole("button", { name: "Helpful reply", exact: true })).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  await chats();
  await page.getByRole("button", { name: "Manage New chat" }).click();
  await page.getByRole("menuitem", { name: "Rename" }).click();
  await page.getByRole("textbox", { name: "Chat title" }).fill("Studio checks");
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(page.getByRole("button", { name: "Studio checks", exact: true })).toBeVisible();

  await page.reload();
  await chats();
  await page.getByRole("searchbox", { name: "Search chat titles" }).fill("studio checks");
  await page.getByRole("button", { name: "Studio checks", exact: true }).click();
  await expect(page.getByText("How many clients do I have?", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Helpful reply", exact: true })).toHaveAttribute(
    "aria-pressed",
    "true",
  );
});

test("saves preferences, reads a document and recovers a dropped assistant reply", async ({ page }) => {
  await registerOwner(page);
  await page.getByRole("link", { name: "Studio assistant" }).click();
  const settings = page.getByRole("button", { name: "Language settings" });
  await settings.click();
  const save = page.waitForResponse(
    (response) => response.url().endsWith("/assistant/preferences") && response.request().method() === "PUT",
  );
  const spokenLanguage = page.getByRole("combobox", { name: "Spoken language" });
  await spokenLanguage.click();
  await page.getByRole("option", { name: "Hindi to English", exact: true }).click();
  expect((await save).ok()).toBeTruthy();
  await page.reload();
  await settings.click();
  await expect(spokenLanguage).toHaveText("Hindi to English");
  await settings.click();

  await page.getByRole("button", { name: "Add attachment" }).click();
  const chooser = page.waitForEvent("filechooser");
  await page.getByRole("menuitem", { name: "PDF, Word or text" }).click();
  await (
    await chooser
  ).setFiles({
    name: "album-notes.txt",
    mimeType: "text/plain",
    buffer: Buffer.from("The album deposit is 4000 rupees."),
  });
  await expect(page.getByText("album-notes.txt")).toBeVisible();
  const composer = page.getByRole("textbox", { name: "Ask the studio assistant" });
  await composer.fill("What is the album deposit?");
  await page.getByRole("button", { name: "Send question" }).click();
  await expect(page.getByText(/album deposit is 4000 rupees/)).toBeVisible();
  await page.getByRole("button", { name: "Remove document" }).click();

  let submits = 0;
  await page.route("**/api/v1/assistant/chat/stream", async (route) => {
    submits += 1;
    const response = await route.fetch();
    await route.fulfill({
      status: response.status(),
      contentType: "text/event-stream",
      body: 'event: delta\ndata: {"text":"Incomplete"}\n\n',
    });
  });
  await composer.fill("Add a client named Recovered Client");
  await page.getByRole("button", { name: "Send question" }).click();
  await expect(page.getByRole("heading", { name: "Review changes" })).toBeVisible();
  expect(submits).toBe(1);
  await page.getByRole("button", { name: "Apply changes" }).click();
  await expect(page.getByText("The client was created.")).toBeVisible();
});
