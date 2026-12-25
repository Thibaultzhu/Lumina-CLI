import { test, expect } from "@playwright/test";
import { readFileSync } from "node:fs";

test("isolated Docker · cross-origin console, trusted public URL and generated examples", async ({
  page,
  baseURL,
}) => {
  const project = process.env.DOCKER_VERIFY_PROJECT;
  test.skip(!project, "Requires a disposable split-origin Mock stack");
  if (
    !project ||
    !/^lumina-check[a-z0-9-]*$/.test(project) ||
    !baseURL?.startsWith("http://127.0.0.1:")
  )
    throw Error("Loopback fixture required");
  const api = process.env.DOCKER_VERIFY_API!;
  if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(api))
    throw Error("Loopback fixture required");
  const cloud = "https://api.example.org/gateway";
  const requests: string[] = [];
  await page.route("**/*", (route) => {
    const url = new URL(route.request().url());
    if (![new URL(baseURL).origin, api].includes(url.origin))
      return route.abort();
    if (url.pathname.startsWith("/admin/")) requests.push(url.origin);
    return route.continue();
  });
  expect((await (await page.request.get(api + "/health")).json()).mode).toEqual(
    "mock",
  );
  await page.goto("/");
  await page
    .getByLabel("Password")
    .fill(
      readFileSync("../.local/stacks/" + project + "/admin", "utf8").trim(),
    );
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.getByRole("link", { name: "Settings", exact: true }).click();
  const select = page.getByLabel("API Base URL");
  await expect(select).toHaveValue(api);
  async function save(url: string) {
    await select.selectOption(url);
    const result = page.waitForResponse(
      (r) =>
        r.url() === api + "/admin/deployment" &&
        r.request().method() === "PATCH",
    );
    await page
      .getByRole("button", { name: "Save deployment settings" })
      .click();
    expect((await result).status()).toEqual(200);
    await expect(select).toHaveValue(url);
  }
  try {
    await save(cloud);
    await page.getByRole("link", { name: "API Documentation" }).click();
    await expect(
      page.getByRole("link", { name: "OpenAPI", exact: true }),
    ).toHaveAttribute("href", cloud + "/swagger");
    for (const lang of ["校验 Python", "校验 Node.js", "校验 cURL"]) {
      await page.getByLabel("API examples").selectOption(lang);
      await expect(
        page
          .locator("pre")
          .filter({ hasText: cloud + "/v1/generations/validate" })
          .first(),
      ).toBeVisible();
    }
    await page.getByRole("link", { name: "Models", exact: true }).click();
    const box = page.locator(".schema-box").first();
    await box.locator("summary").click();
    await box.getByText("Request Example", { exact: true }).click();
    for (const lang of [
      "校验 Python",
      "校验 Node.js",
      "生成 Python",
      "生成 Node.js",
      "生成 cURL",
    ]) {
      await box.getByLabel("Example format").selectOption(lang);
      await expect(box.locator("pre")).toContainText(cloud);
    }
    expect([...new Set(requests)]).toEqual([api]);
  } finally {
    await page.goto("/settings");
    await save(api);
  }
});
