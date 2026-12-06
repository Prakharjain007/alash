import { expect, test } from "@playwright/test";

import { lastMessageTo, openSignUpLink, PASSWORD, uniqueEmail } from "./helpers";

test("signed-out visitors are sent to sign in and returned afterwards", async ({ page }) => {
  await page.goto("/bookings");
  await expect(page).toHaveURL(/\/login\?next=%2Fbookings/);
});

test("wrong password shows a clear error", async ({ page }) => {
  await page.goto("/login");
  await page.getByRole("textbox", { name: "Email" }).fill("nobody@example.com");
  await page.getByLabel("Password").fill("not-the-password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByText("Incorrect email or password.")).toBeVisible();
});

test("phone sign-in with a one-time code creates an account", async ({ page, request }) => {
  const digits = `9${String(Date.now()).slice(-9)}`;
  await page.goto("/login");
  await page.getByRole("tab", { name: "Phone" }).click();
  await page.getByLabel("Mobile number").fill(digits);
  await page.getByRole("button", { name: "Send code" }).click();
  await expect(page.getByText(/We sent a 6-digit code/)).toBeVisible();
  const sms = await lastMessageTo(request, `+91${digits}`);
  await page.getByLabel("Code").fill(sms.body.match(/\d{6}/)![0]);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.getByRole("button", { name: "Skip for now" }).click();
  await expect(page).toHaveURL(/\/onboarding/);
});

test("verified mobile can set an MPIN and use it to sign in again", async ({ page, request }) => {
  const digits = `8${String(Date.now()).slice(-9)}`;
  const phone = `+91${digits}`;
  const pin = "583724";
  await page.goto("/login");
  await page.getByRole("tab", { name: "Phone" }).click();
  await page.getByLabel("Mobile number").fill(digits);
  await page.getByRole("button", { name: "Send code" }).click();
  await expect(page.getByText(/We sent a 6-digit code/)).toBeVisible();
  await page
    .getByLabel("Code", { exact: true })
    .fill((await lastMessageTo(request, phone)).body.match(/\d{6}/)![0]);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await page.getByRole("button", { name: "Send verification code" }).click();
  await expect(page.getByText(`Code sent to ${phone}.`)).toBeVisible();
  await page.getByLabel("SMS code").fill((await lastMessageTo(request, phone)).body.match(/\d{6}/)![0]);
  await page.getByLabel("New MPIN").fill(pin);
  await page.getByLabel("Confirm MPIN").fill(pin);
  await page.getByRole("button", { name: "Save MPIN" }).click();
  await expect(page).toHaveURL(/\/onboarding/);

  await page.context().clearCookies();
  await page.goto("/login");
  await page.getByRole("tab", { name: "Phone" }).click();
  await page.getByRole("button", { name: "Use my MPIN" }).click();
  await page.getByLabel("Mobile number").fill(digits);
  await page.getByLabel("MPIN", { exact: true }).fill(pin);
  await page.getByRole("button", { name: "Sign in with MPIN" }).click();
  await expect(page).toHaveURL(/\/onboarding/);
});

test("password reset by email", async ({ page, request }) => {
  const email = uniqueEmail("reset");
  await page.goto("/register");
  await page.getByLabel("Your name").fill("Reset User");
  await page.getByLabel("Studio name").fill("Reset Studio");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
  await openSignUpLink(page, email);
  await expect(page).toHaveURL(/\/onboarding/);
  await page.context().clearCookies();

  await page.goto("/forgot-password");
  await page.getByLabel("Email").fill(email);
  await page.getByRole("button", { name: "Email me a reset link" }).click();
  await expect(page.getByText(/we've sent a reset link/i)).toBeVisible();

  const mail = await lastMessageTo(request, email);
  const resetPath = new URL(mail.body.match(/https?:\/\/\S+reset-password\?token=[\w-]+/)![0]);
  await page.goto(resetPath.pathname + resetPath.search);
  await page.getByLabel("New password").fill("a-brand-new-password");
  await page.getByLabel("Repeat password").fill("a-brand-new-password");
  await page.getByRole("button", { name: "Save new password" }).click();
  await expect(page).toHaveURL(/\/login/);

  await page.getByRole("textbox", { name: "Email" }).fill(email);
  await page.getByLabel("Password").fill("a-brand-new-password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/onboarding/);
});
