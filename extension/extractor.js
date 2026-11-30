/* Reads posts from an X timeline page that is ALREADY on screen. One file, used by two things:
 *   - the Chrome extension (content script), and
 *   - the logged-in browser collector (tools/swing-collector), which injects it with Playwright.
 * It only reads the page. It never clicks, scrolls, posts, likes or follows. X changes its markup now and then; every lookup below has a
 * fallback, and anything it cannot read confidently is skipped rather than guessed.
 */
(function (root) {
  "use strict";
  var STATUS = /^\/([A-Za-z0-9_]{1,15})\/status\/(\d+)/;

  function textOf(node) {
    var out = "";
    (function walk(n) {
      for (var c = n.firstChild; c; c = c.nextSibling) {
        if (c.nodeType === 3) out += c.data;
        else if (c.nodeType === 1) {
          var tag = c.tagName;
          if (tag === "IMG") out += c.getAttribute("alt") || "";
          else if (tag === "BR") out += "\n";
          else walk(c);
        }
      }
    })(node);
    return out.replace(/[ \t ]+/g, " ").replace(/\n{3,}/g, "\n\n").trim();
  }

  function statusLink(article) {
    var links = article.querySelectorAll('a[href*="/status/"]');
    for (var i = 0; i < links.length; i++) {
      if (links[i].querySelector("time[datetime]")) return links[i];
    }
    return null;
  }

  function extractOne(article, skipped) {
    var link = statusLink(article);
    if (!link) { skipped.no_link++; return null; }
    var href = link.getAttribute("href") || "";
    var m = STATUS.exec(href.replace(/^https?:\/\/[^/]+/, ""));
    if (!m) { skipped.no_link++; return null; }
    var time = link.querySelector("time[datetime]").getAttribute("datetime");
    var promoted = article.querySelector('[data-testid="placementTracking"]');
    if (!promoted) {
      var nameBox = article.querySelector('[data-testid="User-Name"]');
      if (nameBox) {
        var spans = nameBox.querySelectorAll("span");
        for (var i = 0; i < spans.length; i++) if (spans[i].children.length === 0 && spans[i].textContent.trim() === "Ad") promoted = spans[i];
      }
    }
    if (promoted) { skipped.ads++; return null; }
    var textEl = article.querySelector('[data-testid="tweetText"]');
    var text = textEl ? textOf(textEl) : "";
    var hasImage = !!article.querySelector('[data-testid="tweetPhoto"], [data-testid="videoPlayer"], [data-testid="card.wrapper"]');
    if (!text) { skipped.no_text++; return null; }
    var nameEl = article.querySelector('[data-testid="User-Name"] span');
    var ctx = article.querySelector('[data-testid="socialContext"]');
    var ctxText = ctx ? ctx.textContent : "";
    var isRepost = /repost|retweet/i.test(ctxText);
    var inner = article.innerText || article.textContent || "";
    return {
      platform: "x",
      post_id: m[2],
      handle: m[1].toLowerCase(),
      display_name: nameEl ? nameEl.textContent.trim().slice(0, 80) : "",
      posted_at: time,
      text: text,
      url: "https://x.com/" + m[1] + "/status/" + m[2],
      has_image: hasImage,
      is_repost: isRepost,
      repost_by: isRepost ? ctxText.replace(/\s*(reposted|retweeted).*/i, "").trim() : "",
      is_reply: /^\s*Replying to /m.test(inner)
    };
  }

  function extractTweets(doc) {
    var skipped = { no_link: 0, ads: 0, no_text: 0 };
    var seen = {}, out = [];
    var articles = (doc || root.document).querySelectorAll('article[data-testid="tweet"]');
    for (var i = 0; i < articles.length; i++) {
      var p = extractOne(articles[i], skipped);
      if (p && !seen[p.post_id]) { seen[p.post_id] = 1; out.push(p); }
    }
    extractTweets.lastSkipped = skipped;
    extractTweets.lastArticles = articles.length;
    return out;
  }

  /* Why a page has no posts: used by the collector to stop politely instead of retrying. */
  function detectBlock(doc, url) {
    var path = ((url || "").replace(/^https?:\/\/[^/]+/, "")) || "";
    var body = ((doc || root.document).body || { innerText: "" }).innerText || "";
    if (/^\/(i\/flow\/login|login)/.test(path)) return "login_required";
    if (/rate limit exceeded|too many requests/i.test(body)) return "rate_limited";
    if (/your account (is )?(suspended|locked)|account (has been )?(suspended|locked)|temporarily restricted|unusual activity|confirm you.?re (a )?human|are you a robot|verify (it'?s|that you)|authenticate your account/i.test(body)) return "challenge";
    if (/something went wrong|try reloading/i.test(body)) return "error_page";
    return null;
  }

  var api = { extractTweets: extractTweets, detectBlock: detectBlock, version: 1 };
  root.QLExtract = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof window !== "undefined" ? window : globalThis);
