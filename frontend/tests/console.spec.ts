import { test, expect, Page } from "@playwright/test";
import { readFileSync } from "node:fs";
const secret = (kind: string) =>
  readFileSync("../.local/admin-" + kind, "utf8").trim();
async function login(p: Page, kind = "mock") {
  await p.goto("/");
  await p.getByLabel("Password").fill(secret(kind));
  await p.getByRole("button", { name: "Sign in" }).click();
  await expect(p.getByRole("heading", { name: "Overview" })).toBeVisible();
  await expect(p.getByText("Generation activity")).toBeVisible();
}
async function shot(p: Page, name: string) {
  await p.waitForTimeout(900);
  await p.screenshot({
    path: "../docs/screenshots/" + name + ".png",
    fullPage: true,
  });
}
test("desktop · navigation, creation, playback, failures, audit", async ({
  page: p,
}) => {
  const errors: string[] = [];
  p.on("pageerror", (e) => errors.push(e.name));
  await login(p);
  await shot(p, "overview");
  await p.getByText("API Keys", { exact: true }).click();
  await p.getByRole("button", { name: "Create key" }).click();
  await p.getByPlaceholder("My integration").fill("Browser check");
  await p.getByText("Issue key").click();
  await expect(p.getByText("Save your key")).toBeVisible();
  const key = await p.locator(".modal pre").innerText();
  expect(key.startsWith("lg_")).toBeTruthy();
  await p.getByText("Done", { exact: true }).click();
  await expect(p.locator("body")).not.toContainText(key);
  const headers = { Authorization: "Bearer " + key };
  expect((await p.request.get("/v1/models", { headers })).status()).toBe(200);
  p.once("dialog", (d) => d.accept());
  await p.getByText("Revoke", { exact: true }).first().click();
  await expect
    .poll(async () => (await p.request.get("/v1/models", { headers })).status())
    .toBe(401);
  await p.getByText("Playground", { exact: true }).click();
  await p.locator("textarea").fill("A local gateway video test");
  await p.getByRole("button", { name: "Generate", exact: true }).click();
  await expect(p.locator(".detail")).toBeVisible();
  await expect(p.locator("video")).toBeVisible({ timeout: 15000 });
  await p.locator("video").evaluate(async (v: HTMLVideoElement) => {
    v.muted = true;
    await v.play();
    v.pause();
  });
  const src = await p.locator("video").getAttribute("src");
  expect((await (await p.request.get(src!)).body()).length).toBeGreaterThan(
    1000,
  );
  await shot(p, "playground");
  await p.getByLabel("Mode", { exact: true }).selectOption("image-to-video");
  await p.locator("input[type=file]").setInputFiles("../.local/boat.png");
  await expect(p.getByText(/^ast_/)).toBeVisible();
  const old = await p.locator(".detail a.mono").innerText();
  await p.getByRole("button", { name: "Generate", exact: true }).click();
  await expect(p.locator(".detail a.mono")).not.toHaveText(old);
  await expect(p.locator("video")).toBeVisible({ timeout: 15000 });
  await p.getByLabel("Scenario").selectOption("failed");
  await p.getByRole("button", { name: "Generate", exact: true }).click();
  await expect(
    p.locator(".detail").getByText("UPSTREAM_FAILED", { exact: true }),
  ).toBeVisible({ timeout: 15000 });
  const tid = await p.locator(".detail a.mono").innerText();
  await p.locator("nav").getByText("Tasks", { exact: true }).click();
  await p
    .getByPlaceholder("Search task, model or request ID")
    .fill("missing-task");
  await expect(p.getByText("No matching tasks")).toBeVisible();
  await p.getByPlaceholder("Search task, model or request ID").fill(tid);
  await p.locator("tbody a").first().click();
  await expect(p.getByText("Timeline")).toBeVisible();
  for (const [title, item] of [
    ["Models", "View schema"],
    ["Providers", "Runtime limits"],
    ["Usage", "Avg. time"],
    ["Logs", tid],
    ["Settings", "Save changes"],
    ["API Documentation", "Video workflow"],
  ]) {
    await p.locator("nav").getByText(title, { exact: true }).click();
    await expect(p.getByText(item, { exact: true }).first()).toBeVisible();
  }
  await p.getByLabel("Language").selectOption("zh");
  await expect(p.getByText("生成工作台")).toBeVisible();
  expect(errors).toEqual([]);
});
test("mobile · long text, theme, navigation", async ({ page: p }) => {
  await p.setViewportSize({ width: 390, height: 844 });
  await login(p);
  await p.getByLabel("Theme").click();
  await p.getByRole("button", { name: "Menu" }).click();
  await p.getByText("Playground", { exact: true }).click();
  await p.locator("textarea").fill("x".repeat(1200));
  await p.getByText("Request preview").click();
  expect(
    await p.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
  await p.getByText("Request preview").click();
  await p.locator("textarea").fill("");
  await shot(p, "mobile");
});
test("live history only · no new submissions", async ({ page: p }) => {
  test.skip(process.env.READ_LIVE !== "1");
  await p.goto("http://127.0.0.1:13001/");
  await p.getByLabel("Password").fill(secret("lumina"));
  await p.getByRole("button", { name: "Sign in" }).click();
  await p.locator("nav").getByText("Playground").click();
  for (const type of ["text", "image"]) {
    const id = JSON.parse(readFileSync("../.local/quote-" + type, "utf8")).id;
    await p
      .locator(".history")
      .filter({ hasText: id.slice(0, 14) })
      .click();
    await expect(p.locator(".detail a.mono")).toHaveText(id);
    await expect(p.locator("video")).toBeVisible({ timeout: 12000 });
    await p.locator("video").evaluate(async (v: HTMLVideoElement) => {
      v.muted = true;
      await v.play();
      v.pause();
    });
  }
});

test("tenant boundary · member cannot open another workspace task", async ({
  page: p,
}) => {
  const { execFileSync } = await import("node:child_process");
  const { randomBytes } = await import("node:crypto");
  const user = "e2e_" + randomBytes(10).toString("hex"),
    password = randomBytes(24).toString("hex");
  const run = (code: string) =>
    execFileSync("../.venv/bin/python", ["-c", code, user], {
      input: password,
      env: { ...process.env, PYTHONPATH: "../backend", MODE: "mock" },
    });
  await login(p);
  const tid = (
    await (await p.request.get("/v1/videos/generations?limit=1")).json()
  ).items[0].id;
  await p.getByLabel("Sign out").click();
  await expect(p.getByLabel("Password")).toBeVisible();
  run(
    "import sys;from app.core import db;from app.registry import create_user\nwith db() as c:create_user(c,sys.argv[1],sys.stdin.read(),sys.argv[1])",
  );
  try {
    await p.getByLabel("Username").fill(user);
    await p.getByLabel("Password").fill(password);
    await p.getByRole("button", { name: "Sign in" }).click();
    await expect(p.getByText("No matching tasks")).toBeVisible();
    await expect(p.locator("nav").getByText("API Keys")).toHaveCount(0);
    await p.goto("/tasks/" + tid);
    await expect(p.getByText("Task not found")).toBeVisible();
    expect(
      (await p.request.get("/v1/videos/generations/" + tid)).status(),
    ).toBe(404);
    expect((await p.request.get("/admin/keys")).status()).toBe(403);
  } finally {
    run(
      "import sys;from app.core import db\nwith db() as c:c.execute('update tenants set enabled=false where id=%s',(sys.argv[1],))",
    );
  }
});

test("dynamic Mock image and audio jobs", async ({ page: p }) => {
  await login(p);
  await p.locator("nav").getByText("Playground").click();
  for (const [media, field, tag] of [
    ["image", "prompt", "img"],
    ["audio", "text", "audio"],
  ]) {
    const picker = p.getByRole("combobox", { name: "Model", exact: true });
    const option = picker
      .locator("option")
      .filter({ hasText: "mock-" + media });
    await picker.selectOption((await option.getAttribute("value")) as string);
    await p
      .locator("textarea[aria-label=" + field + "]")
      .fill("Only a deterministic local fixture.");
    await p.getByText("Validate locally", { exact: true }).click();
    await expect(p.getByText(/Local validation passed/)).toBeVisible();
    await p.getByRole("button", { name: "Generate", exact: true }).click();
    await expect(p.locator(".detail " + tag)).toBeVisible({ timeout: 15000 });
  }
});

test("live catalog and local checks only", async ({ page: p }) => {
  test.skip(process.env.READ_LIVE !== "1");
  await p.goto("http://127.0.0.1:13001/");
  await p.getByLabel("Password").fill(secret("lumina"));
  await p.getByRole("button", { name: "Sign in" }).click();
  await p.locator("nav").getByText("Playground").click();
  const picker = p.getByRole("combobox", { name: "Model", exact: true });
  await expect(picker.locator("option")).toHaveCount(45);
  await expect(p.getByText("Estimate & review")).toHaveCount(0);
  await p
    .locator("textarea[aria-label=prompt]")
    .fill("Only testing the local schema");
  await p.getByText("Validate locally", { exact: true }).click();
  await expect(p.getByText(/Local validation passed/)).toBeVisible();
  const speech = picker.locator("option").filter({ hasText: "Seed Speech" });
  await picker.selectOption((await speech.getAttribute("value")) as string);
  await expect(p.locator("select[aria-label=voice_id]")).toHaveValue("");
  await expect(p.locator("select[aria-label=voice_id] option")).toHaveCount(36);
  await p.locator("nav").getByText("API Documentation").click();
  await expect(picker.locator("option")).toHaveCount(45);
});

test("personal signup, mock binding, scoped API key and disconnect", async ({
  page: p,
}) => {
  await p.goto("/");
  await p.getByRole("button", { name: "Create personal account" }).click();
  await p.getByLabel("Username").fill("member_" + Date.now());
  await p.getByLabel("Password").fill(crypto.randomUUID());
  await p.getByText("Create account and continue", { exact: true }).click();
  await p.getByRole("button", { name: "Connect mock account" }).click();
  await expect(
    p.getByRole("heading", { name: /Mock · Local simulation/ }),
  ).toBeVisible({
    timeout: 9000,
  });
  await p.getByText("Create Gateway Key", { exact: true }).click();
  await p.getByRole("button", { name: "Create key" }).click();
  await p.getByPlaceholder("My integration").fill("Personal test");
  await p.getByText("Issue key").click();
  await expect(p.getByText("Save your key")).toBeVisible();
  const key = await p.locator(".modal pre").innerText();
  await p.getByText("Done", { exact: true }).click();
  const headers = { Authorization: "Bearer " + key };
  expect((await p.request.get("/v1/models", { headers })).status()).toBe(200);
  await p.locator("nav").getByText("Lumina account").click();
  p.once("dialog", (dialog) => dialog.accept());
  await p.getByRole("button", { name: "Disconnect" }).click();
  await expect(p.getByText("Not connected")).toBeVisible();
  expect((await p.request.get("/v1/models", { headers })).status()).toBe(401);
});

test("local admin and Live binding instructions without authorization", async ({
  page: p,
}) => {
  test.skip(process.env.READ_LIVE !== "1");
  await p.goto("http://127.0.0.1:13001/");
  await p.getByLabel("Password").fill(secret("lumina"));
  await p.getByRole("button", { name: "Sign in" }).click();
  await p.locator("nav").getByText("Lumina account").click();
  await expect(
    p.getByRole("link", { name: "Get Lumina API Key" }),
  ).toHaveAttribute("href", "https://ai.byteplus.com/lumina/en/keys", {
    timeout: 20000,
  });
  await expect(
    p.getByRole("button", { name: "Connect to Lumina" }),
  ).toBeEnabled();
  await expect(p.getByLabel("Official Lumina API Key")).toHaveAttribute(
    "type",
    "password",
  );
  await expect(
    p.getByRole("button", { name: "Verify and connect" }),
  ).toBeEnabled();
});

test("administrator control panel is read-only on initial navigation", async ({
  page: p,
}) => {
  await login(p);
  const writes: string[] = [];
  p.on("request", (r) => {
    if (r.url().includes("/admin/control") && r.method() !== "GET")
      writes.push(r.method());
  });
  await p.getByRole("link", { name: "Write access" }).click();
  await expect(
    p.getByRole("heading", { name: "Mock write gate" }),
  ).toBeVisible();
  await expect(p.getByLabel("Daily budget")).toBeVisible();
  await expect(p.getByLabel("API writes")).toBeChecked();
  await expect(p.getByLabel("Maximum concurrency")).toBeVisible();
  await expect(
    p.getByRole("button", { name: "Save user permissions" }),
  ).toBeVisible();
  expect(writes).toEqual([]);
});
