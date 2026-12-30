#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""The one way a run starts a module's build: the quick checks first, then the computer's queue (two builds at once).

    build_gate.py <course> --module 5 [any build_module.py option]

BEFORE THE QUEUE, everything that takes seconds and would otherwise be found by a build of minutes: the pre-check, every
placed photograph's file and record, the script has passed its checks, and - then - every slide fits (laid out in memory).
What fails is all said at once and nothing is queued.

THE QUEUE is the computer's, not the course's: two builds at once, first come first served (a ticket a waiter), and a
ticket or a slot left by a process that no longer runs is cleared. The build is build_module.py --no-course-pages (the
course's pages and the whole package are checked once, after assembly); the slot is held until it answers. Exit 2: not
queued; else the build's own exit code.
"""
from __future__ import annotations

import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "..", "scripts")]

import browser_slots  # noqa: E402
import workspace  # noqa: E402

SLOTS = 2
BUILD = os.path.join(HERE, "build_module.py")
WAIT = 5                                  # s between looks at the queue


def queue_dir():
    d = os.environ.get("CF_BUILD_GATE_DIR") or os.path.join(tempfile.gettempdir(), "cf_build_gate")
    os.makedirs(d, exist_ok=True)
    return d


def _holder(path):
    try:
        return int(io.open(path, encoding="utf-8").read().split()[0])
    except (OSError, ValueError, IndexError):
        return 0


def _drop(path):
    try:
        os.remove(path)
    except OSError:
        pass


def ticket(d, what=""):
    """a place in the line: the file's name says when it was taken and by whom"""
    p = os.path.join(d, "wait_%017d_%d" % (time.time_ns() // 100, os.getpid()))
    io.open(p, "w", encoding="utf-8").write("%d %s\n" % (os.getpid(), what))
    return p


def try_slot(d, mine, what=""):
    """-> the slot's file when it is this ticket's turn and a slot is free, else None (the ticket stays)"""
    ahead = 0
    for name in sorted(n for n in os.listdir(d) if n.startswith("wait_") and n < os.path.basename(mine)):
        if browser_slots.alive(int(name.rsplit("_", 1)[1])):
            ahead += 1
        else:
            _drop(os.path.join(d, name))
    slots = [os.path.join(d, "slot%d" % n) for n in range(1, SLOTS + 1)]
    for p in slots:
        pid = _holder(p) if os.path.isfile(p) else 0
        if pid and not browser_slots.alive(pid):
            _drop(p)
    free = [p for p in slots if not os.path.isfile(p)]
    if ahead >= len(free):
        return None
    for p in free:
        try:
            with io.open(p, "x", encoding="utf-8") as f:
                f.write("%d %s\n" % (os.getpid(), what))
        except FileExistsError:
            continue
        _drop(mine)
        return p
    return None


def take(what=""):
    d = queue_dir()
    mine, said = ticket(d, what), False
    try:
        while True:
            got = try_slot(d, mine, what)
            if got:
                return got
            if not said:
                print("build_gate: %d builds are running or waiting before this one - waiting for a slot" % SLOTS, flush=True)
                said = True
            time.sleep(WAIT)
    finally:
        _drop(mine)


def release(slot):
    if _holder(slot) == os.getpid():                     # only while it is still this build's own
        _drop(slot)


def course_of(folder, module):
    """-> (the course's work folder, "") or (None, why it is no course to build)"""
    import content_script as cs
    if str(folder).strip() in ("", ".", "..") or not os.path.isdir(folder):
        return None, "\"%s\" is no course folder - give the course's full path" % folder
    course = workspace.work_folder(folder, create=False)
    if not os.path.isfile(cs.paths(course, module)["script"]):
        return None, "%s has no content script of module %s - that is no course, or not this module's" % (course, module)
    return course, ""


def photo_faults(course, module):
    """[line] of the placed photographs with no file or no record (the compile refuses them after minutes)"""
    import compile_module as cm
    import content_script as cs
    import precheck
    try:
        build = cs.load(cm.build_path(course, module))
    except (OSError, ValueError) as e:
        return ["the build sheet cannot be read: %s" % e]
    mdir, _ = cm.module_folder(course, module)
    out = []
    for sid, rel, _ in precheck.sheet_photos(build):
        parked = precheck.parked(mdir, rel)
        if not os.path.isfile(os.path.join(mdir, rel)) and not parked:
            out.append("%s: the picture %s is not in the module folder" % (sid, rel))
        elif rel.startswith("assets/img/") and not cm.photo_meta(mdir, os.path.relpath(parked, mdir).replace("\\", "/") if parked else rel):
            out.append("%s: the picture %s has no record in assets/img/_photo_meta.json" % (sid, rel))
    return list(dict.fromkeys(out))


def run(args):
    p = subprocess.run([sys.executable] + args, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def quick_checks(course, module, draft=False):
    """[(check, what it says)] of the checks that failed - all of them at once, the slides' fit once the rest holds"""
    import build_module
    import content_script as cs
    bad = []
    code, out = run([os.path.join(HERE, "precheck.py"), course, "--module", str(module)])
    if code:
        bad.append(("the pre-check", out))
    lost = photo_faults(course, module)
    if lost:
        bad.append(("photographs", "\n".join("  - " + x for x in lost)))
    stop = None if draft else build_module.draft_stop(course, module)
    if stop:
        bad.append(("the script's checks", stop))
    if bad or not str(module).isdigit():
        return bad
    script = cs.load(cs.paths(course, module)["script"])
    ids = [s["id"] for s in script.get("screens", []) if s.get("kind") in ("slide", "activity", "task-slide")]
    code, out = run([BUILD, course, "--module", str(module), "--slides", ",".join(ids)]) if ids else (0, "")
    faults = [x for x in out.splitlines() if re.search(r"DOES NOT FIT|(?:^|\s)empty - |EMPTY: |nothing built: |^Stopped - |^Traceback", x)]
    if faults:
        bad.append(("the slides", "\n".join(x[:300] for x in faults[:20])))
    return bad


def changed_line(course, module):
    """what changed since the module's last clean build, in one line - the build measures only that"""
    import build_module
    import compile_module as cm
    import content_script as cs
    try:
        mdir, _ = cm.module_folder(course, module)
        last = build_module.last_full(workspace.claude_path(course, "_build"), cs.mid(module))
        got = build_module.changed_since_pass(last, build_module.slide_keys(course, module, mdir))
    except Exception:                                    # noqa: BLE001 - a line of news only
        return ""
    if got is None:
        return ""
    return "build_gate: since the last clean build %s - the build measures only what changed" % (
        "nothing changed" if not got else "only %s changed" % ", ".join(got))


def option(args, name):
    for i, a in enumerate(args):
        if a == name and i + 1 < len(args):
            return args[i + 1]
        if a.startswith(name + "="):
            return a.split("=", 1)[1]
    return None


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    module = option(args, "--module")
    if not args or args[0].startswith("-") or not module:
        print("Stopped - build_gate.py <course> --module N [build_module.py options]")
        return 2
    course, why = course_of(args[0], module)
    if not course:
        print("Stopped - NOT QUEUED: %s" % why)
        return 2
    rest = args[1:]
    if "--slides" in " ".join(rest):                     # a check of seconds needs no queue
        return subprocess.run([sys.executable, BUILD, course] + rest).returncode
    bad = quick_checks(course, module, draft="--draft" in rest)
    if bad:
        print("NOT QUEUED - module %s: mend ALL of these, then call build_gate.py again" % module)
        for name, out in bad:
            print("== %s" % name)
            print("\n".join(x[:420] for x in out.strip().splitlines()[-25:]))
        return 2
    line = changed_line(course, module)
    if line:
        print(line, flush=True)
    build = [sys.executable, BUILD, course] + rest + ([] if "--no-course-pages" in rest else ["--no-course-pages"])
    slot = take("%s %s" % (module, course))
    try:
        code = subprocess.run(build).returncode
        for _ in range(12):                              # a long build goes on by itself: hold the slot until its answer
            if code != 3:
                break
            code = subprocess.run(build + ([] if "--wait" in build else ["--wait"])).returncode
        return code
    finally:
        release(slot)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
