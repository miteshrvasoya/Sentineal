// Loads the REAL extension into a real (headed) Chromium and lets its browser-sync poll a fake QuantLens server.
// usage: node ext_sync_e2e.cjs <extension_dir> <user_data_dir> <api_base> <chrome_path>
const { chromium } = require("playwright");
const [ext, dir, api, chrome] = process.argv.slice(2);
(async () => {
  const ctx = await chromium.launchPersistentContext(dir, { headless: false, executablePath: chrome || undefined,
    args: [`--disable-extensions-except=${ext}`, `--load-extension=${ext}`, "--no-sandbox"] });
  let sw = ctx.serviceWorkers()[0];
  if (!sw) sw = await ctx.waitForEvent("serviceworker", { timeout: 15000 });
  await sw.evaluate((api) => new Promise((r) => chrome.storage.local.set({ sync: true, api }, r)), api);
  const t0 = Date.now();
  await sw.evaluate(() => poll());
  const tabsAfter = ctx.pages().filter((p) => /127\.0\.0\.1/.test(p.url())).length;
  const status = await sw.evaluate(() => new Promise((r) => chrome.storage.local.get(["syncStatus"], (v) => r(v.syncStatus))));
  console.log(JSON.stringify({ ok: true, ms: Date.now() - t0, tabsAfter, status }));
  await ctx.close();
  process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ ok: false, error: String(e && e.message || e) })); process.exit(0); });
