#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""golden.py - three small finished modules that every factory release builds again before it goes out.

    golden.py add    <course> --module N --name <word> [--home <folder>]
    golden.py run    [--name <word> ...] [--jobs 2] [--home <folder>]
    golden.py accept [--name <word> ...] --by "<name>" [--home <folder>]
    golden.py status [--home <folder>]

WHY: a release was tried on the course being built, so its faults were found by ten modules at once, in the middle of the
run, and every fix moved the course to another factory. The golden modules are finished work whose inputs never change:
approved words, checked pictures, drawn figures. Whatever differs after a build was changed by the factory.

  add     copies one finished module of a course, with only what its build reads. Choose modules that together use every
          layout and most task types: `status` says what is not covered.
  run     builds each in a fresh copy with THIS checkout of the factory. A module passes when its build is clean, takes no
          longer than its limit, and every slide and task page looks as it did when a person last accepted it. Slides that
          look different are listed with their pictures, old beside new: that is the list to look at before the release.
  accept  the pictures of the last run are now how it should look (after looking).

The modules are course content, so they live outside the repository: %USERPROFILE%\\Projects\\factory-golden
(CF_GOLDEN_HOME, or --home). Exit 0 all pass, 1 something failed or looks different, 2 bad input.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import content_script as cs  # noqa: E402

BUILD = os.path.join(os.path.dirname(HERE), "compile", "scripts", "build_module.py")
KEEP_FILES = (".json", ".md", ".txt", ".csv")
PER_MODULE = ("figures", "fact_check", "picture_checks", "script", "script_changes")    # folders with something for each module
LEAVE = {"_build", "old", "retrieval", "photo_originals", "review"}
LIMIT_FACTOR, LIMIT_FLOOR = 1.5, 120        # a build may take this much longer than the accepted one, and this many seconds more
COLOUR, SHARE = 24, 0.0005                  # a pixel is different past this step of 255; a picture past this share of its pixels
SAY = 12


def home_of(given=None):
    return os.path.abspath(given or os.environ.get("CF_GOLDEN_HOME")
                           or os.path.join(os.path.expanduser("~"), "Projects", "factory-golden"))


def load(p, default=None):
    try:
        return json.load(io.open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return default


def save(p, data):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with io.open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
    os.replace(tmp, p)


def cards(home):
    """{name: {"module", "from", "limit_s", ...}} of every golden module"""
    return load(os.path.join(home, "golden.json"), {}) or {}


def mine(name, m):
    """a file of a per-module folder that belongs to this module, or to none"""
    f = re.match(r"(?i)M(\d{2})\b|M(\d{2})[._]|(FINAL)\b", name)
    return not f or (f.group(1) or f.group(2)) == "%02d" % m


def copy_module(course, m, dest):
    """what one module's build reads: the course's records, this module's own files, its folder"""
    src = os.path.join(course, "working_claude")
    for name in sorted(os.listdir(src)):
        p, d = os.path.join(src, name), os.path.join(dest, "working_claude", name)
        if os.path.isfile(p) and name.lower().endswith(KEEP_FILES) and name != "FACTORY_PIN.json":
            os.makedirs(os.path.dirname(d), exist_ok=True)
            shutil.copy2(p, d)
        elif os.path.isdir(p) and name in PER_MODULE:
            shutil.copytree(p, d, ignore=lambda _, fs: [f for f in fs if f in LEAVE or f.startswith("_backup") or not mine(f, m)])
    mod = "module%02d" % m
    shutil.copytree(os.path.join(course, "modules", mod), os.path.join(dest, "modules", mod))


def covers(script):
    s = script.get("screens") or []
    return {"layouts": sorted({x["layout"] for x in s if x.get("layout")} & set(cs.LAYOUTS)),
            "mechanics": sorted({cs.mech(x) for x in s if x.get("kind") in cs.TASKS and cs.mech(x)}),
            "screens": len([x for x in s if x.get("kind") in cs.INSTRUCTOR])}


def add(home, course, m, name):
    if not re.fullmatch(r"[a-z][a-z0-9-]{1,30}", name):
        print("Stopped - --name is one short word: equipment, management, simulator")
        return 2
    sp = cs.paths(course, m)["script"]
    if not os.path.isfile(sp) or not os.path.isdir(os.path.join(course, "modules", "module%02d" % m)):
        print("Stopped - module %d of %s is not a built module" % (m, course))
        return 2
    script = cs.load(sp)
    if script.get("status") != "approved" or script.get("approved_hash") != cs.content_hash(script):
        print("Stopped - module %d's script is not approved as it stands: a golden module is finished work" % m)
        return 2
    all_ = cards(home)
    if name in all_:
        print("Stopped - there is a golden module \"%s\" already (%s). Take its line out of golden.json to replace it"
              % (name, all_[name]["from"]))
        return 2
    dest = os.path.join(home, "inputs", name)
    if os.path.exists(dest):
        print("Stopped - %s is in the way" % dest)
        return 2
    copy_module(course, m, dest)
    all_[name] = dict(covers(script), module=m, **{"from": course})
    save(os.path.join(home, "golden.json"), all_)
    print("Added \"%s\": module %d, %d screens, %d layouts, %d task types. Now: golden.py run --name %s, look, golden.py accept"
          % (name, m, all_[name]["screens"], len(all_[name]["layouts"]), len(all_[name]["mechanics"]), name))
    return 0


def pictures(folder):
    """{name: path} of every picture the build's walk took of a module: each stop of each slide, each task page"""
    out = {}
    for root, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if d not in ("sheets", "tiles")]
        for f in files:
            if f.lower().endswith((".png", ".jpg")):
                p = os.path.join(root, f)
                out[os.path.relpath(p, folder).replace("\\", "/")] = p
    return out


