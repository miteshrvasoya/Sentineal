/* Content script: while capture is ON, reads the posts visible on the page you are browsing and hands them to the background worker.
 * It never scrolls or clicks for you: you browse, it reads. */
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
})();
