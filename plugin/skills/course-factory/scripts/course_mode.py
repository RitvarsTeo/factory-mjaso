#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""How a course is approved: MANUAL or AUTOMATIC, chosen once at its start and written into the course.

    course_mode.py <course>                                     the mode, and what is waiting for a person
    course_mode.py <course> --set manual|automatic --by "<name>"
    course_mode.py <course> --first-module-ok --by "<name>"     manual: the expert has checked module 1
    course_mode.py <course> --approve --by "<name>" [--despite-findings]      the one approval of the finished course

MANUAL     the course plan (the Stage 2 page) is shown and approved; module 1 is built and the expert checks it; then
           every other module is built with no stop; the finished course is approved at the end.
AUTOMATIC  from the sources to the finished course with no stop; one approval, at the end. A course nobody chose for.

In both the checks an approval used to run are run by the build itself and stop a real fault. What passed them is
"checked" and says "waiting for approval" - never "approved" - until a named person approves. The factory never signs for
anybody, and a course that waits is not published (course_portal.py, publish.py).

The record: working_claude/course_mode.json {"mode", "by", "on", "first_module": {"by", "on"}, "final": {"by", "on"}}
Exit 0 done / nothing waiting, 1 something waits or stops the approval, 2 bad input.
"""
import argparse
import json
import os
import re
import sys
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import workspace  # noqa: E402

MODES = ("manual", "automatic")
WAITING = "waiting for approval"


def person(by):
    """a name that can approve: a person's, not the one an unattended run of an older factory signed with"""
    return bool(str(by or "").strip()) and not re.match(r"\s*(AI\b|Factory trial|%s)" % WAITING, str(by))


def path(course):
    return workspace.claude_path(course, "course_mode.json")


