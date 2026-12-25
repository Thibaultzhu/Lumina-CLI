import { test, expect, type Page } from "@playwright/test";
import { readFileSync, writeFileSync } from "node:fs";

const model = {
  id: "demo",
  version: "abc123",
  name: "Test model",
  synced_at: "2026-01-02T00:00:00Z",
  enabled: true,
};
const image = {
  ...model,
  schema: {
    media: "image",
    endpoint: "/v1/images/generations",
    options: {},
    default_mode: "t2i",
    branches: {
      t2i: {
        fields: {
          prompt: { type: "string" },
          count: { type: "integer", default: 1, minimum: 1, maximum: 3 },
          seed: { type: "integer", enum: [-1, 0] },
          draft: { type: "boolean" },
        },
        required: ["prompt"],
        fixed: { draft: false },
        example: { prompt: "demo", count: 1 },
      },
      i2i: {
        fields: { img: { type: "array", asset: true, accept: ["img"] } },
        required: ["img"],
        fixed: {},
        example: { img: ["ast_img"] },
      },
    },
  },
};
async function open(page: Page, models: unknown[]) {
  const unexpected: string[] = [];
  page.on("pageerror", (e) => unexpected.push(e.name));
  await page.route(/\/(admin|v1)\//, (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path === "/admin/me")
      return route.fulfill({
        json: {
          mode: "lumina",
          base: "http://127.0.0.1:18001",
          role: "user",
          settings: { name: "fixture" },
          username: "fixture",
        },
      });
    if (path === "/v1/models") return route.fulfill({ json: models });
    unexpected.push(path);
    return route.abort();
  });
  await page.goto("/models");
  await expect(page.locator(".schema-box")).toHaveCount(models.length);
  return unexpected;
}
test("schema editors build typed, quoted examples without sending requests", async ({
  page,
}) => {
  const unexpected = await open(page, [image]);
  await page.getByText("View schema").click();
  await expect(page.getByText("Default　1", { exact: true })).toBeVisible();
  const prompt = "蓝色的船 ' $HOME\n云";
  await page.getByLabel("prompt", { exact: true }).fill(prompt);
  await page.getByLabel("count").fill("3");
  await page.getByLabel("seed").selectOption("0");
  await page.getByText("View request example →").click();
  const pre = page.locator("pre");
  await expect(pre).toContainText("/v1/generations/validate");
  await expect(pre).toContainText("'\\''");
  await page.getByLabel("Example format").selectOption("生成 cURL");
  await expect(pre).toContainText("/v1/images/generations");
  await expect(pre).toContainText("X-Approval");
  await page.getByLabel("Example format").selectOption("JSON");
  expect(JSON.parse(await pre.innerText())).toEqual({
    model: model.id,
    schema_version: model.version,
    mode: "t2i",
    model_parameters: { prompt, count: 3, seed: 0 },
  });
  await page.getByText("Raw Schema").click();
  expect(JSON.parse(await pre.innerText())).toEqual(image.schema);
  await page.getByText("Parameters", { exact: true }).click();
  await expect(page.getByLabel("prompt", { exact: true })).toHaveValue(prompt);
  await page.getByLabel("Generation mode").selectOption("i2i");
  await page.getByText("Request Example", { exact: true }).click();
  await expect(page.getByRole("status")).toContainText("img");
  await expect(page.getByRole("button", { name: "Copy" })).toHaveCount(0);
  await page.getByText("Parameters", { exact: true }).click();
  await page.getByLabel("img", { exact: true }).fill("ast_A, ast_B");
  await page.getByText("Request Example", { exact: true }).click();
  await page.getByLabel("Example format").selectOption("JSON");
  expect(JSON.parse(await pre.innerText()).model_parameters).toEqual({
    img: ["ast_A", "ast_B"],
  });
  expect(unexpected).toEqual([]);
});
test("legacy Mock video and narrow screens", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 820 });
  const unexpected = await open(page, [
    {
      ...model,
      schema: {
        media: "video",
        endpoint: "/v1/videos/generations",
        branches: {},
        max_prompt: 1200,
        options: {
          mode: ["text-to-video", "image-to-video"],
          duration: [3, 5],
          resolution: ["480p", "720p"],
        },
      },
    },
  ]);
  await page.getByText("View schema").click();
  await page.getByLabel("duration").selectOption("5");
  await page.getByText("Request Example", { exact: true }).click();
  await page.getByLabel("Example format").selectOption("JSON");
  const data = JSON.parse(await page.locator("pre").innerText());
  expect(data.duration).toEqual(5);
  expect(data).not.toHaveProperty("model_parameters");
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(375);
  expect(unexpected).toEqual([]);
});
test("local normalized snapshot · all model modes", async ({
  page,
}, testInfo) => {
  test.skip(!process.env.SCHEMA_FIXTURE, "Optional offline catalog");
  test.setTimeout(180000);
  const models = JSON.parse(readFileSync(process.env.SCHEMA_FIXTURE!, "utf8"));
  const unexpected = await open(page, models);
  const examples = [];
  let count = 0;
  for (const [idx, m] of models.entries()) {
    const box = page.locator(".schema-box").nth(idx);
    await box.locator("summary").click();
    for (const [mode, b] of Object.entries<any>(m.schema.branches)) {
      await box.getByLabel("Generation mode").selectOption(mode);
      await expect(box.locator(".schema-param")).toHaveCount(
        Object.keys(b.fields).length,
      );
      await expect(box.getByText(/Model parameter ·/)).toHaveCount(0);
      for (const [k, f] of Object.entries<any>(b.fields)) {
        const input = box.getByLabel(k, { exact: true });
        if (f.asset && b.required.includes(k))
          await input.fill(
            b.type === "motion" ? "ast_img,ast_video" : "ast_" + f.accept[0],
          );
        if (k === "voice_id") await input.selectOption({ index: 1 });
        if (k === "draft_parent") await input.fill("vid_example");
      }
      await box.getByText("Request Example", { exact: true }).click();
      if (!b.reason) {
        await expect(box.locator(".code"), m.name + " " + mode).toBeVisible({
          timeout: 2500,
        });
        await box.getByLabel("Example format").selectOption("JSON");
        const data = JSON.parse(await box.locator("pre").innerText());
        // Locale changes must never alter any request field, including user text.
        const language = page.locator(".language-picker select");
        await language.selectOption("zh");
        await expect(box.getByLabel("示例格式")).toHaveValue("JSON");
        expect(JSON.parse(await box.locator("pre").innerText())).toEqual(data);
        await language.selectOption("en");
        examples.push(data);
        expect(data.mode).toBe(mode);
        expect(data.schema_version).toBe(m.version);
        for (const k of b.required)
          if (!(k in b.fixed)) expect(data.model_parameters).toHaveProperty(k);
        for (const k of Object.keys(b.fixed))
          expect(data.model_parameters).not.toHaveProperty(k);
      }
      await box.getByText("Parameters", { exact: true }).click();
      count++;
    }
    await box.locator("summary").click();
  }
  writeFileSync(
    testInfo.outputPath("examples.json"),
    JSON.stringify(examples),
    { mode: 0o600 },
  );
  console.log(models.length, "models", count, "modes");
  expect(unexpected).toEqual([]);
});
