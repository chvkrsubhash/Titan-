import { test, expect } from "@playwright/test";
test.use({ channel: "msedge" });
const url = process.env.TEST_URL || "http://127.0.0.1:5173";

test("a new visitor sees the intro page and can write while the server sleeps", async ({ page }) => {
  await page.route("**/api/**", () => {}); // never answers, like a server that is waking up
  await page.goto(url);
  await expect(page.getByRole("heading", { name: "Write documents, alone or together" })).toBeVisible();
  await page.getByRole("button", { name: "Start writing" }).click();
  const doc = page.getByRole("textbox", { name: "Document content" });
  await doc.click();
  await page.keyboard.type("First words");
  await expect(page.locator(".save")).toHaveText("Saved");
  await page.reload();
  await expect(doc).toContainText("First words");
});

test("sign in opens from the intro page and shows what went wrong", async ({ page }) => {
  await page.route("**/api/me", (r) => r.fulfill({ status: 401, json: { detail: "Sign in" } }));
  await page.route("**/api/auth/login", (r) => r.fulfill({ status: 401, json: { detail: "Incorrect email or password" } }));
  await page.goto(url);
  await page.getByRole("link", { name: "Sign in" }).first().click();
  await page.getByLabel("Email").fill("a@example.org");
  await page.getByLabel("Password").fill("long-enough-password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("alert")).toHaveText("Incorrect email or password");
});
