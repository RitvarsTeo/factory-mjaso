# -*- coding: utf-8 -*-
"""test_course_mode - manual and automatic: who approves a course, and when.

    python test_course_mode.py

A temp course with the example module twice. Pinned: automatic when nobody chose; a script nobody approved is checked by the
build and built "waiting for approval", never "approved"; a script that fails a check is not built; manual holds module 2 until
the expert has checked module 1; an unattended run approves under no name, and an AI's name approves nothing; the one approval
signs everything that waits; after it a changed word shows only itself.
"""
import contextlib
import copy
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile

os.environ["CF_NO_FIT"] = "1"  # the words are what is judged here: no browser lays the slides out
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "compile", "scripts")]
import compile_module  # noqa: E402,F401  - it sets up stdout as it loads
import build_module as b  # noqa: E402
import content_script as cs  # noqa: E402
import course_gate  # noqa: E402
import course_mode as cm  # noqa: E402
import gate_fixture  # noqa: E402
import test_content_script as tcs  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print(("  ok    " if ok else "  FAIL  ") + name + (("  -> " + str(detail)[:900]) if detail and not ok else ""))
    if not ok:
        FAILS.append(name)


def quiet(fn, *a, **k):
    buf = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
    with contextlib.redirect_stdout(buf):
        rc = fn(*a, **k)
    buf.seek(0)
    return rc, buf.read()


def script(c, n):
    return cs.load(cs.paths(c, n)["script"])


