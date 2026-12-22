# -*- coding: utf-8 -*-
"""run_status - the run's coordinator as a script: each module's state read from the files the factory writes, the jobs
that can start now, and one line in a file for every job an agent takes, finishes or cannot do.

    python run_status.py status  <course>
    python run_status.py next    <course> [--wave 4] [--builds 1] [--first-ok] [--ai "<session>" --for "<expert>"]
    python run_status.py claim   <course> --module N --job <kind> [--by <name>]
    python run_status.py done    <course> --module N --job <kind> [--by <name>]
    python run_status.py blocked <course> --module N --job <kind> [--by <name>] --note "<one line>"
    python run_status.py stalled <course> [--minutes 30]

<course> is the master folder or its course\\ folder. --module is a number or "final"; the course's own jobs (intake,
outcomes, package) take no --module.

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

STATE_FILE = "RUN_STATUS.json"
MD_FILE = "RUN_STATUS.md"
LOCK_FILE = "RUN_STATUS.lock"
STALL_MINUTES = 30
LOCK_STALE = 60                       # s: a lock this old was left by a process that died
BUILDS = ("build", "fix")             # the jobs that run a full build
COURSE_JOBS = ("intake", "outcomes", "package")
JOBS = ("shelf", "script", "facts", "cold", "script-fix", "approve", "pictures", "picture-check", "build", "compose", "review",
        "fix") + COURSE_JOBS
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


def read_state(course):
    s = load(workspace.claude_path(course, STATE_FILE), {}) or {}
    for k in ("claims", "blocked", "stalled", "composed", "package"):
        s.setdefault(k, {})
    s.setdefault("limits", {"wave": 4, "builds": 1})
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
    return bool(last.get("whole_inputs") and last["whole_inputs"] == build_module.inputs_key(course, module)
                and not set(last.get("fails") or []) - {"course package"} and walk_review.deck_file(course, module))


def building(course, module):
    """a build of this module is running now"""
    import browser_slots
    rec = load(workspace.claude_path(course, "_build", cs.mid(module) + "_running.json"), {}) or {}
    return rec.get("exit") is None and bool(rec.get("pid")) and browser_slots.alive(int(rec["pid"]))


def approved(script):
    return script.get("status") == "approved" and script.get("approved_hash") == cs.content_hash(script)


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


def state_of(course, module, ai=None, composed=None):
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
        if ai:
            return at("approval", ["approve"], note="not approved")
        return at("approval", waiting="the expert approves the script (content_script.py approve)", note="not approved")
    import course_gate
    changed = course_gate.basis_changes(course, module, script["based_on"]) if script.get("based_on") else []
    if changed:
        return at("approval", waiting="the outcomes changed since the script's approval: approve it again",
                  note="; ".join(changed)[:200])
    ready = built(course, module)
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
        return at("review", waiting="a person checks the AI pictures (walk_review.py ai-check)", note=msg[:200])
    if fails and rounds >= 2:
        return at("review", waiting="the operator accepts or reopens (walk_review.py accept / reopen)",
                  note="%d fail(s) after two rounds" % len(fails))
    if kind == "failing":
        return at("fix", ["fix"], note="%d open fail(s): %s" % (len(fails), "; ".join(fails)[:160]))
    return at("review", ["review"], note="walk review " + kind)


def evaluate(course, module, s):
    """state_of, and a module whose files cannot be read is said so instead of ending the run's table"""
    try:
        return state_of(course, module, s.get("ai"), s["composed"])
    except Exception as why:                                    # noqa: BLE001
        return {"module": module, "stage": "unreadable", "jobs": [], "waiting": "read the error", "note": repr(why)[:200]}


