# -*- coding: utf-8 -*-
"""run_status - the run's coordinator as a script: each module's state read from the files the factory writes, the jobs
that can start now, and one line in a file for every job an agent takes, finishes or cannot do.

    python run_status.py status  <course>
    python run_status.py next    <course> [--wave N] [--builds 1]
    python run_status.py claim   <course> --module N --job <kind> [--by <name>] [--despite "<the owner's word>"]
    python run_status.py done    <course> --module N --job <kind> [--by <name>]
    python run_status.py blocked <course> --module N --job <kind> [--by <name>] --note "<one line>"
    python run_status.py stalled <course> [--minutes 30]
    python run_status.py found   <course> [--modules 2,3,4,5]

<course> is the master folder or its course\\ folder. --module is a number or "final"; the course's own jobs (intake,
outcomes, photos, photo-check, lessons, package) take no --module.

Modules go in waves: no job of a module outside the open wave starts until every module of it is finished (built, reviewed,
signed) or waits for a person; such a module is named and holds nobody up. Between two waves the job "lessons" writes what
the wave's checks found more than once into RUN_LESSONS.md, which every later brief names. The wave's size is --wave, by
default half of the helpers that may work at once (hooks/limit_helpers.py), 2 to 4. The first module is a wave of its own.
In a wave, once its scripts are reviewed, the photographs are chosen in one go (photos) and looked at once (photo-check).

How the course is approved is its mode (course_mode.py): nothing here waits for a person but, in manual mode, the course
plan and the look at module 1. What a person decides at the end - AI pictures, a fail left after two rounds - leaves its
module at the stage "for the end", which holds nothing up.

It holds no opinion: a module's stage comes from the script and its approval, the fact check, the cold read, the picture
verdicts, the build's record, the walk review and the package - never from what an agent says. `done` is refused when the
files do not show the job. A job's brief is the text orchestration/workflows/build_course.js would give its agent.

Kept in working_claude: RUN_STATUS.json (claims, blocked and stalled jobs, the last table) and RUN_STATUS.md (the same
for a person, or for a fresh coordinator session, which needs nothing else). Several agents write at once: a lock file
and atomic replace.
"""
from __future__ import annotations

import argparse
import contextlib
import glob
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
CF = os.path.dirname(HERE)
SKILLS = os.path.dirname(CF)
COMPILE = os.path.join(CF, "compile", "scripts")
MEASURE = os.path.join(SKILLS, "course-module-ux", "measure", "scripts")
for p in (HERE, COMPILE, MEASURE):
    if p not in sys.path:
        sys.path.append(p)
import workspace  # noqa: E402
import content_script as cs  # noqa: E402
import course_mode  # noqa: E402
import photo_plan  # noqa: E402

STATE_FILE = "RUN_STATUS.json"
MD_FILE = "RUN_STATUS.md"
LOCK_FILE = "RUN_STATUS.lock"
STALL_MINUTES = 30
LOCK_STALE = 60                       # s: a lock this old was left by a process that died
BUILDS = ("build", "fix")             # the jobs that run a full build
COURSE_JOBS = ("intake", "outcomes", "photos", "photo-check", "lessons", "package")
LESSONS = "RUN_LESSONS.md"
BEFORE_PHOTOS = ("photo shelf", "script", "script review", "script fix")     # a module here has no settled wishes yet
JOBS = ("shelf", "script", "facts", "cold", "script-fix", "pictures", "picture-check", "build", "compose", "review",
        "fix") + COURSE_JOBS
AT_END = "for the end"                # what is left is a person's, with the finished course (course_mode.py)
FINISHED = ("complete", AT_END)
MODELS = {None: "the session's model"}
FINAL_STAND_IN = 987                  # the workflow numbers modules; the final assessment is asked for under this one


def load(path, default=None):
    try:
        with io.open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def replace(path, text):
    """atomic: a reader sees the old file or the new one, never a half of either"""
    tmp = "%s.%d.tmp" % (path, os.getpid())
    with io.open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    for k in range(50):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:          # Windows: someone is reading the old file this instant
            time.sleep(0.05 * (1 + k % 5))
    os.replace(tmp, path)


@contextlib.contextmanager
def locked(course, wait=60.0):
    path = workspace.claude_path(course, LOCK_FILE)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    end = time.time() + wait
    while True:
        try:
            os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except (FileExistsError, PermissionError):
            with contextlib.suppress(OSError):
                if time.time() - os.path.getmtime(path) > LOCK_STALE:
                    os.remove(path)
                    continue
            if time.time() > end:
                raise TimeoutError("another process holds %s" % path)
            time.sleep(0.05)
    try:
        yield
    finally:
        with contextlib.suppress(OSError):
            os.remove(path)


