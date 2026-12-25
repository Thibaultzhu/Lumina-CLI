// Only for a disposable local, split-domain Mock rehearsal. No user browser profile.
import { chromium } from "playwright";
import { readFileSync } from "node:fs";
import { randomUUID, createHash } from "node:crypto";
import { request } from "node:https";
import { spawnSync } from "node:child_process";
import { setTimeout as delay } from "node:timers/promises";

let stage = "preflight";
const check = (ok) => {
  if (!ok) throw Error("check");
};
const step = (s) => {
  stage = s;
  console.log(s);
};
async function main() {
  const [suffix, action] = process.argv.slice(2);
  check(
    /^[a-z0-9][a-z0-9-]{0,30}$/.test(suffix || "") &&
      ["--open", "--mock", "--mock-restart"].includes(action),
  );
  const project = "lumina-" + suffix;
  const file = (name) =>
    readFileSync(".local/stacks/" + project + "/" + name, "utf8");
  const p = JSON.parse(file("install.json")).plan;
  const api = "https://api.lumina.test:" + p.port,
    web = "https://lumina.test:" + p.port;
  check(
    p.mode === "mock" &&
      (action === "--open" || p.reg === true) &&
      p.kind === "5" &&
      p.bind === "127.0.0.1" &&
      p.api === api &&
      p.web === web &&
      Number.isInteger(p.port),
  );
  const ca = file("root.crt");
  const id = randomUUID(),
    password = randomUUID(),
    name = "customer_" + id;
  function call(path, key, body, origin = api) {
    check(path.startsWith("/") && !path.startsWith("//"));
    return new Promise((resolve, reject) => {
      const req = request(
        {
          host: "127.0.0.1",
          family: 4,
          port: p.port,
          servername: new URL(origin).hostname,
          ca,
          rejectUnauthorized: true,
          agent: false,
          path,
          method: body ? "POST" : "GET",
          headers: {
            Host: new URL(origin).host,
            ...(key ? { Authorization: "Bearer " + key } : {}),
            ...(body
              ? {
                  "Content-Type": "application/json",
                  "Idempotency-Key": randomUUID(),
                }
              : {}),
          },
        },
        (res) => {
          const pin = createHash("sha256")
            .update(
              res.socket
                .getPeerX509Certificate()
                .publicKey.export({ format: "der", type: "spki" }),
            )
            .digest("base64");
          const chunks = [];
          res.on("data", (b) => chunks.push(b));
          res.on("end", () => {
            const data = Buffer.concat(chunks);
            resolve({
              status: res.statusCode,
              pin,
              data,
              json: () => JSON.parse(data),
            });
          });
        },
      );
      req.setTimeout(15000, () => req.destroy(Error("timeout")));
      req.on("error", reject);
      req.end(body ? JSON.stringify(body) : undefined);
    });
  }
  const health = await call("/health"),
    runtime = await call("/runtime.js", null, null, web);
  check(
    health.json().mode === "mock" &&
      (action === "--open" || health.json().registration) &&
      runtime.data.toString().includes(api),
  );
  const browser = await chromium.launch({
    headless: action !== "--open",
    channel: "chrome",
    args: [
      "--no-proxy-server",
      "--host-resolver-rules=MAP lumina.test 127.0.0.1, MAP api.lumina.test 127.0.0.1",
      "--ignore-certificate-errors-spki-list=" + health.pin + "," + runtime.pin,
    ],
  });
  const start = async () => {
    const page = await browser.newPage({
      locale: action === "--open" ? undefined : "en-US",
      serviceWorkers: "block",
    });
    await page.route("**/*", (route) =>
      [web, api].includes(new URL(route.request().url()).origin)
        ? route.continue()
        : route.abort(),
    );
    page.setDefaultTimeout(12000);
    await page.goto(web);
    return page;
  };
  const open = async (user, pass, signup = false) => {
    const page = await start();
    if (signup)
      await page
        .getByRole("button", { name: "Create personal account" })
        .click();
    await page.getByLabel("Username").fill(user);
    await page.getByLabel("Password").fill(pass);
    await page
      .getByRole("button", {
        name: signup ? "Create account and continue" : "Sign in",
      })
      .click();
    await page.locator("nav").waitFor();
    return page;
  };
  const visit = (page, label) =>
    page.locator("nav").getByText(label, { exact: true }).click();
  const session = (page, path) =>
    page.evaluate(async (url) => {
      const res = await fetch(url, { credentials: "include" });
      return res.status;
    }, api + path);
  let owner, issued;
  try {
    if (action === "--open") {
      const page = await start();
      step("本机 Mock 已打开，关闭演练窗口退出。");
      await page.waitForEvent("close", { timeout: 0 });
      return;
    }
    step("admin login");
    const admin = await open("admin", file("admin").trim());
    check((await session(admin, "/admin/control")) === 200);
    step("signup and personal Mock sync");
    let page = await open(name, password, true);
    await page.getByRole("button", { name: "Connect mock account" }).click();
    await page
      .getByRole("heading", { name: /Mock · Local simulation/ })
      .waitFor();
    check((await session(page, "/admin/control")) === 403);
    await page.close();
    step("fresh login and scoped Key");
    owner = page = await open(name, password);
    await visit(page, "API Keys");
    await page.getByRole("button", { name: "Create key" }).click();
    await page.getByPlaceholder("My integration").fill("Acceptance");
    await page.locator('input[value="mock-video"]').uncheck();
    await page.locator('input[value="mock-image"]').check();
    const issuance = page.waitForResponse(
      (r) => r.request().method() === "POST" && r.url() === api + "/admin/keys",
    );
    await page.getByText("Issue key", { exact: true }).click();
    issued = (await (await issuance).json()).id;
    const key = (await page.locator(".modal pre").innerText()).trim();
    check(key.startsWith("lg_"));
    await page.getByText("Done", { exact: true }).click();
    const models = (await call("/v1/models", key)).json();
    check(models.length === 1 && models[0].id === "mock-image");
    check(
      [403, 404].includes((await call("/v1/models/mock-audio", key)).status),
    );
    const denied = await call("/v1/generations/validate", key, {
      model: "mock-video",
      mode: "text-to-video",
      prompt: "Clouds over hills",
      duration: 3,
      resolution: "480p",
      aspect_ratio: "16:9",
    });
    check(
      denied.status === 422 && denied.json().error.code === "MODEL_UNAVAILABLE",
    );
    step("model docs and examples");
    await visit(page, "API Documentation");
    for (const lang of ["校验 Python", "校验 Node.js", "校验 cURL"]) {
      await page.getByLabel("API examples").selectOption(lang);
      await page
        .locator("pre")
        .filter({ hasText: api + "/v1/generations/validate" })
        .first()
        .waitFor();
    }
    const spec = (await call("/v1/models/mock-image/openapi.json", key)).json();
    check(spec.servers[0].url === api);
    const endpoint = models[0].schema.endpoint;
    const body =
      spec.paths[endpoint].post.requestBody.content["application/json"].examples
        .t2i.value;
    check(endpoint === "/v1/images/generations" && body.model === "mock-image");
    const valid = (await call("/v1/generations/validate", key, body)).json();
    check(valid.valid && valid.submitted === false);
    step("Playground model selection, validation and Mock video");
    await visit(page, "Playground");
    await page.getByRole("heading", { name: "Configuration" }).waitFor();
    const picker = page.getByRole("combobox", { name: "Model", exact: true });
    const pick = async (model) =>
      picker.selectOption(
        await picker
          .locator("option")
          .filter({ hasText: model })
          .getAttribute("value"),
      );
    await pick("mock-audio");
    await page.locator("textarea[aria-label=text]").fill("Hello");
    await page.getByText("Validate locally", { exact: true }).click();
    await page
      .getByText(/Local validation passed/)
      .first()
      .waitFor();
    await pick("mock-video");
    await page.locator("textarea").fill("Clouds over hills");
    await page.getByRole("button", { name: "Generate", exact: true }).click();
    await page.locator("video").waitFor({ timeout: 30000 });
    step("API image, cross-tenant denial, signed download");
    const result = await call(endpoint, key, body);
    check(result.status === 202);
    const path = endpoint + "/" + result.json().id;
    check([403, 404].includes(await session(admin, path)));
    async function download() {
      for (let n = 0; n < 40; n++) {
        const job = (await call(path, key)).json();
        if (job.status === "succeeded") {
          const url = new URL(job.output.url);
          check(url.origin === api && url.pathname.startsWith("/files/"));
          const res = await call(url.pathname + url.search);
          check(
            res.status === 200 && res.data.subarray(1, 4).toString() === "PNG",
          );
          check((await call(url.pathname)).status >= 400);
          return;
        }
        await delay(500);
      }
      throw Error("timeout");
    }
    await download();
    if (action === "--mock-restart") {
      step("stop and resume isolated project");
      const stop = spawnSync("bash", ["scripts/stack.sh", "stop"], {
        env: { ...process.env, STACK_PROJECT: project, STACK_MODE: "mock" },
      });
      check(stop.status === 0);
      const restart = spawnSync("make", ["install"], {
        input: suffix + "\ny\n1\n",
      });
      check(restart.status === 0 && file("root.crt") === ca);
      await download();
      owner = page = await open(name, password);
    }
    step("revoke and verify");
    await visit(page, "API Keys");
    page.once("dialog", (d) => d.accept());
    await page.getByText("Revoke", { exact: true }).first().click();
    for (let i = 0; i < 20; i++) {
      if ((await call("/v1/models", key)).status === 401) {
        issued = null;
        console.log("PASS isolated Mock");
        return;
      }
      await delay(250);
    }
    throw Error("revoke");
  } finally {
    if (issued && owner) {
      // Best effort, only the newly created key, never a user's existing key.
      const revoked = await owner
        .evaluate(
          async ({ api, issued }) => {
            const me = await (
              await fetch(api + "/admin/me", { credentials: "include" })
            ).json();
            return (
              await fetch(api + "/admin/keys/" + issued, {
                method: "DELETE",
                credentials: "include",
                headers: { "X-CSRF": me.csrf },
              })
            ).ok;
          },
          { api, issued },
        )
        .catch(() => false);
      if (!revoked)
        console.error("临时 Key 未确认撤销，请停止该隔离实例并检查。");
    }
    await browser.close();
  }
}
main().catch((e) => {
  console.error(
    "FAIL",
    stage,
    e.name,
    e.stack?.match(/acceptance\.mjs:\d+/g)?.[0] || "",
  );
  process.exitCode = 1;
});
