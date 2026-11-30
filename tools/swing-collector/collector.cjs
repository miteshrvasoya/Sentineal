#!/usr/bin/env node
/* Logged-in browser collector for X (read-only).
 *
 *   node collector.cjs login   --profile DIR [--chrome PATH]
 *       Opens a VISIBLE Chrome window with a dedicated profile. YOU log in (including any 2FA). The app never sees your password.
 *       Close the window (or reach your home timeline) when done: the session cookies stay in DIR, which you should treat like a password.
 *
 *   node collector.cjs collect --profile DIR --url LIST_URL [--max 150] [--scrolls 8] [--headless] [--chrome PATH]
 *       Opens the same profile, loads ONE page (your private List), scrolls a few screens at ordinary human pace, reads the posts with
 *       extension/extractor.js and prints one JSON object. It never clicks, likes, follows, reposts or posts.
 *       It STOPS immediately and reports `blocked` on a login wall, rate limit, challenge or error page. It never tries to get around any of them
 *       and does not disguise itself as anything other than the browser it is.
 */
const fs = require("fs");
const path = require("path");

const args = process.argv.slice(2);
const cmd = args[0];
const opt = (name, def) => { const i = args.indexOf(`--${name}`); return i >= 0 && args[i + 1] && !args[i + 1].startsWith("--") ? args[i + 1] : def; };
const flag = (name) => args.includes(`--${name}`);
const EXTRACTOR = fs.readFileSync(path.join(__dirname, "..", "..", "extension", "extractor.js"), "utf8");
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const human = (lo, hi) => sleep(lo + Math.random() * (hi - lo));          // ordinary reading pace between screens

function out(obj) { process.stdout.write(JSON.stringify(obj) + "\n"); }

async function launch(profile, headless, chrome) {
  let chromium;
  try { ({ chromium } = require("playwright")); } catch (e) { out({ ok: false, error: "playwright_missing", detail: "Run: make swing-install" }); process.exit(0); }
  const base = { headless, viewport: { width: 1280, height: 900 } };
  fs.mkdirSync(profile, { recursive: true });
  if (chrome) return chromium.launchPersistentContext(profile, { ...base, executablePath: chrome });
  try { return await chromium.launchPersistentContext(profile, { ...base, channel: "chrome" }); }      // the Chrome you already have installed
  catch (e) { return chromium.launchPersistentContext(profile, base); }                                  // else Playwright's own Chromium
}

async function inject(page) {
  await page.evaluate(EXTRACTOR);
}

async function login() {
  const profile = opt("profile");
  if (!profile) { out({ ok: false, error: "usage" }); return; }
  const ctx = await launch(profile, false, opt("chrome"));
  const page = ctx.pages()[0] || (await ctx.newPage());
  await page.goto(opt("start", "https://x.com/i/flow/login"), { waitUntil: "domcontentloaded" }).catch(() => {});
  console.error("A Chrome window is open. Log in to X there (use your secondary account). The window closes by itself once you reach your home timeline, or you can close it.");
  const t0 = Date.now();
  let done = false;
  ctx.on("close", () => { done = true; });
  while (!done && Date.now() - t0 < 15 * 60 * 1000) {
    const url = page.url();
    if (/^https:\/\/(x|twitter)\.com\/home/.test(url)) { await sleep(2500); break; }
    await sleep(1000);
  }
  fs.writeFileSync(path.join(profile, ".ql-login"), new Date().toISOString());
  await ctx.close().catch(() => {});
  out({ ok: true, logged_in_marker: true });
}

async function collect() {
  const profile = opt("profile"), url = opt("url");
  if (!profile || !url) { out({ ok: false, error: "usage" }); return; }
  const max = parseInt(opt("max", "150"), 10), scrolls = parseInt(opt("scrolls", "8"), 10);
  const t0 = Date.now();
  const ctx = await launch(profile, flag("headless"), opt("chrome"));
  const page = ctx.pages()[0] || (await ctx.newPage());
  const posts = new Map();
  let blocked = null, i = 0;
  try {
    await page.goto(url, { waitUntil: "domcontentloaded", timeout: 45000 });
    for (; i <= scrolls; i++) {
      if (i === 0) await sleep(1500);                                          // let the page settle, then check for walls BEFORE waiting for posts
      await inject(page);
      blocked = await page.evaluate(`window.QLExtract.detectBlock(document, location.href)`);
      if (blocked) break;
      await page.waitForSelector('article[data-testid="tweet"]', { timeout: i === 0 ? 20000 : 4000 }).catch(() => {});
      blocked = await page.evaluate(`window.QLExtract.detectBlock(document, location.href)`);
      if (blocked) break;
      const got = await page.evaluate(`window.QLExtract.extractTweets(document)`);
      for (const p of got) posts.set(p.post_id, p);
      if (i === 0 && got.length === 0) { blocked = "no_posts"; break; }
      if (posts.size >= max || i === scrolls) break;
      await page.evaluate(() => window.scrollBy(0, Math.round(window.innerHeight * 0.8)));
      await human(1500, 3500);
    }
  } catch (e) {
    blocked = blocked || "navigation_failed";
    var detail = String(e && e.message || e).slice(0, 200);
  }
  await ctx.close().catch(() => {});
  const list = Array.from(posts.values()).slice(0, max);
  out({ ok: !blocked, blocked: !!blocked, reason: blocked, detail: detail || null, posts: list, seen: posts.size, scrolls: i, duration_ms: Date.now() - t0 });
}

(async () => {
  try {
    if (cmd === "login") await login();
    else if (cmd === "collect") await collect();
    else { out({ ok: false, error: "usage", detail: "login | collect" }); }
  } catch (e) {
    out({ ok: false, error: "crashed", detail: String(e && e.message || e).slice(0, 300) });
  }
  process.exit(0);
})();
