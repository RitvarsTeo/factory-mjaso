# -*- coding: utf-8 -*-
"""test_run_status - the stage a module's files put it at, the order rules of `next`, claim / done / blocked / stalled,
several agents writing at once, and the briefs taken from build_course.js (node).

    python test_run_status.py
"""
from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import run_status as rs  # noqa: E402
import content_script as cs  # noqa: E402
import course_gate  # noqa: E402
import build_module  # noqa: E402
import walk_review  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    if not ok:
        FAILS.append(name)
    print(("  ok    " if ok else "  FAIL  ") + name + (("  -> " + str(detail)[:700]) if detail and not ok else ""))


def put(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with io.open(path, "w", encoding="utf-8") as f:
        f.write(data if isinstance(data, str) else json.dumps(data))


def script_of(course, module, approve=True, **screen):
    s = {"module": module, "status": "draft", "screens": [dict({"id": "s01", "kind": "slide", "title": "A"}, **screen)]}
    if approve:
        s.update(status="approved", approved_hash=cs.content_hash(s))
    put(cs.paths(course, module)["script"], s)


def build_of(course, module, sign=False, rounds=1, fails=()):
    """a placed figure, a deck of one slide, the record of its whole build - and, asked, its walk review"""
    mdir = os.path.join(course, "modules", "module%02d" % module)
    put(os.path.join(os.path.dirname(cs.paths(course, module)["script"]), "M%02d.build.json" % module),
        {"screens": {"s01": {"figure": "s01.n2d.json"}}})
    put(os.path.join(mdir, "presentation", "index.html"),
        '<html><body><section class="slide" id="s01" data-kind="Theory"><h2>A%d</h2></section></body></html>' % module)
    put(os.path.join(course, "working_claude", "_build", "M%02d_last.json" % module),
        {"inputs": "x", "fails": [], "whole_inputs": build_module.inputs_key(course, module), "factory": {"commit": "a" * 40}})
    if sign:
        d = walk_review.Deck(course, module)
        put(walk_review.review_file(course, module), {"rounds": rounds, "reviewed_by": "visual:1", "builders": ["build:1"],
            "slides": {s: {"ok": not fails, "fails": list(fails), "fingerprint": d.now(s), "round": rounds} for s in d.slides()}})


def course_in(tmp, name, modules=3):
    course = os.path.join(tmp, name, "course")
    put(os.path.join(course, "working_claude", "architecture.json"), {"modules": [
        {"module": n, "minutes": 40, "main_ilos": [{"id": str(n), "text": "Explain it"}],
         "sub_ilos": [{"id": "%d.1" % n, "text": "Name it", "main_ilo": str(n)}]} for n in range(1, modules + 1)]})
    put(os.path.join(course, "working_claude", "intake.json"), {"course_name": "Test course",
        "knowledge_base_decision": {"answer": "declined", "reason": "no source files", "decided": "2000-01-01"}})
    arch = json.load(io.open(os.path.join(course, "working_claude", "architecture.json"), encoding="utf-8"))
    arch["approved"] = {"by": "expert", "on": "2000-01-01", "ilo_map_hash": course_gate.current_hash(course)[0]}
    put(os.path.join(course, "working_claude", "architecture.json"), arch)
    return course


def shelf(course, *mods):
    for n in mods:
        put(os.path.join(course, "working_claude", "visuals", "M%02d_photo_shelf.json" % n), {"points": []})


def jobs_of(course, **change):
    s = rs.refresh(course, 30, change=lambda s: s.update(change) if change else None)
    return rs.plan(course, s)


def lessons(course, *mods):
    """the lessons of a finished wave, written and reported"""
    path = os.path.join(course, "working_claude", rs.LESSONS)
    before = io.open(path, encoding="utf-8").read() if os.path.isfile(path) else ""
    put(path, before + "## %s\n- nothing twice\n" % ", ".join("M%02d" % m for m in mods))
    return rs.done(course, None, "lessons", "L")


def age(course, seconds):
    then = time.time() - seconds
    for r, ds, fs in os.walk(course):
        for f in fs:
            os.utime(os.path.join(r, f), (then, then))


with tempfile.TemporaryDirectory() as tmp:
    c = course_in(tmp, "stages", 1)
    stage = lambda **kw: rs.state_of(c, 1, **kw)                                   # noqa: E731
    check("nothing yet: the photo shelf comes before the script", stage()["jobs"] == ["shelf"], stage())
    check("the shelf is not done before its file is there", rs.proven(c, 1, "shelf", {}) != "")
    shelf(c, 1)
    check("no script: write it", stage()["jobs"] == ["script"], stage())
    put(cs.paths(c, 1)["script"], {"screens": [{"id": "s01", "to_write": "the words"}]})
    check("a skeleton with screens to write is still at the script", stage()["stage"] == "script", stage())
    script_of(c, 1, approve=False)
    check("a draft script goes to the cold trainee", stage()["jobs"] == ["cold"], stage())
    script = cs.load(cs.paths(c, 1)["script"])
    finding = {"id": "s01", "kind": "missing", "what": "no term", "fix": "teach it"}
    put(cs.readiness_path(c, 1), {"script_hash": cs.content_hash(script), "findings": [finding]})
    check("an open finding: the writer fixes it", stage()["jobs"] == ["script-fix"], stage())
    put(cs.readiness_path(c, 1), {"script_hash": "older", "findings": [finding]})
    check("the script changed since that finding: read again", stage()["jobs"] == ["cold"], stage())
    put(cs.readiness_path(c, 1), {"script_hash": "older", "findings": []})
    check("reviewed and clean: on to its pictures, nobody's yes is waited for", stage()["jobs"] == ["pictures"] and not stage()["waiting"], stage())
    script_of(c, 1)
    check("approved, nothing placed: pictures", stage()["jobs"] == ["pictures"], stage())
    build = os.path.join(c, "working_claude", "script", "M01.build.json")
    put(build, {"screens": {"s01": {"figure": "assets/img/a.jpg"}}})
    check("a photo that is not there: pictures", stage()["jobs"] == ["pictures"] and "a.jpg" in stage()["note"], stage())
    put(os.path.join(c, "modules", "module01", "assets", "img", "a.jpg"), "picture")
    check("a photo with no verdict: the subject check", stage()["jobs"] == ["picture-check"], stage())
    put(build, {"screens": {"s01": {"figure": "s01.n2d.json"}}})
    check("placed and no build: build", stage()["jobs"] == ["build"], stage())
    build_of(c, 1)
    check("a whole build of these words and no review: review", stage()["jobs"] == ["review"], stage())
    put(build, {"screens": {"s01": {"figure": "s01.n2d.json", "why": "changed"}}})
    check("the build sheet changed since: build again", stage()["jobs"] == ["build"], stage())
    build_of(c, 1, sign=True, fails=["stop 1: cut"])
    check("a signed fail, first round: fix", stage()["jobs"] == ["fix"], stage())
    build_of(c, 1, sign=True, rounds=2, fails=["stop 1: cut"])
    check("a fail after two rounds is a person's, with the finished course: it holds no other module up",
          stage()["jobs"] == [] and stage()["stage"] == rs.AT_END and not stage()["waiting"] and "accepts" in stage()["note"], stage())
    rf = walk_review.review_file(c, 1)
    rev = json.load(io.open(rf, encoding="utf-8"))
    rev["per_unit"] = True
    for v in rev["slides"].values():
        v["round"] = 1
    put(rf, rev)
    check("another slide's two rounds do not send a slide in its first to the operator", stage()["jobs"] == ["fix"], stage())
    build_of(c, 1, sign=True)
    check("signed with nothing open: complete", stage()["stage"] == "complete", stage())
    os.remove(cs.paths(c, 1)["script"])
    check("an emptied module shows its stage from the files, not from what was said", stage()["stage"] == "script")

    # ---------------------------------------------------------------- the order rules
    c = course_in(tmp, "order", 4)
    shelf(c, 1, 2, 3, 4)
    jobs, why = jobs_of(c)
    check("module 1 is built before any other starts", jobs == [(1, "script")] and "M01" in why[0], (jobs, why))
    build_of(c, 1, sign=True)
    script_of(c, 1)
    build_of(c, 1, sign=True)
    jobs, why = jobs_of(c)
    check("module 1 signed: its lessons are written before any other starts", jobs == [(None, "lessons")], (jobs, why))
    code, line = rs.done(c, None, "lessons", "L")
    check("the lessons are not done before their part stands in the page", code == 1 and "## M01" in line, line)
    rs.course_mode.keep(c, mode="manual", by="owner")
    check("the lessons are done once it does", lessons(c, 1)[0] == 0)
    jobs, why = jobs_of(c)
    check("manual mode: they wait for the expert's check of module 1", jobs == [] and "--first-module-ok" in why[0], (jobs, why))
    s = rs.read_state(c)
    rs.write_state(c, dict(s, limits={"wave": 3, "builds": 1}))
    rs.course_mode.keep(c, first_module={"by": "expert", "on": "2000-01-01"})
    jobs, why = jobs_of(c)
    check("then the others start, a wave of them", jobs == [(2, "script"), (3, "script"), (4, "script")], (jobs, why))
    jobs, why = jobs_of(c, limits={"wave": 2, "builds": 1})
    check("and never more than --wave at once", jobs == [(2, "script"), (3, "script")], jobs)
    for n in (2, 3, 4):
        script_of(c, n)
        build_of(c, n)
        os.remove(os.path.join(c, "working_claude", "_build", "M%02d_last.json" % n))
    put(os.path.join(c, "working_claude", "_build", "M02_last.json"), {"fails": ["compile"]})
    jobs, why = jobs_of(c, limits={"wave": 4, "builds": 1})
    check("at most --builds full builds, and the rest is said", jobs == [(2, "build")] and any("build(s) at once" in x for x in why),
          (jobs, why))
    check("claim", rs.claim(c, 2, "build", "b2")[0] == 0)
    check("a claimed job is never listed again, and it holds the one build", jobs_of(c)[0] == [], jobs_of(c)[0])
    check("another agent cannot claim it", rs.claim(c, 2, "build", "other")[0] == 1)
    check("nor a second build past the limit", rs.claim(c, 3, "build", "b3")[0] == 1)
    check("done is refused while the files do not show it", rs.done(c, 2, "build", "b2")[0] == 1
          and "2:build" in rs.read_state(c)["claims"])
    build_of(c, 2)
    code, line = rs.done(c, 2, "build", "b2")
    check("done once they do", code == 0 and not rs.read_state(c)["claims"], line)
    jobs = jobs_of(c)[0]
    check("the next jobs: module 2's look, module 3's build", jobs == [(2, "review"), (3, "build")], jobs)
    rs.blocked(c, 3, "build", "b3", "no   Chrome\non this computer")
    md = io.open(os.path.join(c, "working_claude", rs.MD_FILE), encoding="utf-8").read()
    check("blocked is in the file, in one line, and the job is not offered", "no Chrome on this computer" in md
          and (3, "build") not in jobs_of(c)[0] and (4, "build") in jobs_of(c)[0], jobs_of(c)[0])
    check("RUN_STATUS.md names the command a fresh session runs", " next \"" in md and "run_status.py" in md, md[:600])
    check("claiming it again clears the block", rs.claim(c, 3, "build", "b3")[0] == 0 and not rs.read_state(c)["blocked"])

    # ---------------------------------------------------------------- stalls
    s = rs.read_state(c)
    s["claims"]["3:build"]["at"] -= 7200
    rs.write_state(c, s)
    age(c, 7200)
    code, lines = rs.stalled(c, 30)
    check("a claim with no file activity is given back and called stalled", code == 1 and any("M03 build" in x for x in lines)
          and not rs.read_state(c)["claims"], lines)
    check("...and offered again", (3, "build") in jobs_of(c)[0])
    rs.claim(c, 3, "build", "b3")
    age(c, 7200)
    s = rs.read_state(c)
    s["claims"]["3:build"]["at"] -= 7200
    rs.write_state(c, s)
    put(os.path.join(c, "working_claude", "_build", "M03_build.log"), "working")
    check("a claim whose module is being written is not stalled", rs.stalled(c, 30)[0] == 0 and rs.read_state(c)["claims"])
    rs.blocked(c, 3, "build", "b3", "stop")
    age(c, 7200)
    code, lines = rs.stalled(c, 30)
    check("unfinished work, nothing claimed, nothing written: stalled", code == 1 and "no job is claimed" in lines[-1], lines)

    # ---------------------------------------------------------------- the waves
    c = course_in(tmp, "waves", 7)
    shelf(c, *range(1, 8))
    script_of(c, 1)
    build_of(c, 1, sign=True)
    s = rs.read_state(c)
    rs.write_state(c, dict(s, limits={"wave": 2, "builds": 2}))
    jobs, why = jobs_of(c)
    check("a wave of the next modules opens, and the others are said to wait", jobs == [(2, "script"), (3, "script")]
          and any("M04, M05, M06, M07 wait: M02, M03" in x for x in why), (jobs, why))
    code, line = rs.claim(c, 4, "script", "w4")
    check("a job outside the open wave is refused with the reason", code == 1 and "outside the open wave (M02, M03)" in line, line)
    script_of(c, 2)
    build_of(c, 2, sign=True)
    check("one finished, one not: the wave is held", jobs_of(c)[0] == [(3, "script")], jobs_of(c))
    rs.claim(c, 3, "script", "w3")
    rs.blocked(c, 3, "script", "w3", "the programme lacks an outcome")
    jobs, why = jobs_of(c)
    check("a module that waits for a person holds nobody up, and is named", jobs == [(None, "lessons")]
          and any("M03 waits for a person and holds nobody up: script: the programme lacks" in x for x in why), (jobs, why))
    check("until the lessons are written the next one is refused", "lessons come first" in rs.claim(c, 4, "script", "w4")[1])
    lessons(c, 2, 3)
    jobs, why = jobs_of(c)
    check("the next wave opens", jobs == [(4, "script"), (5, "script")], (jobs, why))
    check("the blocked module is taken up again whenever the person has spoken", rs.claim(c, 3, "script", "w3")[0] == 0
          and rs.done(c, 3, "script", "w3")[0] == 1)
    rs.blocked(c, 3, "script", "w3", "still open")
    code, line = rs.claim(c, 7, "script", "w7", despite="do module 7 now")
    s = rs.read_state(c)
    md = io.open(os.path.join(c, "working_claude", rs.MD_FILE), encoding="utf-8").read()
    check("the owner's word lets a module into the wave, and it is written down", code == 0 and s["waves"][-1]["modules"] == ["4", "5", "7"]
          and s["despite"][0]["word"] == "do module 7 now" and "do module 7 now" in md, (line, s["waves"]))
    check("the default wave: about two helpers a module, 2 to 4", 2 <= rs.default_wave() <= 4)
    import limit_helpers
    was = limit_helpers.os.cpu_count
    limit_helpers.os.cpu_count = lambda: 14
    env = os.environ.pop("CF_HELPERS", None)
    check("... 4 on a computer with 14 cores", rs.default_wave() == 4)
    limit_helpers.os.cpu_count = was
    if env:
        os.environ["CF_HELPERS"] = env

    # ---------------------------------------------------------------- the photographs of a wave, in one go
    c = course_in(tmp, "photos", 4)
    shelf(c, 1, 2, 3, 4)
    script_of(c, 1)
    build_of(c, 1, sign=True)
    photo = {"picture": {"kind": "photo", "aspect": "16:9", "shows": "a pump on deck"}, "visual_kind": "photo"}
    script_of(c, 2, **photo)
    s = rs.read_state(c)
    rs.write_state(c, dict(s, limits={"wave": 2, "builds": 1}))
    jobs, why = jobs_of(c)
    check("the photographs wait until every script of the wave is reviewed", jobs == [(3, "script")], (jobs, why))
    script_of(c, 3, **photo)
    check("then they are chosen in one go", jobs_of(c)[0] == [(None, "photos")], jobs_of(c))
    check("not done while places are open", rs.done(c, None, "photos", "p")[0] == 1)
    import photo_plan
    photo_plan.make(c)
    from PIL import Image
    pump = os.path.join(tmp, "pump.png")
    Image.linear_gradient("L").resize((1700, 1000)).save(pump)
    photo_plan.pick(c, ["M02 s01"], "a cargo pump on deck", "p", file=pump, source="https://example.org/pump.jpg")
    photo_plan.leave(c, ["M03 s01"], "nothing true was found")
    code, line = rs.done(c, None, "photos", "p")
    check("done once each has a photograph or is left for a figure", code == 0, line)
    check("then one look for them all, beside the figures a module makes itself", jobs_of(c)[0] == [(None, "photo-check"), (3, "pictures")],
          jobs_of(c))
    check("not done without a verdict", rs.done(c, None, "photo-check", "k")[0] == 1)
    photo_plan.verdict(c, "p001", "k", {"sees": "a pump", "subject_match": "yes", "subject_kind": "component", "ship_context": "aboard",
                                        "wrong_subject": [], "people": "none"})
    put(photo_plan.sheet_of(c, 2)[0], {"module": 2, "screens": {}})
    check("nor before what passed is in its module", "not in the module yet" in rs.done(c, None, "photo-check", "k")[1])
    photo_plan.place(c)
    check("then the module is built", rs.done(c, None, "photo-check", "k")[0] == 0 and (2, "build") in jobs_of(c)[0], jobs_of(c))

    # ---------------------------------------------------------------- many agents at once
    c = course_in(tmp, "crowd", 12)
    for n in range(1, 13):
        script_of(c, n, approve=False)
    rs.write_state(c, dict(rs.read_state(c), waves=[{"modules": [str(n) for n in range(1, 13)], "opened": "-"}]))
    me = os.path.join(HERE, "run_status.py")
    ps = [subprocess.Popen([sys.executable, me, "claim", c, "--module", str(n), "--job", "cold", "--by", "a%d" % n],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE) for n in range(1, 13)]
    out = [p.communicate(timeout=180) for p in ps]
    check("twelve claims at once: every one is kept", all(p.returncode == 0 for p in ps) and len(rs.read_state(c)["claims"]) == 12,
          (out[:2], len(rs.read_state(c)["claims"])))
    check("no lock or half file is left", not [f for f in os.listdir(os.path.join(c, "working_claude")) if f.endswith((".tmp", ".lock"))])

    # ---------------------------------------------------------------- the briefs are the workflow's own
    if shutil.which("node"):
        c = course_in(tmp, "briefs", 2)
        script_of(c, 1, approve=False)
        for job, must in (("shelf", "photo_shelf.py"), ("script", "Write module 1's content script"), ("facts", "fact-checker"),
                          ("cold", "task-readiness"), ("script-fix", "Never approve the script"), ("pictures", "Picture pass for module 1"),
                          ("picture-check", "You did NOT pick them"), ("build", "BUILDER_CARD.md"), ("compose", "scene-composer"),
                          ("review", "sign-visual"), ("fix", "fix exactly them"), ("intake", "course_memory.py"),
                          ("outcomes", "Stage 2"), ("photos", "photo_plan.py"), ("photo-check", "You did NOT pick these"),
                          ("lessons", "## M01"), ("package", "compile_course.py")):
            m = None if job in rs.COURSE_JOBS else 1
            text = rs.brief(c, m, job)[0]
            check("brief %s: the workflow's words, the commands to claim and report" % job,
                  must in text and " claim " in text and "--job %s" % job in text and "@@" not in text, text[:400])
        check("a reader's model is the workflow's", rs.brief(c, 1, "cold")[1] == "sonnet" and rs.brief(c, 1, "build")[1] == "sonnet"
              and rs.brief(c, 1, "script")[1] == "the session's model")
        check("no brief approves anything", not any("approve \"" in rs.brief(c, 1, j)[0] or "--by \"AI" in rs.brief(c, 1, j)[0]
                                                    for j in ("script", "script-fix", "build")) and "Never use --approve" in rs.brief(c, None, "outcomes")[0])
        final = rs.brief(c, "final", "build")[0]
        check("the final assessment's brief names FINAL", "--module final" in final and "987" not in final, final[:400])
        r = subprocess.run([sys.executable, me, "next", c], capture_output=True, text=True, encoding="utf-8", timeout=180)
        check("next prints each job with its module, model and brief", r.returncode == 0 and "1 job(s) can start now" in r.stdout
              and "M01 | cold | model: sonnet" in r.stdout, r.stdout[:600] + r.stderr[-600:])
    else:
        print("  skip  node is not installed - the briefs were not checked")

print("\n%d failed" % len(FAILS) if FAILS else "\nall passed")
sys.exit(1 if FAILS else 0)
