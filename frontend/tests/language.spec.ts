import { test, expect } from "@playwright/test";
import { readFileSync } from "node:fs";

test.use({ locale: "zh-CN" });

test("language detection, override, reload and system changes on mobile", async ({
  page,
}) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("/");
  const picker = page.locator(".language-picker select");
  await expect(page.getByRole("heading", { name: "登录" })).toBeVisible();
  await expect(picker).toHaveValue("auto");
  await page.getByRole("button", { name: "创建个人账号" }).click();
  await page.getByLabel("用户名").fill("sample_user");
  await picker.selectOption("en");
  await expect(page.getByLabel("Username")).toHaveValue("sample_user");
  await expect(
    page.getByRole("heading", { name: "Create personal account" }),
  ).toBeVisible();
  await page.reload();
  await expect(picker).toHaveValue("en");
  await expect(page.locator("html")).toHaveAttribute("lang", "en");
  await picker.selectOption("auto");
  await expect(page.locator("html")).toHaveAttribute("lang", "zh-CN");
  await page.evaluate(() => {
    Object.defineProperty(navigator, "languages", {
      value: ["fr-FR", "en-GB"],
      configurable: true,
    });
    window.dispatchEvent(new Event("languagechange"));
  });
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  await picker.selectOption("zh");
  await page.reload();
  await expect(picker).toHaveValue("zh");
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
});

test("switch admin and Playground languages without writes or payload changes", async ({
  page,
}) => {
  expect((await (await page.request.get("/health")).json()).mode).toBe("mock");
  const forbidden: string[] = [];
  await page.route(/\/(admin|v1)\//, (route) => {
    const req = route.request(),
      path = new URL(req.url()).pathname;
    if (
      req.method() === "GET" ||
      ["/admin/login", "/v1/generations/validate"].includes(path)
    )
      return route.continue();
    forbidden.push(path);
    return route.abort();
  });
  await page.goto("/");
  await page
    .getByLabel("密码")
    .fill(readFileSync("../.local/admin-mock", "utf8").trim());
  await page.getByRole("button", { name: "登录" }).click();
  const nav = page.locator("nav"),
    picker = page.locator(".language-picker select");
  await nav.getByText("写入与权限").click();
  await page.getByLabel("日额度").fill("73");
  await picker.selectOption("en");
  await expect(page.getByLabel("Daily budget")).toHaveValue("73");
  await expect(
    page.getByRole("button", { name: "Save user permissions" }),
  ).toBeVisible();
  await nav.getByText("Settings").click();
  await expect(page.getByLabel("API Base URL")).toBeVisible();
  await picker.selectOption("zh");
  await expect(page.getByText("保存部署设置")).toBeVisible();
  await nav.getByText("生成工作台").click();
  const model = page.getByLabel("模型", { exact: true });
  const id = await model
    .locator("option")
    .filter({ hasText: "mock-image" })
    .getAttribute("value");
  await model.selectOption(id!);
  const field = page.locator('textarea[aria-label="prompt"]');
  await field.fill("保留原文 · Keep this");
  const validate = async (label: string) => {
    const req = page.waitForRequest("**/v1/generations/validate");
    await page.getByRole("button", { name: label, exact: true }).click();
    return (await req).postDataJSON();
  };
  const body = await validate("本地校验");
  await expect(page.getByText(/本地校验通过/)).toBeVisible();
  await picker.selectOption("en");
  await expect(page.getByText(/Local validation passed/)).toBeVisible();
  await expect(field).toHaveValue("保留原文 · Keep this");
  expect(await validate("Validate locally")).toEqual(body);
  await nav.getByText("Models", { exact: true }).click();
  const box = page.locator(".schema-box").first();
  await box.getByText("View schema").click();
  await box
    .getByRole("button", { name: "Request Example", exact: true })
    .click();
  await box
    .getByLabel("Example format")
    .selectOption({ label: "Validate Python" });
  await picker.selectOption("zh");
  await expect(
    box.locator("option:checked").filter({ hasText: "校验 Python" }),
  ).toHaveCount(1);
  await expect(box.getByText("请求示例", { exact: true })).toBeVisible();
  await page.setViewportSize({ width: 375, height: 812 });
  await picker.selectOption("en");
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  expect(forbidden).toEqual([]);
});
