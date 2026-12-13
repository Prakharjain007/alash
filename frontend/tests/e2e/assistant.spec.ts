import { expect, test, type Page } from "@playwright/test";

import { registerOwner } from "./helpers";

async function createClient(page: Page, name: string) {
  const csrf = (await page.context().cookies()).find((cookie) => cookie.name === "csrf_token")!.value;
  const headers = { "X-CSRF-Token": csrf };
  const result = await page.request.post("/api/v1/clients", { data: { full_name: name }, headers });
  expect(result.status()).toBe(201);
  return { id: (await result.json()).id as string, headers };
}

test("opens the desktop bubble and follows an exact client from the page", async ({ page }) => {
  await registerOwner(page);
  const client = await createClient(page, "Mira Shah");
  await page.getByRole("button", { name: "Studio assistant", exact: true }).click();
  await expect(page.getByRole("dialog", { name: "Studio assistant" })).toBeVisible();
  await page.goto("/clients/" + client.id);

  await page.getByRole("link", { name: "Ask Slate" }).click();
  const question = page.getByRole("textbox", { name: "Ask the studio assistant" });
  await expect(question).toHaveValue("Summarize this client");
  await expect(page.getByText("Attached client")).toBeVisible();
  await page.getByRole("button", { name: "Send question" }).click();
  const record = page.getByRole("link", { name: "Mira Shah" });
  await expect(record).toHaveAttribute("href", "/clients/" + client.id);
});

test("reviews and runs a live multi-step booking from desktop chat", async ({ page }) => {
  test.skip(process.env.E2E_REAL_AI !== "1", "Requires the local Ollama assistant");
  await registerOwner(page);
  const client = await createClient(page, "Mira Shah");
  const crew = await page.request.post("/api/v1/crew", {
    data: { name: "Nitin Rao", role: "Candid photographer", phone: "+919800000001" },
    headers: client.headers,
  });
  expect(crew.status()).toBe(201);
  await page.keyboard.press("Alt+Shift+A");
  const question = page.getByRole("textbox", { name: "Ask the studio assistant" });
  await question.fill(
    "Create a booking named Mira wedding for client Mira Shah on 2027-06-15 for 200000 paise. " +
      "Assign crew Nitin Rao, prepare a quotation draft, and set a payment plan with " +
      "Deposit of 100000 paise due 2027-04-01 and Balance of 100000 paise due 2027-06-01.",
  );
  await page.getByRole("button", { name: "Send question" }).click();
  await expect(page.getByRole("heading", { name: "Review changes" })).toBeVisible({ timeout: 30_000 });
  const review = page.getByRole("region", { name: "Proposed changes" });
  await expect(review.getByRole("definition").filter({ hasText: "Nitin Rao" })).toBeVisible();
  await expect(review.getByText("Prepare a draft for review")).toBeVisible();
  const before = await page.request.get("/api/v1/bookings");
  expect((await before.json()).items).toHaveLength(0);

  await page.getByRole("button", { name: "Apply changes" }).click();
  await expect(
    page.getByText(/Crew assigned\. Payment plan saved\. Quotation draft prepared\./),
  ).toBeVisible();
  const href = await page.getByRole("link", { name: "Open booking" }).getAttribute("href");
  expect(href).toMatch(/^\/bookings\//);
  const saved = await (await page.request.get("/api/v1" + href)).json();
  expect(saved.functions[0].crew[0].name).toBe("Nitin Rao");
});