def share_different(a, b):
    """the share of pixels that differ between two pictures: 1.0 when their sizes do"""
    from PIL import Image, ImageChops
    x, y = Image.open(a).convert("RGB"), Image.open(b).convert("RGB")
    if x.size != y.size:
        return 1.0
    r, g, bl = ImageChops.difference(x, y).split()
    most = ImageChops.lighter(ImageChops.lighter(r, g), bl).histogram()
    return sum(most[COLOUR + 1:]) / float(x.size[0] * x.size[1])


def compare(old, new):
    """[(picture, what)] - what no longer looks as accepted"""
    a, b = pictures(old), pictures(new)
    out = [(n, "gone") for n in sorted(set(a) - set(b))] + [(n, "new") for n in sorted(set(b) - set(a))]
    for n in sorted(set(a) & set(b)):
        d = share_different(a[n], b[n])
        if d > SHARE:
            out.append((n, "%.1f %% of it" % (100 * d)))
    return out


def beside(old, new, changed, path):
    """one picture: every changed slide as accepted and as it is now, side by side"""
    from PIL import Image, ImageDraw
    a, b = pictures(old), pictures(new)
    rows = [n for n, _ in changed][:SAY]
    w, h = 640, 480
    sheet = Image.new("RGB", (2 * w + 24, len(rows) * (h + 28)), (40, 40, 40))
    d = ImageDraw.Draw(sheet)
    for k, n in enumerate(rows):
        y = k * (h + 28)
        d.text((8, y + 7), "%s   left: as accepted   right: now" % n, fill=(255, 255, 255))
        for side, p in ((0, a.get(n)), (1, b.get(n))):
            if p:
                im = Image.open(p).convert("RGB")
                im.thumbnail((w, h))
                sheet.paste(im, (8 + side * (w + 8), y + 26))
    sheet.save(path)


def verdict_of(out, code):
    """(clean, the build's own last word)"""
    lines = [x.strip() for x in out.splitlines() if re.match(r"\s*(MODULE CLEAN|PASS|FAIL|PHASE A CLEAN|DRAFT CLEAN|Stopped)\b", x)]
    last = lines[-1] if lines else (out.strip().splitlines() or ["no answer"])[-1]
    return bool(re.match(r"MODULE CLEAN|PASS\b", last)) or (code == 0 and bool(lines)), last[:240]


