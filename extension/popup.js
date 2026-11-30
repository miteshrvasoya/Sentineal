"use strict";
var $ = function (id) { return document.getElementById(id); };
function render(v) {
  $("enabled").checked = !!v.enabled;
  $("state").textContent = v.enabled ? "ON" : "OFF";
  $("state").className = v.enabled ? "on" : "off";
  $("only").value = v.only || "";
  $("api").value = v.api || "http://127.0.0.1:8000";
  $("token").value = v.token || "";
  $("stats").firstChild.textContent = "Sent " + (v.total || 0) + " posts, " + (v.new || 0) + " were new" + (v.last ? " (last " + new Date(v.last).toLocaleTimeString() + ")" : "") + ".";
  $("err").textContent = v.error || "";
}
chrome.storage.local.get(null, render);
["enabled", "only", "api", "token"].forEach(function (id) {
  $(id).addEventListener("change", function () {
    var o = {};
    o.enabled = $("enabled").checked; o.only = $("only").value; o.api = $("api").value; o.token = $("token").value;
    chrome.storage.local.set(o, function () { chrome.storage.local.get(null, render); });
  });
});