def record(course):
    try:
        with open(path(course), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def mode(course):
    m = record(course).get("mode")
    return m if m in MODES else "automatic"


def manual(course):
    return mode(course) == "manual"


def keep(course, **more):
    d = dict(record(course), **more)
    os.makedirs(os.path.dirname(path(course)), exist_ok=True)
    with open(path(course), "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(d, ensure_ascii=False, indent=2) + "\n")
    return d


def signed(by):
    return {"by": by.strip(), "on": date.today().isoformat()}


def first_module_waits(course):
    """manual: module 1 is built and nobody has checked it yet - no other module starts"""
    return manual(course) and not (record(course).get("first_module") or {}).get("by")


def numbered(course):
    """[the course's modules that have a script], in order, the final assessment last"""
    import content_script as cs
    folder = cs.paths(course, 1)["dir"]
    names = sorted(n[:-5] for n in os.listdir(folder) if n.endswith(".json") and n.count(".") == 1) if os.path.isdir(folder) else []
    out = [int(n[1:]) for n in names if n[:1] == "M" and n[1:].isdigit()]
    return out + ["final"] * ("FINAL" in names)


def waiting(course):
    """[(what, where, [lines for the person])] - everything the final approval signs, each once: the plan, every module's
    script with what only an expert may decide, the AI pictures nobody has looked at, the review's open fails, the cards,
    the instructor-led register and the project cards"""
    import activity_cards
    import content_script as cs
    import course_gate
    import ilo_map
    import instructor_led
    import pedagogy_review
    import project_work
    out = []
    arch = ilo_map.course_files(course)[1]
    plan = course_gate.approved_by_person(arch)
    if arch and (not plan or plan["ilo_map_hash"] != course_gate.current_hash(course)[0]):
        taken = [p for p in pedagogy_review.proposals(course) or [] if p["by"] == WAITING]
        out.append(("plan", "the course plan (ARCHITECTURE_REVIEW.html)", [
            "module %s, %s: \"%s\" - was \"%s\"" % (p["n"], p["id"], p["proposed"], p["now"]) for p in taken]))
    for m in numbered(course):
        script = cs.load(cs.paths(course, m)["script"])
        if not cs.approved(script):
            out.append(("script", m, (changed_words(script) + ["%s: %s" % (f["where"], f["detail"]) for f in cs.expert_list(course, script)])
                        if cs.cleared(script) else ["its script has not passed the checks yet"]))
        pics, fails = review_waits(course, m)
        if pics:
            out.append(("ai pictures", m, pics))
        if fails:
            out.append(("review", m, fails))
    out += [("cards", m, []) for m in activity_cards.unapproved(course)]
    if instructor_led.unapproved(course):
        out.append(("register", "instructor_led.json", []))
    if project_work.unapproved(course):
        out.append(("projects", "project cards", []))
    return out


def changed_words(script):
    """an approved script changed since: only its changed lines are for the person, old and new"""
    if not script.get("approved_hash"):
        return []
    return ["changed since the approval - %s: \"%s\" (was \"%s\")" % ("%s %s" % (e.get("screen", ""), e.get("field", "")), e.get("new", ""), e.get("old", ""))
            for e in script.get("since_approval") or [] if isinstance(e, dict)]


def walk_review_py():
    """the walk review (course-module-ux), which lives in a skill of its own"""
    folder = os.path.join(os.path.dirname(os.path.dirname(HERE)), "course-module-ux", "measure", "scripts")
    if folder not in sys.path:
        sys.path.insert(0, folder)
    import walk_review
    return walk_review


def review_waits(course, module):
    """([AI pictures no person has checked], [open fails of the walk review]) of a built module"""
    w = walk_review_py()
    if not w.deck_file(course, module):
        return [], []
    return w.ai_unchecked(course, module), w.open_fails(course, module) if os.path.isfile(w.review_file(course, module)) else []


def listed(course, found):
    lines = ["%s mode. %s" % (mode(course).upper(), "Nothing is waiting for a person." if not found else
                              "%s - %d thing(s):" % (WAITING.capitalize(), len(found)))]
    for what, where, said in found:
        lines.append("  %s - %s" % (what, "module %s" % where if isinstance(where, int) else where))
        lines += ["      " + x for x in said[:20]] + (["      ... %d more" % (len(said) - 20)] if len(said) > 20 else [])
    return lines


def approve_plan(course, by):
    """the course plan's yes. Recording it as checked wrote into the plan's own file, so the experts' documents are written from
    it once more before the page asks whether they are current"""
    import make_architecture_page
    import pedagogy_review
    if not pedagogy_review.check(course)[0]:
        pedagogy_review.render(course)
    return make_architecture_page.main(["--course", course, "--approve", "--by", by])


def cmd_approve(course, by, despite=False):
    """the one yes for the finished course: every checked thing is approved in the person's name. Open review fails stop
    it: they are fixed, or accepted one by one by name (walk_review.py accept) - never signed away with the rest"""
    import activity_cards
    import content_script as cs
    import instructor_led
    import project_work
    walk_review = walk_review_py()
    found = waiting(course)
    stop = [x for x in found if x[0] == "review"]
    if stop:
        print("Not approved - the review still has open fails. Fix them, or accept each by name (walk_review.py accept):\n"
              + "\n".join(listed(course, stop)[1:]))
        return 1
    bad = []
    for what, where, _ in found:
        rc = {"plan": lambda: approve_plan(course, by),
              "script": lambda: cs.cmd_approve(course, where, by, despite),
              "ai pictures": lambda: walk_review.ai_check_all(course, where, by),
              "cards": lambda: activity_cards.cmd_approve(course, cs.mid(where), by),
              "register": lambda: instructor_led.main(["approve", course, "--by", by]),
              "projects": lambda: project_work.main(["approve", course, "--by", by])}[what]()
        if rc:
            bad.append("%s %s" % (what, where))
    if bad:
        print("\nNot everything could be approved: %s - see above." % ", ".join(bad))
        return 1
    keep(course, final=signed(by))
    print("\nThe course is approved by %s. Its pages still say \"%s\": write them again once - fix.py rebuild <course> - "
          "then it can be published." % (by, WAITING))
    return 0


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("course")
    ap.add_argument("--set", choices=MODES, dest="set_")
    ap.add_argument("--first-module-ok", action="store_true")
    ap.add_argument("--approve", action="store_true")
    ap.add_argument("--by", default="")
    ap.add_argument("--despite-findings", action="store_true")
    a = ap.parse_args(argv)
    course = workspace.work_folder(a.course, create=False)
    if (a.set_ or a.first_module_ok or a.approve) and not person(a.by):
        print("Stopped - say who: --by \"<a person's name>\".")
        return 2
    if a.set_:
        keep(course, mode=a.set_, **signed(a.by))
        print("The course is built in %s mode." % a.set_.upper())
        return 0
    if a.first_module_ok:
        keep(course, first_module=signed(a.by))
        print("Module 1 is checked by %s - the other modules may be built, with no stop." % a.by.strip())
        return 0
    if a.approve:
        return cmd_approve(course, a.by.strip(), a.despite_findings)
    found = waiting(course)
    print("\n".join(listed(course, found)))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