def main():
    tmp = tempfile.mkdtemp(prefix="course_mode_")
    try:
        c = os.path.join(tmp, "course")
        for n in (1, 2):
            s = copy.deepcopy(tcs.SCRIPT)
            s.update(module=n, status="draft")
            os.makedirs(os.path.dirname(cs.paths(c, n)["script"]), exist_ok=True)
            cs.save(cs.paths(c, n)["script"], s)
        os.makedirs(os.path.join(c, "to_review"), exist_ok=True)
        subs = [{"id": x, "text": "T " + x} for x in sorted({str(y) for s in tcs.SCRIPT["screens"] for y in (
            s.get("sub_ilo") if isinstance(s.get("sub_ilo"), list) else [s.get("sub_ilo")]) if y})]
        gate_fixture.open_gate(c, sub_ilos={1: subs, 2: subs} if subs else None, approve=False)
        check("nobody chose: automatic", cm.mode(c) == "automatic" and not cm.manual(c))
        said = b.draft_stop(c, 1) or ""
        check("no script is built before the course plan has passed its checks", "has not passed its checks" in said and "Stage 2" in said, said)
        ap = cs.workspace.claude_path(c, "architecture.json")
        arch = cs.load(ap)
        arch["checked"] = {"on": "2026-12-23", "ilo_map_hash": course_gate.current_hash(c)[0]}
        cs.save(ap, arch)
        check("a plan that passed its checks opens the modules, and no person approved it",
              course_gate.problems(c, 1) == [] and course_gate.approval(arch)["by"] == cm.WAITING and not course_gate.approved_by_person(arch),
              course_gate.problems(c, 1))
        said = b.draft_stop(c, 1)
        s = script(c, 1)
        check("the build checks the script itself and may build it: \"checked\", nobody's name on it",
              said is None and s["status"] == "checked" and cs.cleared(s) and not cs.approved(s) and "approved_by" not in s, said or s.get("status"))
        check("... its pages say waiting for approval, never approved", cm.WAITING in cs.stamp(s) and not cs.stamp(s).startswith("approved"), cs.stamp(s))
        bad = script(c, 2)
        q = next(x for x in bad["screens"] if x.get("options"))
        q["correct"] = ""
        cs.save(cs.paths(c, 2)["script"], bad)
        said = b.draft_stop(c, 2) or ""
        check("a script that fails a check is not built, and the build says what it is", "Stopped" in said and q["id"] in said or "answer" in said, said)
        cs.save(cs.paths(c, 2)["script"], dict(copy.deepcopy(tcs.SCRIPT), module=2, status="draft"))
        os.environ["NOVIKONTAS_AUTO_BUILD"] = "1"
        try:
            rc, out = quiet(cs.cmd_approve, c, 1, "Anna Liepa (Ready in editor)")
        finally:
            del os.environ["NOVIKONTAS_AUTO_BUILD"]
        check("an unattended run approves under no name", rc == 1 and "approves nothing" in out and not cs.approved(script(c, 1)), out)

        rc, out = quiet(cm.main, [c, "--set", "manual", "--by", "Anna"])
        said = b.draft_stop(c, 2) or ""
        check("manual: module 2 is not built before the expert has checked module 1", rc == 0 and "manual mode" in said and "--first-module-ok" in said, said)
        check("... module 1 is", b.draft_stop(c, 1) is None)
        quiet(cm.main, [c, "--first-module-ok", "--by", "Anna"])
        said = b.draft_stop(c, 2)
        check("... and after the expert's yes module 2 is built too", said is None and cs.cleared(script(c, 2)), said)

        rc, out = quiet(cm.main, [c, "--approve", "--by", "AI (night run) for Anna"])
        check("an AI's name approves nothing", rc == 2 and not cs.approved(script(c, 1)), out)
        old = dict(script(c, 1), status="approved", approved_by="AI (unattended run)", approved_hash=cs.content_hash(script(c, 1)))
        check("... and one an older factory signed with counts as waiting", cs.cleared(old) and not cs.approved(old))
        arch["approved"] = dict(arch["checked"], by="Anna")
        cs.save(ap, arch)
        rc, out = quiet(cm.main, [c])
        check("what waits for a person is one list over all modules", rc == 1 and "script - module 1" in out and "script - module 2" in out, out)
        import make_architecture_page
        import pedagogy_review
        real, seen = (pedagogy_review.check, pedagogy_review.render, make_architecture_page.main), []
        pedagogy_review.check = lambda course: ([], [])
        pedagogy_review.render = lambda course: seen.append("documents")
        make_architecture_page.main = lambda argv: seen.append(argv[-3:]) or 0
        cm.approve_plan(c, "Anna")
        pedagogy_review.check, pedagogy_review.render, make_architecture_page.main = real
        check("the plan's yes: the experts' documents are written from the plan as it stands, then it is approved",
              seen == ["documents", ["--approve", "--by", "Anna"]], seen)
        rc, out = quiet(cm.main, [c, "--approve", "--by", "Anna"])
        check("the one approval signs every module in the person's name", rc == 0 and all(
            cs.approved(script(c, n)) and script(c, n)["approved_by"] == "Anna" for n in (1, 2)) and cm.record(c)["final"]["by"] == "Anna"
            and cm.waiting(c) == [], (out, cm.waiting(c)))

        crit = [{"item": "Sets the order", "critical": True, "short": "Use of the meter"}, {"item": "Signs", "short": "Signed"}]
        fake = {"screens": [{"id": "a01", "kind": "activity", "title": "X", "criteria": crit}]}
        said = cs.describe(fake, {"screen": "a01", "field": "criteria", "old": cs.get_field(fake["screens"][0], "criteria"),
                                  "new": [dict(crit[0], short="The one that needs oxygen"), crit[1]]})
        check("a practical's changed criterion is shown in words, only what changed", "Use of the meter" in said and "The one that needs oxygen" in said
              and "{" not in said and "Signs" not in said, said)
        sid = next(x["id"] for x in script(c, 1)["screens"] if x["kind"] == "slide" and x.get("title"))
        was = cs.screen_of(script(c, 1), sid)["title"]
        chg = os.path.join(tmp, "chg.json")
        with io.open(chg, "w", encoding="utf-8") as f:
            f.write(json.dumps([{"screen": sid, "field": "title", "new": "A clearer title"}]))
        quiet(cs.cmd_propose, c, 1, chg)
        quiet(cs.cmd_apply, c, 1, True)
        said = b.draft_stop(c, 1)
        got = cm.waiting(c)
        check("a word changed after the approval: built at once, and only that line waits, old and new",
              said is None and [x[:2] for x in got] == [("script", 1)] and "A clearer title" in got[0][2][0] and was in got[0][2][0], (said, got))
        r = subprocess.run([sys.executable, os.path.join(HERE, "course_mode.py"), c, "--approve", "--by", "Anna"], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", env=dict(os.environ, PYTHONIOENCODING="utf-8"))
        check("the command itself, in its own process, as a person runs it", r.returncode == 0 and "approved by Anna" in r.stdout, (r.stdout + r.stderr)[-900:])
        check("... and is approved by the same command", cm.waiting(c) == [] and "since_approval" not in script(c, 1), cm.waiting(c))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("\n%s" % ("ALL PASS" if not FAILS else "%d FAILED" % len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
