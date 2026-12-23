import { chromium } from "playwright";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
const b = await chromium.launch({ channel: process.env.BROWSER || "chrome" });
const p = await b.newPage({ viewport: { width: 1024, height: 576 } });
await p.goto(pathToFileURL(resolve("../fixtures/boat.svg")).href);
await p.screenshot({ path: "../.local/boat.png" });
await b.close();