def build_one(home, name, card, run_dir):
    dest, m = os.path.join(run_dir, name), card["module"]
    shutil.copytree(os.path.join(home, "inputs", name), dest)
    t0 = time.time()
    r = subprocess.run([sys.executable, "-B", BUILD, dest, "--module", str(m), "--no-course-pages", "--no-pull", "--force",
                        "--factory-change", "golden module"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                       stdin=subprocess.DEVNULL)
    out = (r.stdout or "") + (r.stderr or "")
    while "STILL BUILDING" in out.strip().splitlines()[-1:][0] if out.strip() else False:
        r = subprocess.run([sys.executable, "-B", BUILD, dest, "--module", str(m), "--wait"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
        out = (r.stdout or "") + (r.stderr or "")
    secs = round(time.time() - t0)
    io.open(os.path.join(run_dir, name + ".txt"), "w", encoding="utf-8").write(out)
    clean, last = verdict_of(out, r.returncode)
    now, was = os.path.join(dest, "working_claude", "_build", "walk", "M%02d" % m), os.path.join(home, "accepted", name)
    res = {"clean": clean, "said": last, "seconds": secs, "pictures": len(pictures(now)), "accepted": os.path.isdir(was)}
    res["too_slow"] = bool(card.get("seconds")) and secs > card["seconds"] * LIMIT_FACTOR + LIMIT_FLOOR
    res["changed"] = compare(was, now) if res["accepted"] and res["pictures"] else []
    if res["changed"]:
        res["look"] = os.path.join(run_dir, name + "_changed.png")
        beside(was, now, res["changed"], res["look"])
    res["ok"] = clean and bool(res["pictures"]) and res["accepted"] and not res["changed"] and not res["too_slow"]
    return res


def run(home, names, jobs):
    all_ = cards(home)
    names = names or sorted(all_)
    if not names or set(names) - set(all_):
        print("Stopped - no golden module %s in %s (golden.py add)" % (", ".join(set(names) - set(all_)) or "at all", home))
        return 2
    at = run_dir = os.path.join(home, "runs", datetime.now().strftime("%Y-%m-%d_%H%M%S"))
    n = 1
    while os.path.exists(run_dir):                                 # two runs begun in one second
        n += 1
        run_dir = "%s_%d" % (at, n)
    os.makedirs(run_dir)
    with cf.ThreadPoolExecutor(max(1, min(2, jobs))) as ex:        # two full builds at once is what the computer holds
        got = dict(zip(names, ex.map(lambda n: build_one(home, n, all_[n], run_dir), names)))
    save(os.path.join(run_dir, "result.json"), got)
    for n, r in got.items():
        print("%s  %s - %d s, %d pictures - %s" % ("PASS" if r["ok"] else "FAIL", n, r["seconds"], r["pictures"], r["said"]))
        if r["too_slow"]:
            print("      slower than its limit: accepted at %d s" % all_[n]["seconds"])
        if not r["accepted"]:
            print("      nobody has accepted how it looks yet: look at its pictures, then golden.py accept --name %s" % n)
        if r["changed"]:
            print("      %d picture(s) look different: %s%s\n      look: %s" % (
                len(r["changed"]), "; ".join("%s (%s)" % x for x in r["changed"][:SAY]),
                " ..." if len(r["changed"]) > SAY else "", r["look"]))
    old = sorted(os.listdir(os.path.join(home, "runs")))[:-3]      # the last three runs are kept
    for d in old:
        shutil.rmtree(os.path.join(home, "runs", d), ignore_errors=True)
    return 0 if all(r["ok"] for r in got.values()) else 1


def accept(home, names, by):
    all_ = cards(home)
    runs = sorted(os.listdir(os.path.join(home, "runs")), reverse=True) if os.path.isdir(os.path.join(home, "runs")) else []
    if not all_:
        print("Stopped - no golden modules in %s" % home)
        return 2
    for n in names or sorted(all_):
        got = next(((d, r[n]) for d in runs for r in [load(os.path.join(home, "runs", d, "result.json"), {})] if n in r), None)
        if n not in all_ or not got:
            print("Stopped - \"%s\" has no run to accept" % n)
            return 2
        d, r = got
        if not r["clean"] or not r["pictures"]:
            print("Stopped - the last build of \"%s\" was not clean: %s" % (n, r["said"]))
            return 1
        to = os.path.join(home, "accepted", n)
        shutil.rmtree(to, ignore_errors=True)
        src = os.path.join(home, "runs", d, n, "working_claude", "_build", "walk", "M%02d" % all_[n]["module"])
        for rel, p in pictures(src).items():
            os.makedirs(os.path.dirname(os.path.join(to, rel)), exist_ok=True)
            shutil.copy2(p, os.path.join(to, rel))
        all_[n].update(seconds=r["seconds"], accepted_by=by, accepted_run=d)
        print("accepted: %s as run %s built it (%d pictures, %d s)" % (n, d, r["pictures"], r["seconds"]))
    save(os.path.join(home, "golden.json"), all_)
    return 0


def status(home):
    all_ = cards(home)
    if not all_:
        print("No golden modules in %s yet: golden.py add" % home)
        return 1
    lay, mech = set(), set()
    for n, c in sorted(all_.items()):
        lay |= set(c["layouts"])
        mech |= set(c["mechanics"])
        print("%-12s module %d, %d screens, %d layouts, %d task types - %s" % (
            n, c["module"], c["screens"], len(c["layouts"]), len(c["mechanics"]),
            "accepted by %s, %d s" % (c["accepted_by"], c["seconds"]) if c.get("accepted_by") else "not accepted yet"))
    print("layouts nobody covers: %s" % (", ".join(sorted(set(cs.LAYOUTS) - lay)) or "none"))
    print("task types nobody covers: %s" % (", ".join(sorted(set(cs.USES) - mech)) or "none"))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=("add", "run", "accept", "status"))
    ap.add_argument("course", nargs="?")
    ap.add_argument("--module", type=int)
    ap.add_argument("--name", action="append", default=[])
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--by")
    ap.add_argument("--home")
    o = ap.parse_args(argv)
    home = home_of(o.home)
    if o.cmd == "add":
        if not (o.course and o.module and len(o.name) == 1):
            ap.error("add needs the course, --module and one --name")
        import workspace
        return add(home, workspace.work_folder(o.course, create=False), o.module, o.name[0])
    if o.cmd == "run":
        return run(home, o.name, o.jobs)
    if o.cmd == "accept":
        if not o.by:
            ap.error("accept needs --by: the person who looked")
        return accept(home, o.name, o.by)
    return status(home)


if __name__ == "__main__":
    sys.exit(main())
