# -*- coding: utf-8 -*-
"""factory_freeze - a course is built with one factory commit; a factory fix found mid-run waits in a queue.

    python -I factory_freeze.py pin <course> --why "<reason>" [--closes all|1,4|<file>] [--blocks-every-module "<why>"]
                                                              move the pin to the factory now in use (clean tree only)
    python -I factory_freeze.py status <course>               the pin, the factory now, and whether a build may run
    python -I factory_freeze.py stale <course>                the modules whose last build used another factory commit
    python -I factory_freeze.py queue add <course> "<finding>" --file F [--module N] [--slide sNN]
    python -I factory_freeze.py queue show <course>
    python -I factory_freeze.py queue summary <course>        the queue by file, one line a fault with its count

The pin is working_claude/FACTORY_PIN.json. build_module.py refuses to build when the factory's commit is not the pin or the
factory tree has edits not committed, unless it was started with --factory-change "<why>" (or CF_FACTORY_CHANGE set); the
reason is recorded.
Every build log and _last.json says the commit and whether the tree was dirty. The queue is working_claude/FACTORY_FIXES.md.

A move records its time, its reason and the queued findings it closes (they go to FACTORY_FIXES_DONE.md). While a job is
claimed (run_status.py) or a build is running, the move is refused: the fixes wait for the one window when every module is
between jobs. --blocks-every-module is for a fault that stops them all.
"""
from __future__ import annotations

import datetime
import difflib
import io
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PIN_FILE = "FACTORY_PIN.json"
QUEUE_FILE = "FACTORY_FIXES.md"
QUEUE_HEAD = "# Factory fixes waiting\n\n| date | finding | file | module / slide |\n|---|---|---|---|\n"
DONE_FILE = "FACTORY_FIXES_DONE.md"
DONE_HEAD = "# Factory fixes applied\n\n| date | finding | file | module / slide |\n|---|---|---|---|\n"
SAME_FAULT = 0.7                # two findings of one file this alike, numbers aside, are one fault


