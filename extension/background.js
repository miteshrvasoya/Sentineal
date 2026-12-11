/* Background worker: posts captured batches to the local QuantLens API (default http://127.0.0.1:8000) and keeps simple counters. */
"use strict";
function settings() {
  return new Promise(function (res) {
    chrome.storage.local.get(["api", "token", "total", "new", "last", "error"], function (v) { res(v); });
  });
}

// Posts seen on an X SEARCH page go to the IPO module (it keeps only posts about IPOs it knows); everything else goes to swing calls.
function route(sender) {
  try { return new URL(sender.tab.url).pathname.indexOf("/search") === 0 ? "/ipo/ingest" : "/swing/ingest"; } catch (e) { return "/swing/ingest"; }
}

chrome.runtime.onMessage.addListener(function (msg, _sender, reply) {
  if (msg && msg.type === "posts") {
    settings().then(function (s) {
      var api = (s.api || "http://127.0.0.1:8000").replace(/\/$/, "");
      var headers = { "Content-Type": "application/json" };
      if (s.token) headers["X-QL-Token"] = s.token;
      return fetch(api + route(_sender), { method: "POST", headers: headers, body: JSON.stringify({ source: "extension", items: msg.posts }) })
        .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
        .then(function (r) {
          if (!r.ok) throw new Error(typeof r.j.detail === "string" ? r.j.detail : "the app refused the posts");
          chrome.storage.local.set({ total: (s.total || 0) + msg.posts.length, new: (s.new || 0) + (r.j.new || 0), last: Date.now(), error: "" });
          chrome.action.setBadgeText({ text: String((s.new || 0) + (r.j.new || 0)) });
        })
        .catch(function (e) {
          chrome.storage.local.set({ error: "Could not reach QuantLens: " + e.message + " (is the app running on this computer?)" });
          chrome.action.setBadgeText({ text: "!" });
        });
    });
    reply({ ok: true });
  }
  return true;
});


// ---------------- Browser sync ----------------
// Every few minutes, if you switched it on, ask the app whether a page is due. The app applies the same limits as its other collector
// (30 minutes apart in market hours, back-off after any block). A due page is opened in a background tab of THIS browser, so it uses the X
// login you already have, is read once, and the tab is closed.
var busy = false;
function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
function conf() {
  return new Promise(function (res) { chrome.storage.local.get(["api", "token", "sync"], function (v) { res(v); }); });
}
function call(s, path, opts) {
  var api = (s.api || "http://127.0.0.1:8000").replace(/\/$/, "");
  var headers = { "Content-Type": "application/json" };
  if (s.token) headers["X-QL-Token"] = s.token;
  return fetch(api + path, Object.assign({ headers: headers }, opts || {})).then(function (r) {
    return r.json().then(function (j) { if (!r.ok) throw new Error(typeof j.detail === "string" ? j.detail : "app refused"); return j; });
  });
}
function status(text) { chrome.storage.local.set({ syncStatus: text, syncAt: Date.now() }); }
function loaded(tabId, ms) {
  return new Promise(function (res, rej) {
    var t0 = Date.now();
    (function tick() {
      chrome.tabs.get(tabId, function (t) {
        if (chrome.runtime.lastError || !t) return rej(new Error("tab closed"));
        if (t.status === "complete") return res();
        if (Date.now() - t0 > ms) return rej(new Error("page did not load"));
        setTimeout(tick, 500);
      });
    })();
  });
}
function ask(tabId, msg) {
  return new Promise(function (res, rej) {
    var tries = 0;
    (function go() {
      chrome.tabs.sendMessage(tabId, msg, function (r) {
        if (chrome.runtime.lastError || !r) { if (++tries > 20) return rej(new Error("page not readable")); return setTimeout(go, 1000); }
        res(r);
      });
    })();
  });
}
async function poll() {
  if (busy) return;
  var s = await conf();
  if (!s.sync) return;
  busy = true;
  try {
    var nx = await call(s, "/swing/browser/next");
    if (!nx.task) { status(nx.reason || "Nothing due."); return; }
    var task = nx.task, tab = null, res;
    status("Reading " + (task.kind === "ipo" ? task.ipo : "your List") + "...");
    try {
      tab = await chrome.tabs.create({ url: task.url, active: false });
      await loaded(tab.id, 45000);
      res = await ask(tab.id, { type: "autorun", scrolls: task.scrolls, max: task.max_posts, allow_empty: task.kind === "ipo" });
    } catch (e) {
      res = { ok: false, blocked: true, reason: "navigation_failed", posts: [], seen: 0 };
    }
    if (tab) chrome.tabs.remove(tab.id, function () { void chrome.runtime.lastError; });
    var out = await call(s, "/swing/browser/report", { method: "POST", body: JSON.stringify({ task_id: task.id, ok: !!res.ok, blocked: !!res.blocked, reason: res.reason || null, detail: res.detail || null, seen: res.seen || 0, posts: res.posts || [] }) });
    status(out.message || ("Read " + (res.seen || 0) + " posts, " + (out.new || 0) + " new."));
  } catch (e) {
    status("Could not reach QuantLens: " + e.message);
  } finally { busy = false; }
}
chrome.alarms.create("ql-sync", { periodInMinutes: 2 });
chrome.alarms.onAlarm.addListener(function (a) { if (a.name === "ql-sync") poll(); });
chrome.runtime.onMessage.addListener(function (msg, _sender, reply) {
  if (msg && msg.type === "poll-now") { poll().then(function () { reply({ ok: true }); }); return true; }
  return false;
});
