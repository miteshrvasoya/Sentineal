/* Proves that one server crashing does not stop the other, and that Ctrl+C stops everything. Run: make dev-check */
const { spawn } = require("child_process");
const path = require("path");

const fail = [];
const ok = (c, m) => { if (!c) fail.push(m); console.log(`${c ? "ok  " : "FAIL"} ${m}`); };
const alive = (pid) => {
  try { process.kill(pid, 0); } catch { return false; }
  try { return !/^State:\s+Z/m.test(require("fs").readFileSync(`/proc/${pid}/status`, "utf8")); } catch { return true; }      // a zombie is already dead
};
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

(async () => {
  const env = {
    ...process.env,
    QL_DEV_BACKOFF_BASE_MS: "150",
    QL_DEV_API_CMD: `node -e "console.log('api up');setTimeout(()=>process.exit(1),300)"`,                         // crashes over and over
    QL_DEV_WEB_CMD: `node -e "console.log('web pid '+process.pid);setInterval(()=>{},1000)"`,                      // stays up
  };
  const p = spawn("node", [path.join(__dirname, "dev.cjs")], { env, stdio: ["ignore", "pipe", "pipe"] });
  let out = "";
  p.stdout.on("data", (d) => (out += d));
  await sleep(4000);
  const apiStarts = (out.match(/\[api\] starting/g) || []).length;
  const webStarts = (out.match(/\[web\] starting/g) || []).length;
  const webPid = Number((out.match(/web pid (\d+)/) || [])[1]);
  ok(apiStarts >= 3, `the crashing server is restarted by itself (${apiStarts} starts in 4s)`);
  ok(webStarts === 1 && /web pid/.test(out) && !/\[web\] exited/.test(out), "the other server was never restarted or stopped");
  ok(webPid && alive(webPid), "the other server process is still alive after the first one crashed repeatedly");
  ok(/The other server keeps running/.test(out), "the message tells you the other server keeps running");
  p.kill("SIGINT");
  const t0 = Date.now();
  await new Promise((r) => p.on("exit", r));
  ok(Date.now() - t0 < 6000, `Ctrl+C stops the runner promptly (${Date.now() - t0} ms)`);
  await sleep(300);
  ok(!alive(webPid), "Ctrl+C also stopped the server it was running");
  if (fail.length) { console.log(`\n${fail.length} check(s) failed\n${out}`); process.exit(1); }
  console.log("\ndev-check OK");
})();
