#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""limit_helpers - PreToolUse hook on Agent / SendMessage: how many helpers work at once on courses, on this computer.

A course run once had 43 helpers open: the five-hour allowance was used up twice (5 hours of standstill) and the
computer was full. A number in a run sheet did not hold, because helpers start helpers of their own; this does.

THE NUMBER: half of the processor's cores, 4 to 8 (CF_HELPERS sets another one). Two builds and their checks keep about
that many busy; more only wait for each other. It falls as the plan's five-hour allowance fills up:
    from 60 % used   half of it
    from 85 % used   2 - finish what is nearly done, start nothing new
The coordinator tells how full it is (an hour at least between two looks is too long in a big run):
    python limit_helpers.py usage 71 --resets 04:10
After the reset time, or 5 hours, the mark no longer counts. `python limit_helpers.py` prints how things stand.

WHO COUNTS: a helper that works now - a tool call of its own runs, or it thinks - in any session on this computer that
works on a course, helpers of helpers included. Finished ones, and ones that sleep until a job of theirs ends, do not. A
message that wakes a sleeping helper counts as a start; a message to one that works, or to the main session, passes.

WHERE: only in a session that works on a course (a factory agent, or a brief that names working_claude); other work is not
its business. A fault in this script never blocks anything.
"""
from __future__ import annotations

import datetime
import glob
import json
import os
import re
import sys
import tempfile
import time

PROJECTS = os.environ.get("CF_HELPER_PROJECTS") or os.path.join(os.path.expanduser("~"), ".claude", "projects")
STATE = os.environ.get("CF_HELPER_DIR") or os.path.join(tempfile.gettempdir(), "cf_helpers")
DEAD = 15 * 60          # nothing written for so long: it hangs or was stopped
HELD = 60               # a start is held so long until its transcript is there
COURSE = re.compile(r"working_claude|course-factory[:/\\]", re.I)


def base(cores=None):
    try:
        return max(1, int(os.environ["CF_HELPERS"]))
    except (KeyError, ValueError):
        return min(8, max(4, (cores or os.cpu_count() or 8) // 2))


def used(now):
    """the share of the five-hour allowance that is used, as last told, or None"""
    try:
        with open(os.path.join(STATE, "usage.json"), encoding="utf-8") as f:
            d = json.load(f)
        return d["percent"] if now < d["until"] else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def limit(now):
    n, u = base(), used(now)
    if u is not None and u >= 85:
        return min(n, 2)
    return max(1, n // 2) if u is not None and u >= 60 else n


def works(path, now):
    """does the helper of this transcript work now?"""
    try:
        if now - os.path.getmtime(path) > DEAD:
            return False
        with open(path, "rb") as f:
            f.seek(max(0, os.path.getsize(path) - 400000))
            lines = f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return False
    for line in reversed(lines):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if not isinstance(d, dict) or d.get("type") not in ("user", "assistant"):
            continue
        content = (d.get("message") or {}).get("content")
        parts = [x for x in content if isinstance(x, dict)] if isinstance(content, list) else []
        if d["type"] == "assistant":
            return any(x.get("type") == "tool_use" and x.get("name") != "SubagentHandback" for x in parts)
        return "Report delivered to your caller" not in json.dumps(content)
    return True


def session_of(path):
    return clean(os.path.basename(os.path.dirname(os.path.dirname(path))))


def clean(s):
    return re.sub(r"[^\w-]", "", str(s or ""))[:60] or "none"


def on_course(session, given):
    """a session that once started course work stays under the limit"""
    mark = os.path.join(STATE, "course_" + session)
    if os.path.exists(mark):
        return True
    if not COURSE.search(" ".join(str(v) for v in given.values())):
        return False
    open(mark, "w").close()
    return True


def judge(call, now):
    """the reason this start waits, or None"""
    given, session = call.get("tool_input") or {}, clean(call.get("session_id"))
    os.makedirs(STATE, exist_ok=True)
    files = [p for p in glob.glob(os.path.join(PROJECTS, "*", "*", "subagents", "agent-*.jsonl"))
             if now - os.path.getmtime(p) <= DEAD]
    busy = [p for p in files if works(p, now)]
    if call.get("tool_name") == "SendMessage":
        to = str(given.get("to") or "")
        if not re.fullmatch(r"a[0-9a-f]{8,}", to) or any(os.path.basename(p) == "agent-%s.jsonl" % to for p in busy):
            return None
    if not on_course(session, given):
        return None
    ticket = "start_%015d_%s_%s" % (int(now * 1000), clean(call.get("tool_use_id") or os.getpid()), session)
    open(os.path.join(STATE, ticket), "w").close()          # held first, counted then: starts side by side see each other
    time.sleep(0.15)
    waiting = {}
    for f in sorted(x for x in os.listdir(STATE) if x.startswith("start_")):
        at = int(f.split("_")[1]) / 1000.0
        if now - at > HELD:
            remove(f)
        elif f < ticket:
            waiting.setdefault(f.rsplit("_", 1)[1], []).append(at)
    held = 0
    for s, starts in waiting.items():                       # its transcript is there: it is among the busy ones already
        born = sorted(os.path.getctime(p) for p in files if session_of(p) == s)
        for at in starts:
            seen = next((b for b in born if b >= at - 1), None)
            if seen is None:
                held += 1
            else:
                born.remove(seen)
    course = [p for p in busy if os.path.exists(os.path.join(STATE, "course_" + session_of(p)))]
    n, most = len(course) + held, limit(now)
    if n < most:
        return None
    remove(ticket)
    u = used(now)
    return ("%d helpers work on courses on this computer, and the limit is %d now%s. Do not start this one: wait until one has "
            "finished (end the turn if one of yours runs; its end wakes you), or do the work yourself. Never get round the "
            "limit, and raise it (CF_HELPERS) only on the owner's word."
            % (n, most, " (%d %% of the five-hour allowance is used)" % u if u is not None and most < base() else ""))


def remove(name):
    try:
        os.remove(os.path.join(STATE, name))
    except OSError:
        pass


def tell(percent, resets, now):
    until = now + 5 * 3600
    if resets:
        t = datetime.datetime.fromtimestamp(now)
        h, m = (int(x) for x in resets.split(":"))
        at = t.replace(hour=h, minute=m, second=0, microsecond=0)
        until = (at if at > t else at + datetime.timedelta(days=1)).timestamp()
    os.makedirs(STATE, exist_ok=True)
    with open(os.path.join(STATE, "usage.json"), "w", encoding="utf-8") as f:
        json.dump({"percent": float(percent), "until": until}, f)


def main(argv):
    now = time.time()
    if argv[:1] == ["usage"]:
        tell(argv[1].rstrip("%"), argv[argv.index("--resets") + 1] if "--resets" in argv else None, now)
    if argv or sys.stdin.isatty():
        u = used(now)
        print("helpers at once: %d (this computer: %d; five-hour allowance used: %s)"
              % (limit(now), base(), "not told" if u is None else "%d %%" % u))
        return 0
    why = judge(json.load(sys.stdin), now)
    if why:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                 "permissionDecisionReason": why}}))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Exception as e:                                  # its own fault is never in the way of the work
        sys.stderr.write("limit_helpers: %r\n" % e)
        sys.exit(0)
