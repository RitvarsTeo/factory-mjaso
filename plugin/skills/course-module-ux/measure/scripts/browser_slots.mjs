/*
 * browser_slots.mjs - the Node side of the ONE computer-wide pool of hidden browsers (2.57.0).
 *
 *     import { takeSlot } from './browser_slots.mjs';
 *     const release = await takeSlot();      // waits for a free slot; freed by release() or when the process exits
 *
 * The same lock files and rules as course-factory/scripts/browser_slots.py (read its header): %TEMP%\cf_browser_slots\
 * slot_N.lock made with exclusive create, holding the PID; touched every 20 s while held; reclaimed when its PID is not
 * running or it was not touched for 5 minutes. CF_BROWSER_SLOTS sets how many (default a quarter of the cores, 2-8),
 * CF_BROWSER_SLOT_DIR the folder. Who waits leaves a ticket (wait_*.q) and is served in the order of the tickets, as there.
 */
import { appendFileSync, closeSync, existsSync, mkdirSync, openSync, readFileSync, readdirSync, statSync, unlinkSync, utimesSync, writeSync } from 'node:fs';
import { availableParallelism, cpus, tmpdir } from 'node:os';
import { join } from 'node:path';

const HEARTBEAT = 20000, STALE = 300000, SHORT_AHEAD = 120000, TICKET_OLD = 30000;
let ticketNo = 0;

export function slotCount() {
  const want = parseInt(process.env.CF_BROWSER_SLOTS || '0', 10) || 0;
  const cores = typeof availableParallelism === 'function' ? availableParallelism() : cpus().length;
  // 2.62.1: a quarter of the cores, at least 2, at most 8 - the same rule as browser_slots.py count() (measured there)
  return Math.max(1, want || Math.min(8, Math.max(2, Math.floor((cores || 2) / 4))));
}

export function slotFolder() {
  const d = process.env.CF_BROWSER_SLOT_DIR || join(tmpdir(), 'cf_browser_slots');
  mkdirSync(d, { recursive: true });
  return d;
}

function alive(pid) {
  if (!(pid > 0)) return false;
  if (pid === process.pid) return true;
  try { process.kill(pid, 0); return true; } catch (e) { return e.code === 'EPERM'; }
}

function stale(path) {
  let st;
  try { st = statSync(path); } catch { return false; }
  const age = Date.now() - st.mtimeMs;
  let pid = 0;
  try { pid = parseInt(readFileSync(path, 'ascii').trim().split(/\s+/)[0], 10) || 0; } catch {}
  return age > STALE || (age > 2000 && !alive(pid));
}

function reclaim(d, path) {
  const guard = join(d, 'reclaim.lock');
  try { if (Date.now() - statSync(guard).mtimeMs > 30000) unlinkSync(guard); } catch {}
  try { closeSync(openSync(guard, 'wx')); } catch { return; }
  try { if (stale(path)) unlinkSync(path); } catch {}
  finally { try { unlinkSync(guard); } catch {} }
}

function take(d, n) {
  const start = Math.floor(Math.random() * n);
  for (let k = 0; k < n; k++) {
    const path = join(d, `slot_${(start + k) % n}.lock`);
    let fd;
    try { fd = openSync(path, 'wx'); } catch (e) {
      if (e.code === 'EEXIST' && stale(path)) reclaim(d, path);
      continue;
    }
    try { writeSync(fd, `${process.pid}\n`); } finally { closeSync(fd); }
    return path;
  }
  return null;
}

/** everybody who waits, the first in line first (browser_slots.py, tickets) */
function tickets(d) {
  const out = [];
  let names = [];
  try { names = readdirSync(d); } catch {}
  for (const f of names) {
    const m = /^wait_(\d+)_(\d+)_(\d+)_(\d+)\.q$/.exec(f);
    if (!m) continue;
    let age;
    try { age = Date.now() - statSync(join(d, f)).mtimeMs; } catch { continue; }
    if (age > TICKET_OLD || (age > 2000 && !alive(+m[3]))) { try { unlinkSync(join(d, f)); } catch {} continue; }
    out.push({ place: +m[1], slots: +m[2], f });
  }
  return out.sort((a, b) => a.place - b.place || a.slots - b.slots || (a.f < b.f ? -1 : 1));
}

/** may this one take a slot now? (browser_slots.py, _my_turn) */
function myTurn(d, n, mine = '') {
  const line = tickets(d);
  if (!line.length || line[0].f === mine) return true;
  const free = [];
  for (let k = 0; k < n; k++) { const p = join(d, `slot_${k}.lock`); if (!existsSync(p) || stale(p)) free.push(k); }
  let ahead = 0;
  for (const t of line) { if (t.f === mine) break; if (free.some(k => k < t.slots)) ahead++; }
  return ahead < free.length;
}

/** waits for a slot of the computer's pool; returns release() - also run when the process exits. short: a job of a few
 *  seconds that others wait for stands further forward in the queue */
export async function takeSlot(waitNote, { short = false } = {}) {
  const d = slotFolder(), n = slotCount(), t0 = Date.now();
  let path = myTurn(d, n) ? take(d, n) : null, pause = 50, said = false;
  if (!path) {
    const place = String(t0 - (short ? SHORT_AHEAD : 0)).padStart(13, '0');
    const ticket = `wait_${place}_${n}_${process.pid}_${ticketNo++}.q`, file = join(d, ticket);
    const touch = () => { try { closeSync(openSync(file, 'a')); const t = new Date(); utimesSync(file, t, t); } catch {} };
    const gone = () => { try { unlinkSync(file); } catch {} };
    let touched = Date.now();
    touch();
    process.on('exit', gone);
    while (!path) {
      await new Promise(r => setTimeout(r, pause + Math.random() * pause));
      pause = Math.min(300, pause * 1.5);
      if (waitNote && !said && Date.now() - t0 > 10000) { said = true; waitNote((Date.now() - t0) / 1000); }
      if (Date.now() - touched > 5000) { touch(); touched = Date.now(); }
      if (myTurn(d, n, ticket)) path = take(d, n);
    }
    process.off('exit', gone);
    gone();
  }
  const waited = Date.now() - t0;                    // the queue's time is given back to the tool's limit (browser_slots.py, run_tree)
  if (process.env.CF_WAIT_LOG && waited > 1000) { try { appendFileSync(process.env.CF_WAIT_LOG, `${(t0 / 1000).toFixed(1)} ${(Date.now() / 1000).toFixed(1)}\n`); } catch {} }
  const beat = setInterval(() => { try { const t = new Date(); utimesSync(path, t, t); } catch {} }, HEARTBEAT);
  beat.unref();
  let done = false;
  const release = () => {
    if (done) return; done = true;
    clearInterval(beat);
    try { unlinkSync(path); } catch {}
  };
  process.on('exit', release);
  return release;
}
