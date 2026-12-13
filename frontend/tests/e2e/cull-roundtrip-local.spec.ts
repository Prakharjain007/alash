import { spawn } from "node:child_process";
import { randomBytes } from "node:crypto";
import { existsSync, mkdtempSync, mkdirSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { resolve, join } from "node:path";
import { expect, test } from "@playwright/test";
import { createBooking, openBookingTab, registerOwner, solidPng } from "./helpers";

test("private desktop delivery and submitted album return", async ({ page, context, browser }) => {
  test.setTimeout(90_000);
  await registerOwner(page);
  const booking = await createBooking(page, "Cull Roundtrip Client");
  const id = booking.split("/").at(-1)!;
  await openBookingTab(page, "Photos");
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.getByRole("button", { name: "Copy Slate Cull connection code" }).click();
  await expect(page.getByText("Connection code copied. Paste it in Slate Cull.")).toBeVisible();
  const code = await page.evaluate(() => navigator.clipboard.readText());
  const root = mkdtempSync(join(tmpdir(), "slate-roundtrip-"));
  const event = join(root, "event");
  mkdirSync(event);
  writeFileSync(join(event, "synthetic.png"), solidPng(180, 120, [200, 40, 40]));
  const token = randomBytes(24).toString("hex");
  const executable = process.env.CULL_EXECUTABLE;
  const python = process.env.CULL_PYTHON ?? resolve("../desktop-cull/.venv/Scripts/python.exe");
  const engineArgs = ["--engine", "classic"];
  const local = spawn(
    executable ?? python,
    executable ? engineArgs : ["run.py", ...engineArgs],
    {
      cwd: resolve("../desktop-cull"),
      windowsHide: true,
      env: {
        ...process.env,
        HOME: root,
        USERPROFILE: root,
        CULL_NO_BROWSER: "1",
        CULL_PORT: "0",
        CULL_TOKEN: token,
        CULL_WORKERS: "1",
        CULL_SLATE_ORIGIN: "http://localhost:13002",
      },
    },
  );
  try {
    const port = await new Promise<string>((ready, failed) => {
      local.stdout.on("data", (data) => {
        const found = /127\.0\.0\.1:(\d+)/.exec(String(data));
        if (found) ready(found[1]);
      });
      local.on("error", failed);
      local.on("exit", (exit) => failed(new Error("Desktop exited " + exit)));
    });
    const base = "http://127.0.0.1:" + port;
    const desktop = await context.newPage();
    const headers = { "X-Cull-Token": token };
    const api = (route: string) => base + "/api/" + route;
    await expect
      .poll(async () => {
        try {
          return (await desktop.request.get(api("recent"), { headers })).ok();
        } catch {
          return false;
        }
      })
      .toBe(true);
    expect((await desktop.request.post(api("open"), { headers, data: { path: event } })).ok()).toBeTruthy();
    expect((await desktop.request.post(api("analyse"), { headers, data: {} })).ok()).toBeTruthy();
    await expect
      .poll(async () => (await (await desktop.request.get(api("progress"), { headers })).json()).stage)
      .toBe("done");
    const photos = await (await desktop.request.get(api("photos?bucket=all"), { headers })).json();
    expect(
      (
        await desktop.request.post(api("decide"), { headers, data: { ids: [photos[0].id], label: "pick" } })
      ).ok(),
    ).toBeTruthy();
    await desktop.goto(base + "/?t=" + token);
    await desktop.getByRole("button", { name: "Resume review", exact: true }).click();
    await desktop.locator("#export-btn").click();
    await desktop.getByLabel("Slate connection code").fill(code);
    await desktop.getByRole("button", { name: "Connect Slate web" }).click();
    await desktop.getByLabel("Upload to booking").selectOption(id);
    await desktop.getByRole("button", { name: "Export and upload privately" }).click();
    await expect(desktop.getByText(/1 sent\. Check processing/)).toBeVisible({ timeout: 30_000 });

    await page.goto(booking + "?tab=photos");
    await page.getByRole("tab", { name: /Slate Cull · Other photos \(private\)/ }).click();
    await page.getByRole("button", { name: "Show folder in gallery" }).click();
    await expect(page.getByRole("tab", { name: /Slate Cull · Other photos/ })).not.toContainText("(private)");
    await openBookingTab(page, "Album selection");
    await page.getByRole("button", { name: "Set a PIN", exact: true }).click();
    const settings = page.locator('section[aria-labelledby="selection-settings-title"]');
    await settings.getByLabel("Set a PIN (6 digits)").fill("135724");
    await settings.getByRole("button", { name: "Save PIN" }).click();
    await expect(page.getByText("PIN saved").first()).toBeVisible();
    await page.getByRole("button", { name: "Share the gallery" }).click();
    await expect(page.getByRole("button", { name: "Stop sharing the gallery" })).toBeVisible();
    const links = page.locator('section[aria-labelledby="selection-links-title"]');
    const link = await links.locator("li p.font-mono").first().getAttribute("title");
    expect(link).toBeTruthy();
    const couple = await browser.newContext();
    try {
      const gallery = await couple.newPage();
      await gallery.goto(link!);
      await gallery.getByLabel("PIN").fill("135724");
      await gallery.getByRole("button", { name: "Open gallery" }).click();
      await gallery.getByRole("button", { name: /Open .*synthetic/i }).click();
      const viewer = gallery.getByRole("dialog", { name: "Photo 1 of 1" });
      await viewer.getByRole("button", { name: "Selected" }).click();
      await viewer.getByRole("button", { name: "Close" }).click();
      await gallery.getByRole("button", { name: "Submit selection" }).click();
      await gallery.getByRole("alertdialog").getByRole("button", { name: "Submit selection" }).click();
      await expect(gallery.getByText("Thank you. The studio has your selection.")).toBeVisible();
    } finally {
      await couple.close();
    }

    await desktop.getByText("Submitted album picks", { exact: true }).click();
    await desktop.getByLabel("Album page layout").selectOption("pair");
    await desktop.getByRole("button", { name: "Export submitted album picks" }).click();
    await expect(desktop.getByText(/1 picks copied to/)).toBeVisible();
    expect(existsSync(join(event, "Album picks", "Originals", "0001-synthetic.png"))).toBeTruthy();
    expect(existsSync(join(event, "Album picks", "Album proof.pdf"))).toBeTruthy();
  } finally {
    local.kill();
  }
});
