/* Content script: while capture is ON, reads the posts visible on the page you are browsing and hands them to the background worker.
 * While you browse it only reads. (Browser sync, below, is the one case where it scrolls, in a tab the extension opened itself.) */
(function () {
  "use strict";
  var enabled = false, only = [], sent = {}, timer = null;

  function load() {
    chrome.storage.local.get(["enabled", "only"], function (v) {
      enabled = !!v.enabled;
      only = (v.only || "").split(/[,\s]+/).map(function (s) { return s.replace(/^@/, "").toLowerCase(); }).filter(Boolean);
      if (enabled) schedule();
    });
  }
  chrome.storage.onChanged.addListener(load);

  function scan() {
    timer = null;
    if (!enabled || !window.QLExtract) return;
    var posts = window.QLExtract.extractTweets(document).filter(function (p) {
      return !sent[p.post_id] && (only.length === 0 || only.indexOf(p.handle) >= 0);
    });
    if (!posts.length) return;
    posts.forEach(function (p) { sent[p.post_id] = 1; });
    chrome.runtime.sendMessage({ type: "posts", posts: posts });
  }

  function schedule() { if (!timer) timer = setTimeout(scan, 1500); }

  new MutationObserver(function () { if (enabled) schedule(); }).observe(document.documentElement, { childList: true, subtree: true });
  load();

  // ---- Browser sync: the background worker opens this page in a tab on a schedule and asks for one polite read ----
  // It scrolls a few screens at an ordinary pace and reads what is there. It stops at the first sign of a login wall, rate limit or challenge.
  function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
  function waitForPost(ms) {
    return new Promise(function (res) {
      var t0 = Date.now();
      (function tick() {
        if (document.querySelector('article[data-testid="tweet"]')) return res(true);
        if (Date.now() - t0 > ms) return res(false);
        setTimeout(tick, 400);
      })();
    });
  }
  async function autorun(msg) {
    var t0 = Date.now(), posts = {}, blocked = null, detail = null, i = 0, max = msg.max || 100, scrolls = msg.scrolls || 5;
    if (!window.QLExtract) return { ok: false, blocked: true, reason: "extractor_missing", posts: [], seen: 0 };
    await sleep(1500);
    for (; i <= scrolls; i++) {
      blocked = window.QLExtract.detectBlock(document, location.href);
      if (blocked) break;
      if (i === 0 && msg.allow_empty && /no results for/i.test(document.body.innerText || "") && !document.querySelector('article[data-testid="tweet"]')) break;   // X itself says: nothing found
      await waitForPost(i === 0 ? 20000 : 4000);
      blocked = window.QLExtract.detectBlock(document, location.href);
      if (blocked) break;
      var got = window.QLExtract.extractTweets(document);
      got.forEach(function (p) { posts[p.post_id] = p; });
      if (i === 0 && got.length === 0) { blocked = "no_posts"; detail = location.pathname + " articles=" + document.querySelectorAll('article[data-testid="tweet"]').length; break; }
      if (Object.keys(posts).length >= max || i === scrolls) break;
      window.scrollBy(0, Math.round(window.innerHeight * 0.8));
      await sleep(1500 + Math.random() * 2000);
    }
    var list = Object.keys(posts).map(function (k) { return posts[k]; }).slice(0, max);
    return { ok: !blocked, blocked: !!blocked, reason: blocked, detail: detail, posts: list, seen: list.length, scrolls: i, duration_ms: Date.now() - t0 };
  }
  chrome.runtime.onMessage.addListener(function (msg, _sender, reply) {
    if (msg && msg.type === "autorun") { autorun(msg).then(reply); return true; }
    return false;
  });
})();
