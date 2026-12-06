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
  const local = spawn(
    // The Cull app's own Python: CULL_PYTHON, else desktop-cull/.venv (see desktop-cull/README.md).
    process.env.CULL_PYTHON ?? resolve("../desktop-cull/.venv/Scripts/python.exe"),
    ["run.py", "--engine", "classic"],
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
    await desktop.getByRole("button", { name: "Open event", exact: true }).first().click();
    await desktop.getByLabel("Event folder", { exact: true }).fill(event);
    await desktop.getByRole("button", { name: "Open", exact: true }).click();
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
    const csrf = (await context.cookies()).find((c) => c.name === "csrf_token")!.value;
    const gallery = await (
      await page.request.patch("/api/v1/galleries/orders/" + id, {
        headers: { "X-CSRF-Token": csrf },
        data: { published: true, pin: "135724" },
      })
    ).json();
    const couple = await browser.newContext({ baseURL: new URL(booking).origin });
    const g = "/api/v1/g/" + gallery.code;
    const selector = new URL(gallery.selectors[0].link).searchParams.get("s");
    expect(
      (await couple.request.post(g + "/access", { data: { pin: "135724", selector_token: selector } })).ok(),
    ).toBeTruthy();
    const meta = await (await couple.request.get(g)).json();
    const folder = meta.folders.find((f: { name: string }) => f.name === "Slate Cull · Other photos");
    const galleryPhotos = await (await couple.request.get(g + "/folders/" + folder.id + "/photos")).json();
    const pick = await couple.request.put(g + "/picks/" + galleryPhotos.items[0].id, {
      data: { mark: "selected" },
    });
    expect(pick.ok()).toBeTruthy();
    expect((await couple.request.post(g + "/submit")).ok()).toBeTruthy();
    await desktop.getByText("Submitted album picks", { exact: true }).click();
    await desktop.getByLabel("Album page layout").selectOption("pair");
    await desktop.getByRole("button", { name: "Export submitted album picks" }).click();
    await expect(desktop.getByText(/1 picks copied to/)).toBeVisible();
    expect(existsSync(join(event, "Album picks", "Originals", "0001-synthetic.png"))).toBeTruthy();
    expect(existsSync(join(event, "Album picks", "Album proof.pdf"))).toBeTruthy();
    await couple.close();
  } finally {
    local.kill();
  }
});
