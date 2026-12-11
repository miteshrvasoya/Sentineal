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