def _git(args, cwd=HERE):
    try:
        r = subprocess.run(["git"] + args, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    except OSError:
        return None
    return r.stdout if r.returncode == 0 else None


def factory_state(cwd=HERE):
    """(commit, dirty) of the factory tree this script sits in; (None, False) when it is not a git tree"""
    top = _git(["rev-parse", "--show-toplevel"], cwd)
    if not top:
        return None, False
    root = top.strip()
    commit = (_git(["rev-parse", "HEAD"], root) or "").strip() or None
    changes = _git(["status", "--porcelain", "--", "plugin"], root)
    return commit, bool((changes or "").strip())


def stamp(commit, dirty, why=""):
    """the line a build log opens with"""
    return "factory %s%s%s" % ((commit or "unknown")[:12], " DIRTY (edits not committed)" if dirty else "",
                               ' - factory change: "%s"' % why if why else "")


def _claude(course):
    import workspace
    return workspace.claude_path(course)


def pin_path(course):
    return os.path.join(_claude(course), PIN_FILE)


def read_pin(course):
    try:
        return json.load(io.open(pin_path(course), encoding="utf-8"))
    except (OSError, ValueError):
        return None


def write_pin(course, commit, why="", closed=(), blocks=""):
    old = read_pin(course) or {}
    moves = list(old.get("moves", []))
    if old:
        move = {"from": old.get("commit"), "to": commit, "why": why,
                "at": datetime.datetime.now().isoformat(timespec="seconds"), "closed": list(closed)}
        if blocks:
            move["blocks_every_module"] = blocks
        moves.append(move)
    data = {"commit": commit, "pinned": datetime.date.today().isoformat(), "moves": moves}
    os.makedirs(os.path.dirname(pin_path(course)), exist_ok=True)
    io.open(pin_path(course), "w", encoding="utf-8").write(json.dumps(data, indent=1))
    return data


def busy(course):
    """what is under way on the course: the jobs claimed (run_status.py; a stalled claim is no job) and the builds running"""
    import browser_slots
    import run_status
    s = run_status.read_state(course)
    run_status.release_stalled(course, s, run_status.STALL_MINUTES)
    out = ["%s claimed by %s" % (run_status.name_of(k), c["by"]) for k, c in sorted(s["claims"].items())]
    logdir = os.path.join(_claude(course), "_build")
    for n in sorted(os.listdir(logdir)) if os.path.isdir(logdir) else []:
        if not n.endswith("_running.json"):
            continue
        try:
            rec = json.load(io.open(os.path.join(logdir, n), encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if rec.get("exit") is None and rec.get("pid") and browser_slots.alive(int(rec["pid"])):
            out.append("%s is building" % n[:-len("_running.json")])
    return out


def chosen(rows, closes):
    """the queued rows a --closes names: "all", their numbers in the queue, or a file (every finding against it)"""
    closes = (closes or "").strip()
    if not closes:
        return []
    if closes == "all":
        return list(rows)
    if re.match(r"^[\d, ]+$", closes):
        nums = [int(x) for x in re.findall(r"\d+", closes)]
        wrong = [n for n in nums if not 1 <= n <= len(rows)]
        if wrong:
            raise ValueError("the queue has no finding %s" % ", ".join(map(str, wrong)))
        return [rows[n - 1] for n in sorted(set(nums))]
    hit = [r for r in rows if os.path.basename(cells(r)[2].replace("\\", "/")) == os.path.basename(closes.replace("\\", "/"))]
    if not hit:
        raise ValueError("no queued finding names the file %s" % closes)
    return hit


def move_pin(course, commit, why="", closes="", blocks=""):
    """-> (exit code, line). The first pin, or a move with its reason and the findings it closes."""
    old = read_pin(course)
    if old and old.get("commit") == commit:
        return 0, "The pin is at %s already" % commit[:12]
    if old:
        if not why.strip():
            return 1, 'Not pinned - say why the pin moves: --why "<reason>" [--closes all|1,4|<file>]'
        doing = busy(course)
        if doing and not blocks.strip():
            return 1, ("Not pinned - modules are in progress: %s. The fixes wait until every module is between jobs; a fault "
                       'that stops them all moves it now: --blocks-every-module "<why>".' % "; ".join(doing))
    try:
        closed = chosen(queue_rows(course), closes)
    except ValueError as e:
        return 1, "Not pinned - %s" % e
    write_pin(course, commit, why, closed, blocks.strip())
    if closed:
        close_rows(course, closed)
    return 0, "Pinned to %s%s" % (commit[:12], " - %d queued finding(s) closed" % len(closed) if closed else "")


def gate(course, why="", state=None):
    """(ok, message, record): may a build run? record goes into the build log and _last.json.
    A course with no pin is pinned by its first build when the tree is clean."""
    commit, dirty = state if state is not None else factory_state()
    why = why or os.environ.get("CF_FACTORY_CHANGE", "")
    record = {"commit": commit, "dirty": dirty, "change": why or None}
    if commit is None:
        return True, "", record                         # no git: nothing to compare
    pin = read_pin(course)
    problems = []
    if dirty:
        problems.append("the factory tree has edits that are not committed")
    if pin and pin.get("commit") != commit:
        problems.append("the factory is at %s, the course is pinned to %s" % (commit[:12], str(pin.get("commit"))[:12]))
    if not pin and not dirty:
        write_pin(course, commit, "first build")
    if problems and not why:
        return False, ("Stopped - " + "; ".join(problems) + ". A factory fix found mid-run goes in the queue (factory_freeze.py "
                       "queue add) and is applied between waves, then the pin moves once (factory_freeze.py pin --why). To build "
                       'anyway: --factory-change "<why>".'), record
    return True, "", record


def stale_modules(course, commit=None):
    """modules whose last build (_build/MNN_last.json) is not on the pinned commit (or says none)"""
    pin = (read_pin(course) or {}).get("commit") if commit is None else commit
    out = []
    logdir = os.path.join(_claude(course), "_build")
    names = sorted(os.listdir(logdir)) if os.path.isdir(logdir) else []
    for n in names:
        if not n.endswith("_last.json"):
            continue
        try:
            f = (json.load(io.open(os.path.join(logdir, n), encoding="utf-8")).get("factory") or {})
        except (OSError, ValueError):
            f = {}
        if pin and (f.get("commit") != pin or f.get("dirty")):
            out.append((n[:-len("_last.json")], f.get("commit")))
    return out


def queue_add(course, finding, file="", module="", slide=""):
    import run_status
    path = os.path.join(_claude(course), QUEUE_FILE)
    where = " ".join(x for x in (module, slide) if x) or "-"
    row = "| %s | %s | %s | %s |\n" % (datetime.date.today().isoformat(), finding.replace("|", "/").replace("\n", " "),
                                       file or "-", where)
    with run_status.locked(course):
        if not os.path.isfile(path):
            io.open(path, "w", encoding="utf-8").write(QUEUE_HEAD)
        io.open(path, "a", encoding="utf-8").write(row)
    return path


def close_rows(course, closed):
    """the closed findings leave the queue for the file of those applied"""
    import run_status
    path, done = os.path.join(_claude(course), QUEUE_FILE), os.path.join(_claude(course), DONE_FILE)
    with run_status.locked(course):
        left = list(closed)
        kept = []
        for line in io.open(path, encoding="utf-8").read().splitlines():
            if line in left:
                left.remove(line)
            else:
                kept.append(line)
        run_status.replace(path, "\n".join(kept) + "\n")
        if not os.path.isfile(done):
            io.open(done, "w", encoding="utf-8").write(DONE_HEAD)
        io.open(done, "a", encoding="utf-8").write("".join(r + "\n" for r in closed))


def cells(row):
    """a queue row -> [date, finding, file, module / slide]"""
    c = [x.strip() for x in row.strip().strip("|").split("|")]
    return (c + ["-"] * 4)[:4]


def summary(course):
    """the queue by file; findings of one file that differ only in their module, slide and numbers are one line"""
    def plain(text):
        return " ".join(re.sub(r"\b(?:m|s|module |slide )?\d+\w*\b|[^a-z ]", " ", text.lower()).split())

    def alike(a, b):
        """the whole text, or the opening that names the fault (agents tell the same one with different detail after it)"""
        return any(difflib.SequenceMatcher(None, x, y, autojunk=False).ratio() >= SAME_FAULT for x, y in ((a, b), (a[:90], b[:90])))

    files = {}
    for n, row in enumerate(queue_rows(course), 1):
        _, finding, file, where = cells(row)
        faults = files.setdefault(os.path.basename(file.replace("\\", "/")), [])     # agents write one file several ways
        p = plain(finding)
        same = next((f for f in faults if alike(f["plain"], p)), None)
        if not same:
            same = {"plain": p, "text": finding, "rows": [], "where": []}
            faults.append(same)
        same["rows"].append(n)
        if where != "-" and where not in same["where"]:
            same["where"].append(where)
    out = []
    for file, faults in sorted(files.items(), key=lambda kv: -sum(len(f["rows"]) for f in kv[1])):
        out.append("%s - %d finding(s), %d fault(s)" % (file, sum(len(f["rows"]) for f in faults), len(faults)))
        for f in sorted(faults, key=lambda f: -len(f["rows"])):
            out.append("  x%d  [%s]  %s%s" % (len(f["rows"]), ",".join(map(str, f["rows"])), f["text"][:200],
                                             "  (%s)" % ", ".join(f["where"][:12]) if f["where"] else ""))
    return out


def queue_rows(course):
    try:
        lines = io.open(os.path.join(_claude(course), QUEUE_FILE), encoding="utf-8").read().splitlines()
    except OSError:
        return []
    return [l for l in lines if l.startswith("| 2")]


def course_folder(arg):
    """(the course's work folder, "") for a course argument, or (None, why not). A folder that does not exist (a commit
    typed in its place) is refused; the course's working_claude folder means the course folder above it."""
    import workspace
    path = os.path.abspath(arg)
    if not os.path.isdir(path):
        return None, "%s is not an existing folder - give the course folder (the one that holds working_claude)" % arg
    if os.path.basename(path.rstrip("\\/")).lower() == workspace.CLAUDE:
        path = os.path.dirname(path)
    return workspace.work_folder(path, create=False), ""


def main(argv=None):
    import argparse
    import workspace
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for n in ("pin", "status", "stale"):
        p = sub.add_parser(n)
        p.add_argument("course")
        if n == "pin":
            p.add_argument("--why", default="")
            p.add_argument("--closes", default="")
            p.add_argument("--blocks-every-module", default="", metavar="WHY")
    q = sub.add_parser("queue")
    q.add_argument("action", choices=["add", "show", "summary"])
    q.add_argument("course")
    q.add_argument("finding", nargs="?", default="")
    q.add_argument("--file", default="")
    q.add_argument("--module", default="")
    q.add_argument("--slide", default="")
    o = ap.parse_args(argv)
    course, why = course_folder(o.course)
    if not course:
        print("Not done - " + why)
        return 2
    commit, dirty = factory_state()
    if o.cmd == "pin":
        if dirty or not commit:
            print("Not pinned - commit the factory change first (the pin names a commit, and the tree must be clean).")
            return 1
        code, line = move_pin(course, commit, o.why, o.closes, o.blocks_every_module)
        print(line)
        return code
    if o.cmd == "status":
        pin = read_pin(course)
        ok, msg, _ = gate(course, state=(commit, dirty))
        print("pin: %s | now: %s | queued fixes: %d" % ((pin or {}).get("commit", "none")[:12], stamp(commit, dirty),
                                                          len(queue_rows(course))))
        print("a build may run" if ok else msg)
        return 0 if ok else 1
    if o.cmd == "stale":
        rows = stale_modules(course)
        print("\n".join("%s  built on %s" % (m, (c or "no factory stamp")[:12]) for m, c in rows) or "no module is behind the pin")
        return 0
    if o.action == "add":
        if not o.finding:
            ap.error("queue add needs the finding")
        print("Queued in " + queue_add(course, o.finding, o.file, o.module, o.slide))
        return 0
    if o.action == "summary":
        print("\n".join(summary(course)) or "the queue is empty")
        return 0
    print("\n".join("%3d %s" % x for x in enumerate(queue_rows(course), 1)) or "the queue is empty")
    return 0


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(HERE, "..", "..", "scripts"))
    sys.exit(main())
