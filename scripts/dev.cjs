#!/usr/bin/env node
/* `make dev`: runs the backend and the frontend side by side, each under its own supervisor.
 *
 * Why not `make -j2 backend frontend`? There, the two servers are tied together: when one of them exits for any reason (the backend
 * crashes while reloading after an edit, a port is briefly busy, a bad import), make treats it as a failure and the other one stops
 * too. Here each server is restarted on its own, with a growing pause, and the other keeps running. Ctrl+C stops both cleanly.
 *
 * Cross-platform (Windows, macOS, Linux), no dependencies. Test hooks: QL_DEV_API_CMD, QL_DEV_WEB_CMD, QL_DEV_BACKOFF_BASE_MS.
 */
const { spawn, spawnSync } = require("child_process");
const path = require("path");

const ROOT = path.resolve(__dirname, "..");
const isWin = process.platform === "win32";
const BASE = Number(process.env.QL_DEV_BACKOFF_BASE_MS || 1000);
const STABLE_MS = 30_000;
const color = (n, s) => (process.stdout.isTTY ? `\x1b[${n}m${s}\x1b[0m` : s);

const services = [
  { name: "api", tint: 36, cwd: path.join(ROOT, "backend"), cmd: process.env.QL_DEV_API_CMD || "uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload --reload-dir app" },
  { name: "web", tint: 35, cwd: path.join(ROOT, "frontend"), cmd: process.env.QL_DEV_WEB_CMD || "npm run dev" },
];
let stopping = false;

function log(svc, text) {
  const tag = color(svc ? svc.tint : 33, `[${svc ? svc.name : "dev"}]`);
  for (const line of String(text).split(/\r?\n/)) if (line.length) process.stdout.write(`${tag} ${line}\n`);
}

function killTree(child, signal = "SIGTERM") {
  if (!child || child.exitCode !== null || child.pid === undefined) return;
  try {
    if (isWin) spawnSync("taskkill", ["/pid", String(child.pid), "/T", "/F"], { stdio: "ignore" });
    else process.kill(-child.pid, signal);                      // the whole process group: uvicorn's reloader, npm and next
  } catch { /* already gone */ }
}

function start(svc) {
  if (stopping) return;
  svc.starts = (svc.starts || 0) + 1;
  svc.startedAt = Date.now();
  log(svc, `starting (${svc.starts === 1 ? "first start" : `restart #${svc.starts - 1}`}): ${svc.cmd}`);
  const child = spawn(svc.cmd, { cwd: svc.cwd, shell: true, detached: !isWin, stdio: ["ignore", "pipe", "pipe"], env: process.env });
  svc.child = child;
  child.stdout.on("data", (d) => log(svc, d));
  child.stderr.on("data", (d) => log(svc, d));
  child.on("error", (e) => log(svc, `could not start: ${e.message}`));
  child.on("exit", (code, sig) => {
    killTree(child, "SIGKILL");                                  // sweep up any leftover children of this service
    if (stopping) return;
    const ranFor = Date.now() - svc.startedAt;
    svc.failures = ranFor > STABLE_MS ? 1 : (svc.failures || 0) + 1;
    const wait = Math.min(BASE * 2 ** (svc.failures - 1), 15_000);
    log(svc, `exited (${sig || `code ${code}`}) after ${(ranFor / 1000).toFixed(1)}s. The other server keeps running. Restarting in ${(wait / 1000).toFixed(1)}s...`);
    if (svc.failures >= 4 && svc.name === "api") log(svc, "The backend keeps failing to start. Common causes: a syntax error in a file you just edited, or DATABASE_URL in .env pointing at a database that is not running (try `make db-up`, or remove DATABASE_URL to use the local SQLite file).");
    if (svc.failures >= 4 && svc.name === "web") log(svc, "The frontend keeps failing to start. Common causes: port 3000 already in use, or missing packages (run `make install`).");
    svc.timer = setTimeout(() => start(svc), wait);
  });
}

function shutdown(reason) {
  if (stopping) return;
  stopping = true;
  log(null, `${reason}: stopping both servers...`);
  for (const s of services) { clearTimeout(s.timer); killTree(s.child); }
  setTimeout(() => { for (const s of services) killTree(s.child, "SIGKILL"); process.exit(0); }, 3000).unref();
  const t = setInterval(() => { if (services.every((s) => !s.child || s.child.exitCode !== null || s.child.signalCode)) { clearInterval(t); process.exit(0); } }, 150);
}

process.on("SIGINT", () => shutdown("Ctrl+C"));
process.on("SIGTERM", () => shutdown("terminated"));
if (isWin) process.on("SIGBREAK", () => shutdown("closed"));
log(null, "QuantLens dev: backend http://127.0.0.1:8000 (docs at /docs), frontend http://127.0.0.1:3000. Each restarts on its own if it stops. Ctrl+C stops both.");
services.forEach(start);
