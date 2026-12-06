import { execFileSync } from "node:child_process";
import { resolve } from "node:path";

import { expect, test } from "@playwright/test";

import { registerOwner } from "./helpers";

test("Slate search routes destinations, answers with sources, and refuses unrelated requests", async ({
  page,
}) => {
  await registerOwner(page);
  const input = page.getByRole("combobox", { name: "Search studio records and settings" });
  const dialog = page.getByRole("dialog", { name: "Search your studio" });

  async function search(query: string) {
    await page.getByRole("button", { name: "Search", exact: true }).click();
    await input.fill(query);
  }

  for (const [query, destination] of [
    ["clients", /\/clients$/],
    ["settings", /\/settings$/],
    ["availability", /\/settings\/availability$/],
    ["where can I find Google Drive?", /\/settings\/drive#connection$/],
    ["storage", /\/settings\/drive#how$/],
    ["terms and conditions", /\/settings\/billing#terms-library$/],
    ["open studio page", /\/settings\/page$/],
  ] as const) {
    await search(query);
    await expect(dialog.getByRole("option").first()).toBeVisible();
    await input.press("Enter");
    await expect(page).toHaveURL(destination);
  }

  await search("How many clients do we have?");
  await input.press("Enter");
  await expect(dialog.getByRole("status")).toContainText("0 client records");
  await dialog.getByRole("button", { name: "Clients", exact: true }).click();
  await expect(page).toHaveURL(/\/clients$/);

  await search("What was our cash flow this month?");
  await input.press("Enter");
  await expect(dialog.getByRole("status")).toContainText("Payments received minus recorded expenses");
  await expect(dialog.getByRole("button", { name: "Billing summary" })).toBeVisible();

  for (const question of [
    "What is the orbital period of Neptune?",
    "Can you create a new task for this studio?",
    "Can you write Python code for my studio?",
  ]) {
    await input.fill(question);
    await input.press("Enter");
    await expect(dialog.getByRole("status")).toContainText(
      "Slate search answers questions about your studio",
    );
  }
  await input.fill("zxq9 unmatched record");
  await expect(dialog.getByRole("status")).toContainText("Nothing found");
});

test("Slate answers a studio fact with a verified client link", async ({ page }) => {
  test.skip(process.env.E2E_REAL_AI !== "1", "Requires the local Ollama answer provider");
  test.setTimeout(120_000);
  await registerOwner(page);
  const token = (await page.context().cookies()).find((cookie) => cookie.name === "csrf_token");
  expect(token).toBeDefined();
  const created = await page.request.post("/api/v1/clients", {
    headers: { "X-CSRF-Token": decodeURIComponent(token!.value) },
    data: { full_name: "Ada Violet", phone: "9812345678", city: "Surat" },
  });
  expect(created.status()).toBe(201);
  const record = await created.json();
  const database = process.env.E2E_DATABASE_URL;
  expect(database).toMatch(/_e2e$/);
  const indexed = execFileSync(
    "uv",
    ["run", "--no-sync", "python", "-m", "scripts.backfill_search_vectors", "--max-batches", "1"],
    {
      cwd: resolve(process.cwd(), "../backend"),
      env: { ...process.env, DATABASE_URL: database },
      encoding: "utf-8",
    },
  );
  expect(indexed).toMatch(/Indexed [1-9]/);
  const field = page.getByRole("combobox", { name: "Search studio records and settings" });
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await field.fill("Ada Violet");
  await expect(page.getByRole("option", { name: /Ada Violet/ }).first()).toBeVisible();
  await field.press("Enter");
  await expect(page).toHaveURL(new RegExp("/clients/" + record.id));
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await field.fill("What city is listed in the client record for Ada Violet?");
  await field.press("Enter");
  const dialog = page.getByRole("dialog", { name: "Search your studio" });
  await expect(dialog.getByRole("status")).toContainText("Surat", { timeout: 95_000 });
  await dialog.getByRole("button", { name: "Ada Violet", exact: true }).click();
  await expect(dialog).toBeHidden();
  await expect(page).toHaveURL(new RegExp("/clients/" + record.id));
});