def default_wave():
    """how many modules at once: about two helpers a module, of those that may work at once on this computer"""
    hooks = os.path.join(os.path.dirname(SKILLS), "hooks")
    if hooks not in sys.path:
        sys.path.append(hooks)
    try:
        import limit_helpers
        return min(4, max(2, (limit_helpers.base() + 1) // 2))
    except ImportError:
        return 4


def read_state(course):
    s = load(workspace.claude_path(course, STATE_FILE), {}) or {}
    for k in ("claims", "blocked", "stalled", "composed", "package"):
        s.setdefault(k, {})
    s.setdefault("limits", {"wave": default_wave(), "builds": 1})
    s.setdefault("waves", [])             # [{"modules": ["2", "3"], "opened", "lessons": {"by", "on"} once written}]
    return s


def write_state(course, s):
    replace(workspace.claude_path(course, STATE_FILE), json.dumps(s, indent=1, ensure_ascii=False))


def key(module, job):
    return job if job in COURSE_JOBS else "%s:%s" % (module, job)


def name_of(k):
    m, _, j = k.rpartition(":")
    return "%s %s" % (cs.mid(m) if m.isdigit() else m.upper(), j) if m else j


# --------------------------------------------------------------------------------------------- what the files say
def modules(course):
    """[1, 2, ... , "final"] - architecture.json's modules, and the final assessment once it has a script"""
    arch = load(workspace.claude_path(course, "architecture.json"), {}) or {}
    nums = []
    for m in arch.get("modules") or []:
        with contextlib.suppress(TypeError, ValueError):
            nums.append(int(m.get("module")))
    out = sorted(set(nums))
    if os.path.isfile(cs.paths(course, "final")["script"]):
        out.append("final")
    return out


def readiness(course, module):
    """(the cold trainee's record or None, its findings not yet cleared)"""
    rec = load(cs.readiness_path(course, module))
    if not isinstance(rec, dict):
        return None, []
    return rec, [f for f in rec.get("findings") or [] if isinstance(f, dict) and not str(f.get("cleared") or "").strip()]


def facts(course, module, script):
    """(lines the fact-checker has not judged, lines it could not prove) - none for a course with no knowledge base"""
    import fact_check
    if not fact_check.course_kbs(course):
        return [], []
    st = fact_check.status(course, module, script, "script")
    return st["unchecked"], st["unproven"]


def sheet_of(course, module):
    import compile_module as cm
    return load(cm.build_path(course, module), {}) or {}


def placed(sheet):
    """the build sheet names at least one picture or figure"""
    return any(isinstance(b, dict) and any(b.get(k) for k in ("figure", "custom_figure", "tiles", "photo_to_take"))
               for b in (sheet.get("screens") or {}).values())


def module_folder(course, module):
    import compile_module as cm
    return cm.module_folder(course, module)[0]


def pictures(course, module):
    """(photos with no current verdict, photos whose verdict fails, photos named that are not there)"""
    import picture_check
    import precheck
    mdir = module_folder(course, module)
    missing = sorted({rel for _, rel, _ in precheck.sheet_photos(sheet_of(course, module))
                      if not os.path.isfile(os.path.join(mdir, rel))})
    look, fail = [], []
    for n in picture_check.needs(course, module):
        if n["state"] in ("none", "stale"):
            look.append(n["file"])
        elif n["state"] == "fail":
            fail.append(n["file"])
    return look, fail, missing


def scene_specs(course, module):
    """the 3D-kit specs the build sheet names"""
    figs = workspace.claude_path(course, "figures", cs.mid(module))
    names = [str(b.get("figure") or "") for b in (sheet_of(course, module).get("screens") or {}).values() if isinstance(b, dict)]
    return [os.path.join(figs, n) for n in sorted(names) if n.endswith(".kit3d.json") and os.path.isfile(os.path.join(figs, n))]


def digest(paths):
    h = hashlib.sha256()
    for p in paths:
        with contextlib.suppress(OSError), open(p, "rb") as f:
            h.update(f.read())
    return h.hexdigest()[:16]


def build_record(course, module):
    m = cs.mid(module)
    return load(workspace.claude_path(course, "_build", m + "_last.json"), {}) or {}


def built(course, module):
    """the last whole PASS was built from the words and the build sheet as they are, and nothing but the course package
    (judged after assembly) has failed since"""
    import build_module
    import walk_review
    last = build_record(course, module)
    return bool(last.get("whole_inputs") and last["whole_inputs"] in (build_module.inputs_key(course, module),
                                                                      build_module.inputs_key(course, module, bytes_only=True))
                and not set(last.get("fails") or []) - {"course package"} and walk_review.deck_file(course, module))


def building(course, module):
    """a build of this module is running now"""
    import browser_slots
    rec = load(workspace.claude_path(course, "_build", cs.mid(module) + "_running.json"), {}) or {}
    return rec.get("exit") is None and bool(rec.get("pid")) and browser_slots.alive(int(rec["pid"]))


def approved(script):
    return cs.cleared(script)


def review(course, module):
    """(walk_review.verify's kind, rounds used, the open fails) - kind "" = signed with nothing open"""
    import walk_review
    ok, kind, msg = walk_review.verify(course, module)
    rev = load(walk_review.review_file(course, module), {}) or {}
    fails = walk_review.open_fails(course, module) if rev else []
    rounds = int(rev.get("rounds", 0) or 0)
    if fails and rounds >= walk_review.MAX_ROUNDS:              # rounds are a unit's own: one still in its first is fixed first
        d = walk_review.Deck(course, module)
        failing = [k for k, v in (rev.get("slides") or {}).items() if walk_review.is_open(v)]
        rounds = rounds if len(d.spent(failing)) == len(failing) else 1
    return ("" if ok else kind), rounds, fails, msg


def shelf_of(course, module):
    """the module's photo shelf (photo_shelf.py), None before it is made"""
    return load(workspace.claude_path(course, "visuals", "%s_photo_shelf.json" % cs.mid(module)))


def state_of(course, module, composed=None):
    """{"module", "stage", "jobs": [kinds that may start], "waiting": who a person is needed for, "note"}"""
    def at(stage, jobs=(), waiting="", note=""):
        return {"module": module, "stage": stage, "jobs": list(jobs), "waiting": waiting, "note": note}

    final = module == "final"
    path = cs.paths(course, module)["script"]
    script = load(path)
    if not isinstance(script, dict) and not final and shelf_of(course, module) is None:
        return at("photo shelf", ["shelf"], note="no photograph has been looked for yet")
    if not isinstance(script, dict) or not script.get("screens") or any(s.get("to_write") for s in script["screens"]):
        return at("script", ["script"], note="no script" if not isinstance(script, dict) else "screens still to write")
    if not approved(script):
        unchecked, unproven = facts(course, module, script)
        rec, open_ = readiness(course, module)
        jobs = ["facts"] if unchecked else []
        if not final and (rec is None or (open_ and rec.get("script_hash") != cs.content_hash(script))):
            jobs.append("cold")
        if jobs:
            return at("script review", jobs, note="%d line(s) not fact-checked" % len(unchecked) if unchecked else
                      "the cold trainee has not read it")
        if unproven or open_:
            return at("script fix", ["script-fix"], note="%d unproven line(s), %d open cold-read finding(s)"
                      % (len(unproven), len(open_)))
    import course_gate
    changed = course_gate.basis_changes(course, module, script["based_on"]) if script.get("based_on") and cs.approved(script) else []
    if changed:                                                 # words nobody approved are checked again by the build
        return at("approval", waiting="the outcomes changed since a person approved the script: approve it again",
                  note="; ".join(changed)[:200])
    ready = built(course, module)
    chosen = photo_plan.status(course, module, script) if not ready else None
    if chosen and chosen["open"]:
        return at("photo plan", note="%d photograph(s) to choose in the course's photo plan" % len(chosen["open"]))
    if chosen and (chosen["look"] or chosen["place"]):
        return at("photo check", note="%d of its pictures wait for the course's one picture check" % len(chosen["look"] + chosen["place"]))
    if chosen and chosen["wrong"]:
        return at("photo check", waiting="%s is wrong: mend it in the factory's fix window before a module with it is built, then photo_plan.py make"
                  % ", ".join(chosen["wrong"]))
    if chosen and chosen["figures"]:
        return at("pictures", ["pictures"], note="no photograph was found, a figure is to be made: " + ", ".join(chosen["figures"]))
    if not ready and not placed(sheet_of(course, module)):
        return at("pictures", ["pictures"], note="the build sheet places no picture or figure")
    look, fail, missing = pictures(course, module)
    if fail or missing:
        return at("pictures", ["pictures"], note="; ".join(x for x in (
            "failed the subject check: " + ", ".join(fail) if fail else "",
            "not in the module folder: " + ", ".join(missing) if missing else "") if x))
    if look:
        return at("picture check", ["picture-check"], note="%d picture(s) with no current verdict" % len(look))
    if building(course, module):
        return at("build", note="a build is running")
    if not ready:
        last = build_record(course, module)
        why = "failed: " + ", ".join(last["fails"]) if last.get("fails") else \
            "the script or build sheet changed since the last whole build" if last.get("whole_inputs") else "no whole build"
        return at("build", ["build"], note=why)
    kind, rounds, fails, msg = review(course, module)
    if not kind:
        return at("complete")
    specs = scene_specs(course, module)
    if specs and not rounds and (composed or {}).get(str(module)) != digest(specs):
        return at("compose", ["compose"], note="%d 3D scene(s) to compose" % len(specs))
    if kind == "ai_unchecked":
        return at(AT_END, note=msg[:200])
    if fails and rounds >= 2:
        return at(AT_END, note="%d fail(s) after two rounds: a person accepts or reopens (walk_review.py accept / reopen)" % len(fails))
    if kind == "failing":
        return at("fix", ["fix"], note="%d open fail(s): %s" % (len(fails), "; ".join(fails)[:160]))
    return at("review", ["review"], note="walk review " + kind)


def evaluate(course, module, s):
    """state_of, and a module whose files cannot be read is said so instead of ending the run's table"""
    try:
        return state_of(course, module, s["composed"])
    except Exception as why:                                    # noqa: BLE001
        return {"module": module, "stage": "unreadable", "jobs": [], "waiting": "read the error", "note": repr(why)[:200]}


def activity(course, module=None):
    """the time of the newest file of a module's own (None: of the whole run) - 0 when there is none"""
    work = workspace.claude_path(course)
    roots = []
    if module is None:
        roots = [os.path.join(work, x) for x in ("_build", "figures", "script", "fact_check", "picture_checks", "visuals", photo_plan.FOLDER)]
        roots += [os.path.join(course, "modules"), os.path.join(work, "architecture.json"), os.path.join(work, photo_plan.PLAN),
                  os.path.join(work, "pedagogy_review.json"), os.path.join(work, "COURSE_STATE.md")]
    else:
        m = cs.mid(module)
        for sub, pat in (("script", m + ".*"), ("fact_check", m + "*"), ("picture_checks", m + "*"), ("_build", m + "_*")):
            roots += glob.glob(os.path.join(work, sub, pat))
        roots += [os.path.join(work, "figures", m), os.path.join(work, "_build", "walk", m), module_folder(course, module)]
    newest = 0
    for root in roots:
        files = [root] if os.path.isfile(root) else (os.path.join(r, f) for r, _, fs in os.walk(root) for f in fs)
        for f in files:
            with contextlib.suppress(OSError):
                newest = max(newest, os.path.getmtime(f))
    return newest


def parse_module(text):
    return "final" if str(text).strip().lower() == "final" else int(text)


def release_stalled(course, s, minutes, now=None):
    """a claim with no file activity for `minutes` is given back and kept in "stalled" until someone takes the job again"""
    now = now or time.time()
    for k, c in list(s["claims"].items()):
        m = k.rpartition(":")[0]
        module = parse_module(m) if m else None
        if module is not None and building(course, module):
            continue
        idle = now - max(c["at"], activity(course, module))
        if idle > minutes * 60:
            s["stalled"][k] = dict(c, idle_minutes=int(idle // 60))
            del s["claims"][k]


def course_row(course):
    """the course's own jobs before any module: the knowledge base, then the approved outcomes"""
    import course_gate
    if course_gate.kb_decision(course) is None:
        return {"stage": "intake", "jobs": ["intake"], "waiting": "", "note": "no knowledge base"}
    prog, arch = __import__("ilo_map").course_files(course)
    ok = course_gate.approval(arch)
    if not arch or not ok or ok["ilo_map_hash"] != course_gate.current_hash(course)[0]:
        page = os.path.isfile(os.path.join(course, workspace.REVIEW, "ARCHITECTURE_REVIEW.html"))
        page = page and course_mode.manual(course)
        return {"stage": "outcomes", "jobs": [] if page and arch else ["outcomes"],
                "waiting": "the expert approves the course plan (Stage 2 page)" if page and arch else "",
                "note": "the outcomes are not approved"}
    return {"stage": "modules", "jobs": [], "waiting": "", "note": ""}


def decks_digest(course, mods):
    import walk_review
    return digest([p for p in (walk_review.deck_file(course, m) for m in mods) if p])


def snapshot(course, s, only=None):
    """the table, written into the state: every module read again (only: that one, the rest kept)"""
    mods = modules(course)
    kept = {str(r["module"]): r for r in s.get("table") or []}
    table = []
    for m in mods:
        if only is None or str(m) == str(only) or str(m) not in kept:
            row = evaluate(course, m, s)
            row["activity"] = activity(course, m)
            pin = (load(workspace.claude_path(course, "FACTORY_PIN.json"), {}) or {}).get("commit")
            on = (build_record(course, m).get("factory") or {}).get("commit")
            row["behind_pin"] = bool(pin and on and on != pin)
        else:
            row = kept[str(m)]
        table.append(row)
    s["table"], s["course"] = table, course_row(course)
    s["decks"] = decks_digest(course, mods) if table and all(r["stage"] in FINISHED for r in table) else ""
    s["as_of"] = time.time()
    return table


# --------------------------------------------------------------------------------------------- the waves
def held(s, r):
    """why this module waits for a person - it holds nobody up - or \"\" """
    m = str(r["module"])
    if any(k.rpartition(":")[0] == m for k in s["claims"]):
        return ""                                             # another job of it still runs
    stop = ["%s: %s" % (k.rpartition(":")[2], c["note"]) for k, c in sorted(s["blocked"].items()) if k.rpartition(":")[0] == m]
    return "; ".join(stop) or r["waiting"]


def opened(s):
    """the modules of every wave so far - only they may be worked on"""
    return {m for w in s["waves"] for m in w["modules"]}


def in_work(s):
    """the rows of the open wave that keep the next one shut"""
    last = s["waves"][-1]["modules"] if s["waves"] else []
    return [r for r in s.get("table") or [] if str(r["module"]) in last and r["stage"] not in FINISHED and not held(s, r)]


def later(s):
    """the unfinished modules no wave has taken yet"""
    return [r for r in s.get("table") or [] if str(r["module"]) not in opened(s) and r["stage"] not in FINISHED]


def lessons_due(s):
    return bool(s["waves"] and later(s) and not in_work(s) and not s["waves"][-1].get("lessons"))


def turn_wave(course, s):
    """opens the next wave once the open one is finished and its lessons are written: started modules first"""
    if s["course"]["stage"] != "modules" or in_work(s) or lessons_due(s):
        return
    table = s["table"]
    left = [r for r in later(s) if not held(s, r)]
    if not left:
        return
    if not any(build_record(course, r["module"]) for r in table[1:]):
        if table[0]["stage"] not in FINISHED:                 # the first module alone
            left = left[:1] if left[0] is table[0] else []
        elif course_mode.first_module_waits(course):
            return
    started = lambda r: os.path.isfile(cs.paths(course, r["module"])["script"])        # noqa: E731
    take = sorted(left, key=lambda r: not started(r))[:s["limits"]["wave"]]
    if take:
        s["waves"].append({"modules": [str(r["module"]) for r in take], "opened": when(time.time())})


def names(mods):
    return ", ".join(cs.mid(parse_module(m)) for m in mods)


def found(course, mods):
    """[lines] - what the checks, reviews and mends of these modules found, for the lessons between two waves"""
    out = []
    for m in mods:
        mid = cs.mid(m)
        said = []
        for p in (workspace.claude_path(course, "_build", mid + "_visual_notes.json"),
                  workspace.claude_path(course, "_build", "walk", mid, "visual.json"),
                  workspace.claude_path(course, "_build", "walk", mid, "visual_signed.json")):
            d = load(p, {}) or {}
            for f in d.get("fails") or []:
                said.append("review: %s" % (f.get("what") if isinstance(f, dict) else f))
            said += ["review note, %s: %s" % (k, v) for k, v in sorted((d.get("notes") or {}).items()) if v] \
                if isinstance(d.get("notes"), dict) else []
        for f, v in sorted((load(workspace.claude_path(course, "picture_checks", mid + ".json"), {}) or {}).items()):
            import picture_check
            why = picture_check.failing(v) if isinstance(v, dict) else ""
            said += ["picture check, %s: %s" % (os.path.basename(f), why)] if why else []
        said += ["cold trainee, %s: %s" % (f.get("id"), f.get("what")) for f in (load(cs.readiness_path(course, m), {}) or {}).get("findings") or []
                 if isinstance(f, dict)]
        said += ["last build failed: " + x for x in build_record(course, m).get("fails") or []]
        out += ["%s  %s" % (mid, " ".join(str(x).split())[:300]) for x in dict.fromkeys(said)]
    plan_ = photo_plan.load(course) or {}
    ids = {cs.mid(m) for m in mods}
    for p in plan_.get("places") or []:
        out += ["%s  photograph failed, %s: %s" % (p["module"], p["id"], photo_plan.verdict_fails(plan_["photos"][k]) or "")
                for k in p.get("failed") or [] if p["module"] in ids and k in plan_["photos"]]
    fixes = workspace.claude_path(course, "FACTORY_FIXES.md")
    if os.path.isfile(fixes):
        out.append("and the faults of the factory itself: %s" % fixes)
    return out


def when(t):
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(t)) if t else "-"


def blocker(s, r):
    m = r["module"]
    mine = lambda d: [(k, v) for k, v in d.items() if k.rpartition(":")[0] == str(m)]   # noqa: E731
    out = ["%s claimed by %s" % (name_of(k), c["by"]) for k, c in mine(s["claims"])]
    out += ["BLOCKED %s: %s" % (k.rpartition(":")[2], c["note"]) for k, c in mine(s["blocked"])]
    out += ["STALLED %s (%s, %d min)" % (k.rpartition(":")[2], c["by"], c["idle_minutes"]) for k, c in mine(s["stalled"])]
    if r["waiting"]:
        out.append("waiting: " + r["waiting"])
    if r["note"]:
        out.append(r["note"])
    if r.get("behind_pin"):
        out.append("built on another factory commit than the pin")
    return " - ".join(out) or "-"


def package_line(s):
    if not s.get("decks"):
        return "package: not yet - modules are unfinished"
    if s["package"].get("decks") == s["decks"]:
        return "package: checked %s" % s["package"].get("on", "")
    return "package: not checked for these decks"


def table_lines(s):
    rows = s.get("table") or []
    lines = ["%-6s %-14s %-17s %s" % ("module", "stage", "last file", "blocks it")]
    for r in rows:
        lines.append("%-6s %-14s %-17s %s" % (cs.mid(r["module"]), r["stage"], when(r.get("activity")), blocker(s, r)[:200]))
    done = sum(r["stage"] in FINISHED for r in rows)
    c = s.get("course") or {}
    if c.get("stage") not in (None, "modules"):
        lines.append("course: %s - %s" % (c["stage"], c.get("waiting") or c.get("note")))
    lines.append("%d of %d module(s) complete; %s" % (done, len(rows), package_line(s)))
    if s.get("waves"):
        n, w = len(s["waves"]), s["waves"][-1]
        lines.append("wave %d: %s%s" % (n, names(w["modules"]), "" if in_work(s) else " - finished, its lessons come next" if lessons_due(s)
                                        else " - finished"))
        lines += ["%s waits for a person and holds nobody up: %s" % (cs.mid(r["module"]), held(s, r)[:160])
                  for r in rows if str(r["module"]) in opened(s) and r["stage"] not in FINISHED and held(s, r)]
        if s.get("despite"):
            lines += ["let into a wave: %s, %s - \"%s\" (%s)" % (cs.mid(parse_module(d["module"])), d["job"], d["word"], d["by"])
                      for d in s["despite"]]
    return lines


def render(course, s):
    me = 'python "%s"' % os.path.join(HERE, "run_status.py").replace("\\", "/")
    c = course.replace("\\", "/")
    flags = " --wave %d --builds %d" % (s["limits"]["wave"], s["limits"]["builds"])
    lines = ["# Run status", "", "Written by run_status.py, %s. Do not edit." % when(s.get("as_of")), "",
             "## To go on (a coordinator session: run this, start the agents it lists, end your turn)", "",
             "    %s next \"%s\"%s" % (me, c, flags), "",
             "Rules: orchestration/GUIDE.md and RUN_RULES.md of this factory. Module 1 first: %s." % (
                 "in manual mode the others start once the expert has checked it (course_mode.py --first-module-ok)"
                 if course_mode.manual(course) else "the others start once its review is signed (automatic mode)"), "",
             "## Modules", "", "```"] + table_lines(s) + ["```", ""]
    for title, d, say in (("Claimed", s["claims"], lambda v: "%s since %s" % (v["by"], when(v["at"]))),
                          ("Blocked", s["blocked"], lambda v: "%s: %s" % (v["by"], v["note"])),
                          ("Stalled - given back", s["stalled"], lambda v: "%s, nothing written for %d min" % (v["by"], v["idle_minutes"]))):
        if d:
            lines += ["## " + title, ""] + ["- %s - %s" % (name_of(k), say(v)) for k, v in sorted(d.items())] + [""]
    replace(workspace.claude_path(course, MD_FILE), "\n".join(lines))


def save(course, s):
    write_state(course, s)
    render(course, s)


def refresh(course, minutes, only=None, change=None):
    """under the lock: stalled claims given back, the table read again, both files written -> the state"""
    with locked(course):
        s = read_state(course)
        if change:
            change(s)
        release_stalled(course, s, minutes)
        snapshot(course, s, only)
        turn_wave(course, s)
        save(course, s)
    return s


# --------------------------------------------------------------------------------------------- the jobs and their briefs
SHIM = r"""
const fs = require('fs')
const A = JSON.parse(process.env.CF_WORKFLOW_ARGS)
const src = fs.readFileSync(process.env.CF_WORKFLOW_JS, 'utf8').replace(/export const meta = \{[\s\S]*?\n\}\n/, '')
const got = {}
const answers = { 'intake:kb': { kb_ok: true, skipped: [] }, outcomes: { modules: [], approved: false }, gate: { open: true },
  'script-fix': { approved: true }, facts: { said: '@@FACTS@@' }, cold: { said: '@@COLD@@' },
  photos: { open: 0 }, 'photo-check': { failed: [] }, 'picture-check': { failed: ['@@FAILED@@'] }, 'picture-check2': { failed: [] }, build: { clean: true }, fix: { clean: true },
  visual: { signed: true, fails: ['@@FAILS@@'] }, visual2: { signed: true, fails: [] } }
const agent = async (prompt, o) => {
  got[o.label] = { prompt, model: o.model || null }
  return answers[o.label] || answers[o.label.split(':')[0]] || {}
}
const F = Object.getPrototypeOf(async () => {}).constructor
new F('args', 'agent', 'parallel', 'phase', src)(A, agent, (fs_) => Promise.all(fs_.map((f) => f())), () => {})
  .then(() => process.stdout.write(JSON.stringify(got)))
"""


def workflow_prompts(args):
    """{label: {"prompt", "model"}} - build_course.js run with agents that only write down what they are asked"""
    node = shutil.which("node")
    if not node:
        raise RuntimeError("node is not installed - the briefs are written by orchestration/workflows/build_course.js")
    env = dict(os.environ, CF_WORKFLOW_ARGS=json.dumps(args),
               CF_WORKFLOW_JS=os.path.join(CF, "orchestration", "workflows", "build_course.js"))
    r = subprocess.run([node, "-"], input=SHIM, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode or not r.stdout.strip():
        raise RuntimeError("build_course.js could not be read for briefs: " + (r.stderr or "no output")[-800:])
    return json.loads(r.stdout)


def args_for(course, mods):
    title = str((load(workspace.claude_path(course, "intake.json"), {}) or {}).get("course_name") or
                os.path.basename(workspace.master_of(course)))
    a = {"master": workspace.master_of(course).replace("\\", "/"), "title": title, "factory": CF.replace("\\", "/"),
         "first_ok": True, "wave": 99}
    if mods:
        a["modules"] = mods
    return a


def footer(course, module, job):
    me = 'python "%s"' % os.path.join(HERE, "run_status.py").replace("\\", "/")
    where = '"%s"%s --job %s --by "<your name>"' % (course.replace("\\", "/"),
                                                    "" if job in COURSE_JOBS else " --module %s" % module, job)
    return ("\n\nREPORT IN THE FILE, never by a message to another session. Before you start:\n    %s claim %s\n"
            "When the files hold your work:\n    %s done %s\nWhen you cannot finish it:\n    %s blocked %s --note \"<one line>\"\n"
            "If claim is refused, someone else has the job: stop. Answer whoever started you in one line."
            % (me, where, me, where, me, where))


def brief(course, module, job, rounds=0):
    """-> (the brief's text, the model): build_course.js's own prompt for this job, its placeholders filled from the files"""
    if job in COURSE_JOBS:
        mods = [m for m in modules(course) if m != "final"]
        if job == "lessons":
            s = read_state(course)
            last = [FINAL_STAND_IN if m == "final" else int(m) for m in (s["waves"][-1]["modules"] if s["waves"] else ["1"])]
            p = workflow_prompts(dict(args_for(course, last + [FINAL_STAND_IN + 1]), wave=len(last)))["lessons"]
            p["prompt"] = p["prompt"].replace("M%d" % FINAL_STAND_IN, "FINAL").replace(str(FINAL_STAND_IN), "final")
        elif job in ("photos", "photo-check"):
            p = workflow_prompts(args_for(course, [1]))[job]
        elif job == "package":
            p = workflow_prompts(args_for(course, mods or [1]))["package"]
        else:
            p = workflow_prompts(args_for(course, None))["intake:kb" if job == "intake" else "outcomes"]
        return p["prompt"] + footer(course, module, job), MODELS.get(p["model"], p["model"])
    n = FINAL_STAND_IN if module == "final" else module
    got = workflow_prompts(args_for(course, [n]))
    label = {"shelf": "shelf", "script": "script", "facts": "facts", "cold": "cold", "script-fix": "script-fix",
             "pictures": "pictures", "picture-check": "picture-check", "build": "build", "compose": "compose3d",
             "review": "visual2" if rounds else "visual", "fix": "fix"}[job]
    failed = pictures(course, module)[1] if job == "pictures" and os.path.isfile(cs.paths(course, module)["script"]) else []
    if failed:
        label = "pictures2"
    p = got["%s:%d" % (label, n)]
    text = p["prompt"]
    m, check = cs.mid(module), 'python "%s/scripts/fact_check.py" fixes "%s" --module %s' % (
        CF.replace("\\", "/"), course.replace("\\", "/"), module)
    if "@@FACTS@@" in text:
        text = text.replace("@@FACTS@@", "Its verdicts are in working_claude/fact_check/%s.json; its change list is made by\n"
                                         "    %s" % (m, check))
        open_ = readiness(course, module)[1]
        text = text.replace("@@COLD@@", "\n".join("- %s (%s): %s - fix: %s" % (f.get("id"), f.get("kind"), f.get("what"),
                                                                             f.get("fix")) for f in open_) or "(nothing open)")
    if "@@FAILED@@" in text:
        text = text.replace("@@FAILED@@", "\n".join(failed))
    if "@@FAILS@@" in text:
        text = text.replace("@@FAILS@@", "\n".join(review(course, module)[2]))
    if module == "final":
        folder = os.path.basename(module_folder(course, module))
        for a, b in (("M%d" % n, "FINAL"), ("module%d" % n, folder), ("--module %d" % n, "--module final"),
                     (":%d (" % n, ":final ("), ("module %d" % n, "the final assessment")):
            text = text.replace(a, b)
    return text + footer(course, module, job), MODELS.get(p["model"], p["model"])


def plan(course, s):
    """-> ([(module or None, job)] that can start now, [why others wait])"""
    wave, builds = s["limits"]["wave"], s["limits"]["builds"]
    taken = set(s["claims"]) | set(s["blocked"])
    c = s["course"]
    if c["stage"] != "modules":
        return [(None, j) for j in c["jobs"] if j not in taken], [c["waiting"] or c["note"]]
    table = s["table"]
    if not table:
        return [], ["architecture.json names no module"]
    if all(r["stage"] in FINISHED for r in table):
        due = s["decks"] and s["package"].get("decks") != s["decks"]
        return ([(None, "package")] if due and "package" not in taken else []), []
    why = []
    first, rest = table[0], table[1:]
    others_built = any(build_record(course, r["module"]) for r in rest)
    rows = [r for r in table if str(r["module"]) in opened(s)]
    jobs = []
    if first["stage"] not in FINISHED and not others_built:
        if rest:
            why.append("%s is built and looked at before any other module starts" % cs.mid(first["module"]))
    elif rest and course_mode.first_module_waits(course) and not others_built:
        why.append("manual mode: the expert checks %s's deck first; then: course_mode.py <course> --first-module-ok --by "
                   "\"<name>\"" % cs.mid(first["module"]))
    elif in_work(s) and later(s):
        why.append("%s wait: %s of the open wave are not finished" % (names(r["module"] for r in later(s)),
                                                                      names(r["module"] for r in in_work(s))))
    why += ["%s waits for a person and holds nobody up: %s" % (cs.mid(r["module"]), held(s, r)) for r in rows
            if r["stage"] not in FINISHED and held(s, r) and not r["waiting"]]
    why += ["the course's job %s is blocked: %s" % (k, c["note"]) for k, c in sorted(s["blocked"].items()) if k in COURSE_JOBS]
    if lessons_due(s):
        jobs.append((None, "lessons"))
    at = {r["stage"] for r in rows if not held(s, r)}         # the photographs: once every script at work is reviewed
    if not at & set(BEFORE_PHOTOS):
        jobs += [(None, "photos")] if "photo plan" in at else [(None, "photo-check")] if "photo check" in at else []
    jobs = [j for j in jobs if j[1] not in taken and not (j[1] == "photo-check" and "photos" in s["claims"])]
    claimed = {k.rpartition(":")[0] for k in s["claims"] if ":" in k}
    running = {str(r["module"]) for r in table if r["note"] == "a build is running"}
    busy = claimed | running
    used_builds = len({k.rpartition(":")[0] for k in s["claims"] if k.rpartition(":")[2] in BUILDS} | running)
    used = len(busy)
    started = lambda r: os.path.isfile(cs.paths(course, r["module"])["script"])        # noqa: E731
    for r in sorted(rows, key=lambda r: not started(r)):
        m = str(r["module"])
        free = [j for j in r["jobs"] if key(r["module"], j) not in taken]
        if m in claimed:
            holding = {k.rpartition(":")[2] for k in s["claims"] if k.rpartition(":")[0] == m}
            if holding <= {"facts", "cold"}:                  # the two readers work side by side; anything else is alone
                jobs += [(r["module"], j) for j in free if j in ("facts", "cold")]
            continue
        if not free or m in running or any(k.rpartition(":")[0] == m for k in s["blocked"]):
            continue                                          # waiting for a person holds no place in the wave
        if used >= wave:
            continue
        used += 1
        for j in free:
            if j in BUILDS:
                if used_builds >= builds:
                    why.append("%s %s waits: %d build(s) at once" % (cs.mid(r["module"]), j, builds))
                    continue
                used_builds += 1
            jobs.append((r["module"], j))
    return jobs, why


# --------------------------------------------------------------------------------------------- what an agent reports
def proven(course, module, job, s):
    """"" when the files show the job is done, else what they still show"""
    if job == "intake":
        import course_gate
        return "" if course_gate.kb_decision(course) else "no knowledge-base decision is recorded"
    if job == "outcomes":
        ok = os.path.isfile(os.path.join(course, workspace.REVIEW, "ARCHITECTURE_REVIEW.html")) and modules(course)
        return "" if ok else "there is no architecture.json with modules and ARCHITECTURE_REVIEW.html"
    if job == "package":
        r = subprocess.run([sys.executable, os.path.join(HERE, "check_course_package.py"), workspace.master_of(course)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        said = r.stdout + r.stderr
        found = said.split("classroom:", 1)[-1].split("Worth a look")[0]      # its list of things to fix, else what it said
        lines = [x.strip() for x in found.splitlines() if x.strip()][:3]
        return "" if r.returncode == 0 else "check_course_package.py does not pass: " + " / ".join(lines)[:600]
    if job in ("photos", "photo-check"):
        left = photo_plan.problems(course) if job == "photos" else photo_plan.to_look_at(course)
        return "%d thing(s) left: %s" % (len(left), "; ".join(left)[:600]) if left else ""
    if job == "lessons":
        last = s["waves"][-1]["modules"] if s["waves"] else []
        head = [x for x in (read_text(workspace.claude_path(course, LESSONS))).splitlines() if x.startswith("## ")]
        return "" if any(all(cs.mid(parse_module(m)) in x for m in last) for x in head) else \
            "%s has no part headed \"## %s\"" % (LESSONS, names(last))
    if job == "shelf":
        return "" if shelf_of(course, module) is not None else "there is no photo shelf (photo_shelf.py make)"
    script = load(cs.paths(course, module)["script"])
    if not isinstance(script, dict) or not script.get("screens"):
        return "there is no script"
    row = state_of(course, module, s["composed"])
    now = "it is at: %s (%s)" % (row["stage"], row["note"] or row["waiting"])
    if job == "script":
        return "" if row["stage"] != "script" else now
    if job == "facts":
        left = facts(course, module, script)[0]
        return "%d line(s) are not judged" % len(left) if left else ""
    if job == "cold":
        rec, open_ = readiness(course, module)
        return "" if rec and (not open_ or rec.get("script_hash") == cs.content_hash(script)) else \
            "no cold read of the script as it is"
    if job == "script-fix":
        before = (s["claims"].get(key(module, job)) or {}).get("script")
        if approved(script) or (before and before != cs.content_hash(script)):
            return ""
        return "" if not facts(course, module, script)[1] and not readiness(course, module)[1] else \
            "the script is unchanged and findings are open"
    if job == "pictures":
        if not placed(sheet_of(course, module)):
            return "the build sheet places no picture or figure"
        _, fail, missing = pictures(course, module)
        return "failed or missing: " + ", ".join(fail + missing) if fail or missing else ""
    if job == "picture-check":
        look = pictures(course, module)[0]
        return "no current verdict: " + ", ".join(look) if look else ""
    if job in BUILDS:
        if not built(course, module):
            return "no whole build passes from the words and build sheet as they are"
        return "the walk review still has the same open fails" if job == "fix" and review(course, module)[0] == "failing" else ""
    if job == "compose":
        bare = [os.path.basename(p) for p in scene_specs(course, module) if "\"view\"" not in io.open(p, encoding="utf-8").read()]
        return "no view set in: " + ", ".join(bare) if bare else ""
    kind = review(course, module)[0]
    return "the walk review is %s" % kind if kind in ("missing", "stale", "incomplete") else ""


def read_text(path):
    try:
        with io.open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def claim(course, module, job, by, despite=""):
    """-> (exit code, line). A module outside the open wave is refused; the owner's word lets it into the wave"""
    k = key(module, job)
    with locked(course):
        s = read_state(course)
        if module is not None and not s["waves"]:
            snapshot(course, s)
            turn_wave(course, s)
        if module is not None and str(module) not in opened(s):
            if not despite.strip():
                now = in_work(s)
                return 1, "Not claimed - %s is outside the open wave%s: %s. Only on the owner's word: --despite \"<their words>\"" % (
                    cs.mid(module), " (%s)" % names(s["waves"][-1]["modules"]) if s["waves"] else "",
                    "%s first" % names(r["module"] for r in now) if now else "the wave's lessons come first" if lessons_due(s)
                    else "it opens with run_status.py next")
            if not s["waves"]:
                s["waves"].append({"modules": [], "opened": when(time.time())})
            s["waves"][-1]["modules"].append(str(module))
            s.setdefault("despite", []).append({"module": str(module), "job": job, "by": by, "word": " ".join(despite.split()),
                                                "on": when(time.time())})
        c = s["claims"].get(k)
        if c and c["by"] != by:
            return 1, "Not claimed - %s is claimed by %s since %s" % (name_of(k), c["by"], when(c["at"]))
        others = {x for x in s["claims"] if x.rpartition(":")[2] in BUILDS and x != k}
        if job in BUILDS and len(others) >= s["limits"]["builds"]:
            return 1, "Not claimed - %d build(s) at once: %s" % (s["limits"]["builds"], ", ".join(map(name_of, others)))
        rec = {"by": by, "at": time.time()}
        script = load(cs.paths(course, module)["script"]) if module is not None else None
        if isinstance(script, dict):
            rec["script"] = cs.content_hash(script)
        s["claims"][k] = rec
        s["blocked"].pop(k, None)
        s["stalled"].pop(k, None)
        save(course, s)
    return 0, "Claimed %s for %s" % (name_of(k), by)


def done(course, module, job, by):
    k = key(module, job)
    s = read_state(course)
    left = proven(course, module, job, s)                     # outside the lock: the package check takes a while
    if left:
        return 1, "Refused - %s is not done: %s" % (name_of(k), left)

    def change(s):
        s["claims"].pop(k, None)
        s["blocked"].pop(k, None)
        s["stalled"].pop(k, None)
        if job == "compose":
            s["composed"][str(module)] = digest(scene_specs(course, module))
        if job == "lessons" and s["waves"]:
            s["waves"][-1]["lessons"] = {"by": by, "on": when(time.time())}
        if job == "package":
            s["package"] = {"decks": decks_digest(course, modules(course)), "on": when(time.time()), "by": by}

    refresh(course, STALL_MINUTES, only=module if module is not None else "-", change=change)
    return 0, "Done %s" % name_of(k)


def blocked(course, module, job, by, note):
    k = key(module, job)

    def change(s):
        s["claims"].pop(k, None)
        s["stalled"].pop(k, None)
        s["blocked"][k] = {"by": by, "at": time.time(), "note": " ".join(note.split())}

    refresh(course, STALL_MINUTES, only=module if module is not None else "-", change=change)
    return 0, "Blocked %s: %s" % (name_of(k), " ".join(note.split()))


def stalled(course, minutes):
    """-> (exit code, lines): 1 when a claimed job wrote nothing, or unfinished work sits with no job claimed and no file
    written, for `minutes`"""
    s = refresh(course, minutes)
    lines = ["STALLED %s - %s, nothing written for %d min (given back)" % (name_of(k), v["by"], v["idle_minutes"])
             for k, v in sorted(s["stalled"].items())]
    unfinished = [r for r in s["table"] if r["stage"] != "complete"]
    idle = (time.time() - activity(course)) / 60
    if not s["claims"] and (unfinished or not s["table"]) and idle > minutes:
        lines.append("STALLED - no job is claimed and nothing was written for %d min; unfinished: %s" % (
            idle, ", ".join("%s (%s)" % (cs.mid(r["module"]), r["stage"]) for r in unfinished) or "the course"))
    return (1, lines) if lines else (0, ["nothing is stalled"])


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("status", "next", "claim", "done", "blocked", "stalled", "found"):
        p = sub.add_parser(name)
        p.add_argument("course")
        if name in ("status", "next", "stalled"):
            p.add_argument("--minutes", type=float, default=STALL_MINUTES)
        if name == "next":
            p.add_argument("--wave", type=int)
            p.add_argument("--builds", type=int)
        if name in ("claim", "done", "blocked"):
            p.add_argument("--module")
            p.add_argument("--job", required=True, choices=JOBS)
            p.add_argument("--by", default="agent")
        if name == "blocked":
            p.add_argument("--note", required=True)
        if name == "claim":
            p.add_argument("--despite", default="", help="the owner's word that lets a module into the open wave")
        if name == "found":
            p.add_argument("--modules", help="2,3,4 - without it, the last wave's")
    o = ap.parse_args(argv)
    course = os.path.abspath(o.course)
    if not os.path.isdir(course):
        print("Not done - %s is not an existing folder" % o.course)
        return 2
    course = workspace.work_folder(course, create=False)
    if o.cmd == "status":
        print("\n".join(table_lines(refresh(course, o.minutes))))
        return 0
    if o.cmd == "found":
        s = read_state(course)
        mods = [x for x in (o.modules or "").split(",") if x.strip()] or (s["waves"][-1]["modules"] if s["waves"] else [])
        print("\n".join(found(course, [parse_module(m) for m in mods])) or "nothing was found")
        return 0
    if o.cmd == "stalled":
        code, lines = stalled(course, o.minutes)
        print("\n".join(lines))
        return code
    if o.cmd == "next":
        def change(s):
            if o.wave:
                s["limits"]["wave"] = max(1, o.wave)
            if o.builds:
                s["limits"]["builds"] = max(1, o.builds)

        s = refresh(course, o.minutes, change=change)
        jobs, why = plan(course, s)
        rows = {str(r["module"]): r for r in s["table"]}
        print("%d job(s) can start now" % len(jobs))
        for module, job in jobs:
            rounds = review(course, module)[1] if job == "review" else 0
            text, model = brief(course, module, job, rounds)
            print("\n===== %s | %s | model: %s =====\n%s" % (
                "course" if module is None else cs.mid(module), job, model, text))
        for x in why:
            print("\nwaits: " + x)
        for r in rows.values():
            if r["waiting"]:
                print("waits: %s - %s" % (cs.mid(r["module"]), r["waiting"]))
        return 0
    if o.job in COURSE_JOBS:
        module = None
    else:
        try:
            module = parse_module(o.module)
        except (TypeError, ValueError):
            print("Not done - --job %s needs --module <number or final>" % o.job)
            return 2
    if o.cmd == "claim":
        code, line = claim(course, module, o.job, o.by, o.despite)
    elif o.cmd == "done":
        code, line = done(course, module, o.job, o.by)
    else:
        code, line = blocked(course, module, o.job, o.by, o.note)
    print(line)
    return code


if __name__ == "__main__":
    sys.exit(main())
