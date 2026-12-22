# -*- coding: utf-8 -*-
"""play_tasks - the writer's tool for the played tasks (references/play.md).

    python play_tasks.py example <kind>            a complete question of that kind, to copy and change
    python play_tasks.py kinds                     every kind: what the trainee does, and which engine plays it
    python play_tasks.py check <M01.json> [q04]    are the written questions complete - said at once, before any build
    python play_tasks.py on <course> [module ...]  play the questions of modules already built the old way: sets
                                                   "task_frame": "play" in their build sheets. The script is not touched,
                                                   so its approval stands; compile the module again afterwards.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FACTORY = os.path.join(os.path.dirname(os.path.dirname(HERE)), "course-factory")
sys.path[:0] = [os.path.join(FACTORY, "scripts"), os.path.join(FACTORY, "compile", "scripts")]

import content_script as cs  # noqa: E402
import play_formats as pf  # noqa: E402


def load(p):
    return json.load(io.open(p, encoding="utf-8"))


def kinds():
    m = cs.MEDIA["mechanics"]
    for k in sorted(m, key=lambda k: (k not in pf.TYPES, k)):
        if m[k].get("engine"):
            print("%-20s %-12s %s" % (k, m[k]["engine"], m[k].get("en") or ""))
    return 0


def check(path, only):
    qs = [s for s in load(path)["screens"] if s.get("kind") in cs.TASKS and (not only or s["id"] in only)]
    n = 0
    for q in qs:
        old = pf.OLD_GESTURE.search(q.get("question") or "")
        probs = cs.read_answer(q)[0] + (["%s: %s" % (q["id"], pf.OLD_SAY % old.group(0))] if old else [])
        n += bool(probs)
        for p in probs:
            print(p)
    print("%d question%s, %d to finish" % (len(qs), "" if len(qs) == 1 else "s", n))
    return 1 if n else 0


def turn_on(course, modules):
    import workspace
    d, done, say = workspace.claude_path(course, "script"), [], []
    for f in sorted(os.listdir(d)):
        m = re.match(r"M(\d+)\.build\.json$", f)
        if not m or (modules and int(m.group(1)) not in modules):
            continue
        p = os.path.join(d, f)
        b = load(p)
        if b.get("task_frame") != "play":
            cs.save(p, dict({"task_frame": "play"}, **{k: v for k, v in b.items() if k != "task_frame"}))
            done.append(f)
        sc = os.path.join(d, "M%s.json" % m.group(1))
        for q in load(sc)["screens"] if os.path.isfile(sc) else ():
            old = pf.OLD_GESTURE.search(q.get("question") or "") if q.get("kind") in ("self-check", "module-check") else None
            if old:
                say.append("M%s %s: \"%s\"" % (m.group(1), q["id"], old.group(0)))
    print("%s\nCompile these modules again; the scripts and their approvals are as they were." % ("\n".join(done) or "nothing to change"))
    if say:
        print("Reword these first (content_script.py propose, then the operator's yes) - nothing is dragged in a played set:\n" + "\n".join(say))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="do", required=True)
    x = sub.add_parser("example")
    x.add_argument("kind")
    sub.add_parser("kinds")
    x = sub.add_parser("check")
    x.add_argument("script")
    x.add_argument("questions", nargs="*")
    x = sub.add_parser("on")
    x.add_argument("course")
    x.add_argument("modules", nargs="*", type=int)
    a = ap.parse_args(argv)
    if a.do == "example":
        if a.kind not in pf.EXAMPLES:
            print("an example is kept of: %s" % ", ".join(pf.EXAMPLES))
            return 1
        print(json.dumps(dict({"id": "q01", "kind": "self-check", "mechanic": a.kind}, **pf.EXAMPLES[a.kind]), ensure_ascii=False, indent=1))
        return 0
    if a.do == "kinds":
        return kinds()
    return check(a.script, a.questions) if a.do == "check" else turn_on(a.course, a.modules)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
