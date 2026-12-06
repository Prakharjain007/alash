import { expect, test } from "@playwright/test";

import { createBooking, registerOwner } from "./helpers";

test("owner manages tasks, enquiries and sees their plan", async ({ page, browser }) => {
  await registerOwner(page, { studio: "Golden Hour Films" });
  await createBooking(page, "Sana Khan");

  // A follow-up task on the client, visible on the Tasks page too.
  await page.goto("/clients");
  await expect(page.getByRole("link", { name: "Export to Excel" })).toHaveAttribute(
    "href",
    "/api/v1/exports/clients.xlsx",
  );
  // A modal closed without saving keeps what was typed; Cancel clears it.
  await page.getByRole("button", { name: "Add client" }).first().click();
  await page.getByRole("dialog").getByLabel("Name").fill("Meera Joshi");
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await page.getByRole("button", { name: "Add client" }).first().click();
  await expect(page.getByRole("dialog").getByLabel("Name")).toHaveValue("Meera Joshi");
  await page.getByRole("dialog").getByRole("button", { name: "Cancel" }).click();
  await page.getByRole("button", { name: "Add client" }).first().click();
  await expect(page.getByRole("dialog").getByLabel("Name")).toHaveValue("");
  await page.keyboard.press("Escape");

  await page.getByRole("link", { name: "Sana Khan", exact: true }).click();
  const tasks = page.locator('section[aria-labelledby="c-tasks"]');
  await tasks.getByRole("button", { name: "Add task" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("What needs doing").fill("Send the album proof");
  await dialog.getByLabel("Due (IST)").fill("05/01/2026");
  await dialog.getByLabel("Due time (IST)").fill("10:00");
  await dialog.getByRole("button", { name: "Add task" }).click();
  await expect(tasks.getByText("Send the album proof")).toBeVisible();
  await expect(tasks.getByText(/Overdue/)).toBeVisible();

  await page.getByRole("link", { name: "Tasks", exact: true }).first().click();
  await expect(page.getByText("Send the album proof")).toBeVisible();
  await page.getByRole("checkbox", { name: 'Mark "Send the album proof" done' }).click();
  await expect(page.getByText("Send the album proof")).toHaveCount(0);
  await page.getByRole("tab", { name: "All, including done" }).click();
  await expect(page.getByText("Send the album proof")).toBeVisible();

  // A guest taps Enquire on the event page; it reaches the studio as a lead.
  await page.goto("/bookings");
  await page
    .getByRole("link", { name: /Sana Khan/ })
    .first()
    .click();
  // The guest event code sits in the booking's "Share gallery links" panel.
  await page.getByText("Share gallery links").click();
  const code = (
    await page
      .getByText(/Event code/)
      .first()
      .innerText()
  ).match(/\d+/)?.[0];
  expect(code).toBeTruthy();
  const visitor = await (await browser.newContext()).newPage();
  await visitor.goto("/");
  const sent = await visitor.request.post(`/api/v1/guest/${code}/enquire`, {
    data: { name: "Farhan", email: "farhan@example.com", message: "Our wedding in March" },
  });
  expect(sent.status()).toBe(202);

  await page.reload();
  await page
    .getByRole("button", { name: /Notifications, \d+ unread/ })
    .first()
    .click();
  await expect(
    page
      .getByRole("dialog")
      .getByText(/Farhan/)
      .first(),
  ).toBeVisible();
  await page.getByRole("dialog").getByRole("button", { name: "Mark all read" }).click();
  await expect(page.getByRole("dialog").getByRole("button", { name: "Mark all read" })).toHaveCount(0);
  await page.keyboard.press("Escape");

  await page.goto("/leads");
  const lead = page.getByRole("list", { name: "Leads" }).getByRole("listitem").filter({ hasText: "Farhan" });
  await expect(lead.getByRole("heading", { name: "Farhan" })).toBeVisible();
  await lead.getByRole("button", { name: "Add as client" }).click();
  await expect(page.getByText("Farhan added to clients")).toBeVisible();
  await expect(page.getByRole("link", { name: "Open client" })).toBeVisible();

  // Plan page: trial status and credits; payments aren't connected, so paid plans can't be bought.
  await page.goto("/settings/plan");
  await expect(page.getByText("Free trial")).toBeVisible();
  await expect(page.getByText("Online payments aren't set up yet")).toBeVisible();
  await expect(page.getByRole("button", { name: "Choose Studio", exact: true })).toBeDisabled();
  await expect(page.getByText("Placeholder price").first()).toBeVisible();

  // Data rights: export, and studio deletion guarded by typing the name.
  await page
    .getByRole("navigation", { name: "Settings" })
    .getByRole("link", { name: "Data and privacy" })
    .click();
  await expect(page.getByRole("link", { name: "Download ZIP" })).toHaveAttribute(
    "href",
    "/api/v1/privacy/export",
  );
  const remove = page.getByRole("button", { name: "Delete studio permanently" });
  await expect(remove).toBeDisabled();
  await page.getByLabel("Type the studio name to confirm").fill("Golden Hour Films");
  await expect(remove).toBeEnabled();
  await expect(page.getByRole("button", { name: "Delete my account" })).toBeDisabled();

  // To anyone who isn't a platform admin, /admin looks like a page that doesn't exist.
  // The studio loading screen streams the response, so the status is 200; the page itself is Not Found
  // (and the admin API refuses non-admins on its own).
  await page.goto("/admin");
  await expect(page.getByRole("heading", { name: "This page could not be found." })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Admin" })).toHaveCount(0);
});