def activity(course, module=None):
    """the time of the newest file of a module's own (None: of the whole run) - 0 when there is none"""
    work = workspace.claude_path(course)
    roots = []
    if module is None:
        roots = [os.path.join(work, x) for x in ("_build", "figures", "script", "fact_check", "picture_checks")]
        roots += [os.path.join(course, "modules"), os.path.join(work, "architecture.json"),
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
        return {"stage": "outcomes", "jobs": [] if page and arch else ["outcomes"],
                "waiting": "the expert approves the Stage 2 page and each Sub-ILO proposal" if page and arch else "",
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
    s["decks"] = decks_digest(course, mods) if table and all(r["stage"] == "complete" for r in table) else ""
    s["as_of"] = time.time()
    return table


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
    done = sum(r["stage"] == "complete" for r in rows)
    c = s.get("course") or {}
    if c.get("stage") not in (None, "modules"):
        lines.append("course: %s - %s" % (c["stage"], c.get("waiting") or c.get("note")))
    lines.append("%d of %d module(s) complete; %s" % (done, len(rows), package_line(s)))
    return lines


def render(course, s):
    me = 'python "%s"' % os.path.join(HERE, "run_status.py").replace("\\", "/")
    c = course.replace("\\", "/")
    flags = " --wave %d --builds %d" % (s["limits"]["wave"], s["limits"]["builds"])
    if s.get("ai"):
        flags += ' --ai "%s" --for "%s"' % (s["ai"]["session"], s["ai"]["for"])
    lines = ["# Run status", "", "Written by run_status.py, %s. Do not edit." % when(s.get("as_of")), "",
             "## To go on (a coordinator session: run this, start the agents it lists, end your turn)", "",
             "    %s next \"%s\"%s" % (me, c, flags), "",
             "Rules: orchestration/GUIDE.md and RUN_RULES.md of this factory. Module 1 first: %s." % (
                 "looked at by %s" % s["first_ok"] if s.get("first_ok") else
                 "the others start once it is signed and the owner has looked (next --first-ok \"<owner>\"; a course with "
                 "other modules already built is past this)"), "",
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
  'picture-check': { failed: ['@@FAILED@@'] }, 'picture-check2': { failed: [] }, build: { clean: true }, fix: { clean: true },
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


def args_for(course, mods, ai):
    title = str((load(workspace.claude_path(course, "intake.json"), {}) or {}).get("course_name") or
                os.path.basename(workspace.master_of(course)))
    a = {"master": workspace.master_of(course).replace("\\", "/"), "title": title, "factory": CF.replace("\\", "/"),
         "first_ok": True, "wave": 99}
    if mods:
        a["modules"] = mods
    if ai:
        a["ai"] = ai
    return a


def footer(course, module, job):
    me = 'python "%s"' % os.path.join(HERE, "run_status.py").replace("\\", "/")
    where = '"%s"%s --job %s --by "<your name>"' % (course.replace("\\", "/"),
                                                    "" if job in COURSE_JOBS else " --module %s" % module, job)
    return ("\n\nREPORT IN THE FILE, never by a message to another session. Before you start:\n    %s claim %s\n"
            "When the files hold your work:\n    %s done %s\nWhen you cannot finish it:\n    %s blocked %s --note \"<one line>\"\n"
            "If claim is refused, someone else has the job: stop. Answer whoever started you in one line."
            % (me, where, me, where, me, where))


def brief(course, module, job, ai=None, rounds=0):
    """-> (the brief's text, the model): build_course.js's own prompt for this job, its placeholders filled from the files"""
    if job in COURSE_JOBS:
        mods = [m for m in modules(course) if m != "final"]
        if job == "package":
            p = workflow_prompts(args_for(course, mods or [1], ai))["package"]
        else:
            p = workflow_prompts(args_for(course, None, ai))["intake:kb" if job == "intake" else "outcomes"]
        return p["prompt"] + footer(course, module, job), MODELS.get(p["model"], p["model"])
    n = FINAL_STAND_IN if module == "final" else module
    got = workflow_prompts(args_for(course, [n], ai if job in ("approve", "script-fix") else None))
    label = {"shelf": "shelf", "script": "script", "facts": "facts", "cold": "cold", "script-fix": "script-fix", "approve": "script-fix",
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
    if all(r["stage"] == "complete" for r in table):
        due = s["decks"] and s["package"].get("decks") != s["decks"]
        return ([(None, "package")] if due and "package" not in taken else []), []
    why = []
    first, rest = table[0], table[1:]
    others_built = any(build_record(course, r["module"]) for r in rest)
    if first["stage"] != "complete" and not others_built:
        rows = [first]
        if rest:
            why.append("%s is built and looked at before any other module starts" % cs.mid(first["module"]))
    elif rest and not s.get("first_ok") and not others_built:
        return [], ["the owner looks at %s's deck first; then: next --first-ok \"<owner>\"" % cs.mid(first["module"])]
    else:
        rows = table
    claimed = {k.rpartition(":")[0] for k in s["claims"] if ":" in k}
    running = {str(r["module"]) for r in table if r["note"] == "a build is running"}
    busy = claimed | running
    used_builds = len({k.rpartition(":")[0] for k in s["claims"] if k.rpartition(":")[2] in BUILDS} | running)
    used, jobs = len(busy), []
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
    if job == "shelf":
        return "" if shelf_of(course, module) is not None else "there is no photo shelf (photo_shelf.py make)"
    script = load(cs.paths(course, module)["script"])
    if not isinstance(script, dict) or not script.get("screens"):
        return "there is no script"
    row = state_of(course, module, s.get("ai"), s["composed"])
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
    if job == "approve":
        return "" if approved(script) else "the script is not approved"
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


def claim(course, module, job, by):
    """-> (exit code, line)"""
    k = key(module, job)
    with locked(course):
        s = read_state(course)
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
    for name in ("status", "next", "claim", "done", "blocked", "stalled"):
        p = sub.add_parser(name)
        p.add_argument("course")
        if name in ("status", "next", "stalled"):
            p.add_argument("--minutes", type=float, default=STALL_MINUTES)
        if name == "next":
            p.add_argument("--wave", type=int)
            p.add_argument("--builds", type=int)
            p.add_argument("--first-ok", metavar="OWNER", nargs="?", const="the owner")
            p.add_argument("--ai", help="the session that decides for the expert, only on the owner's word")
            p.add_argument("--for", dest="expert")
        if name in ("claim", "done", "blocked"):
            p.add_argument("--module")
            p.add_argument("--job", required=True, choices=JOBS)
            p.add_argument("--by", default="agent")
        if name == "blocked":
            p.add_argument("--note", required=True)
    o = ap.parse_args(argv)
    course = os.path.abspath(o.course)
    if not os.path.isdir(course):
        print("Not done - %s is not an existing folder" % o.course)
        return 2
    course = workspace.work_folder(course, create=False)
    if o.cmd == "status":
        print("\n".join(table_lines(refresh(course, o.minutes))))
        return 0
    if o.cmd == "stalled":
        code, lines = stalled(course, o.minutes)
        print("\n".join(lines))
        return code
    if o.cmd == "next":
        if bool(o.ai) != bool(o.expert):
            print("Not done - --ai and --for go together")
            return 2

        def change(s):
            if o.wave:
                s["limits"]["wave"] = max(1, o.wave)
            if o.builds:
                s["limits"]["builds"] = max(1, o.builds)
            if o.first_ok:
                s["first_ok"] = o.first_ok
            if o.ai:
                s["ai"] = {"session": o.ai, "for": o.expert}

        s = refresh(course, o.minutes, change=change)
        jobs, why = plan(course, s)
        rows = {str(r["module"]): r for r in s["table"]}
        print("%d job(s) can start now" % len(jobs))
        for module, job in jobs:
            rounds = review(course, module)[1] if job == "review" else 0
            text, model = brief(course, module, job, s.get("ai"), rounds)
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
        code, line = claim(course, module, o.job, o.by)
    elif o.cmd == "done":
        code, line = done(course, module, o.job, o.by)
    else:
        code, line = blocked(course, module, o.job, o.by, o.note)
    print(line)
    return code


if __name__ == "__main__":
    sys.exit(main())
