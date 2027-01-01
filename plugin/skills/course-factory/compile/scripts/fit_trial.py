# -*- coding: utf-8 -*-
"""fit_trial.py - a script's slides laid out with stand-in pictures, before anybody approves the words.

    python fit_trial.py <course> --module N [--slides s05,s10] [--viewport 1280x800 ...]

WHY: the script was approved first and laid out later. The words that did not fit came back as change lists on approved
scripts, a second approval, and a rebuild. What a slide needs to be measured is its words, its layout and the shape of its
picture - and the script names all three. The picture itself can come later.

Every picture slot gets a stand-in of the shape the script asks for: a grey photograph, one per thing for a compare slide,
pins on a grid for a pins slide, a plain drawing for a figure or a 3D scene. The deck is laid out by the real compiler in a
folder of its own that is removed again - the course is only read. Said: slides whose words do not fit, and layouts the
slide cannot take. Not said: anything about the pictures, which are not there.

Exit 0 every slide fits, 1 one does not, 2 not measured (no browser, or the deck could not be laid out).
"""
from __future__ import annotations

import argparse
import copy
import io
import os
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(HERE)), "scripts")
for _p in (HERE, SCRIPTS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

SIZES = ((1024, 768), (1280, 720), (1280, 800), (1920, 1080))
MOST_TILES = 4
SVG = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" role="img" aria-label="Stand-in drawing">'
       '<rect x="2" y="2" width="%d" height="%d" fill="none" stroke="currentColor" stroke-width="4"/></svg>')
# of the compile's own lines, the ones the script alone decides
SCRIPT_LINES = re.compile(r'"layout": |"side": |"share": |"tone": |over-filled|too many (?:words|lines)', re.I)


def split_line(line):
    """a compare slide's line as (the thing, what is said of it)"""
    m = re.match(r"^\s*(.+?)\s*(?:\||:| [-–] )\s*(.+)$", line or "")
    return (m.group(1), m.group(2)) if m else ((line or "").strip(), "")


def stand_in(script, s, mdir, figdir):
    """the build sheet's entry of one slide: a stand-in of the shape its script asks for"""
    import content_script as cs
    import placeholder
    sid, p, lay = s["id"], cs.picture_of(s), s.get("layout") or ""
    lines = cs.lines_of(s.get("points") or s.get("text"))
    vk = s.get("visual_kind") or "none"
    if s.get("kind") != "slide" or s.get("recap") or (p["kind"] == "none" and lay not in ("compare", "pins", "band", "photo-full")):
        return {"figure": "", "visual_kind": vk, "text_only_why": "stand-in"}
    if lay == "compare" or p["items"]:
        parts = [split_line(x) for x in lines][:MOST_TILES]
        names = p["items"][:MOST_TILES] or [n for n, _ in parts]
        items = []
        for k in range(max(2, len(names))):
            name, said = parts[k] if k < len(parts) else (names[k] if k < len(names) else "", "")
            items.append({"figure": placeholder.write(mdir, "%s_%d" % (sid, k + 1), "4:3", name), "name": name, "line": said})
        return {"items": items}
    if p["kind"] in ("figure", "3d") and lay not in ("photo-full", "band"):
        w, h = placeholder.size_of(p["aspect"] or "16:9")
        name = "%s_stand_in.svg" % sid
        with io.open(os.path.join(figdir, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(SVG % (w, h, w - 4, h - 4))
        return {"figure": name, "flat_2d_ok": "stand-in", "visual_kind": vk}
    e = {"figure": placeholder.write(mdir, sid, p["aspect"] or ("21:9" if lay == "band" else "4:3"), p["shows"])}
    if lay == "pins":
        w, h = placeholder.size_of(p["aspect"] or "4:3")
        n = max(1, len(lines))
        e["spots"] = {str(k + 1): [round(w * (k + 1) / (n + 1)), round(h * (0.35 if k % 2 else 0.65))] for k in range(len(lines))}
    return e


def trial(course, module, sids=None, sizes=SIZES, audit=None):
    """-> (exit code, [lines]) - see the top of this file"""
    import build_module as bm
    import compile_module as cm
    import content_script as cs
    script = copy.deepcopy(cs.load(cs.paths(course, module)["script"]))
    slides = [s for s in script["screens"] if s.get("kind") in cs.INSTRUCTOR]
    want = [s["id"] for s in slides if s.get("kind") in ("slide", "task-slide") and (not sids or s["id"] in sids)]
    if not want:
        return 0, ["  no slide to lay out"]
    if audit is None:
        audit = bm.browser_audit()
        if audit is None:
            return 2, ["  no Chrome or Edge - nothing measured"]
    tmp = tempfile.mkdtemp(prefix="fit_trial_")
    try:
        mdir = os.path.join(tmp, "modules", "module%02d" % int(module) if str(module).isdigit() else "module99")
        figdir = os.path.join(tmp, "figures")
        os.makedirs(os.path.join(mdir, "presentation"))
        os.makedirs(figdir)
        code, say = cm.ensure_design(mdir)
        if code:
            return 2, ["  " + say.splitlines()[0]]
        sheet = {"module": script.get("module"), "landing_rule": "", "foot": cm.short_title(script.get("title")),
                 "styles": [], "scripts": [], "inline": [], "phase_a": True,
                 "screens": {s["id"]: stand_in(script, s, mdir, figdir) for s in slides}}
        deck, probs, _ = cm.compile_deck(script, sheet, mdir, figdir, "CACHE", True)
        order = bm.slide_order(deck)
        idx = {sid: k for k, sid, _ in order}
        want = [x for x in want if x in idx]
        got = bm.audit_in_memory(deck, mdir, sizes, [idx[x] for x in want], audit)
        if any(res is None for _, res, _ in got):
            return 2, ["  not measured: %s" % next(err for _, res, err in got if res is None)]
        found, secs = bm.slide_audit(got, deck), {sid: x for _, sid, x in order}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    lines, bad = [], 0
    for sid in want:
        fit = (found.get(sid) or {}).get("fit") or []
        mine = [x for x in probs if "(%s)" % sid in x and SCRIPT_LINES.search(x)]
        if fit or mine:
            bad += 1
        if fit:
            lines.append("  %s - %s: DOES NOT FIT - %s" % (sid, bm.layout_of(secs[sid]) or "?", "; ".join(fit[:3])))
        lines += ["  %s - compile: %s" % (sid, x[:220]) for x in mine[:3]]
    lines.append("  %d of %d slides fit at %s, with stand-in pictures" % (
        len(want) - bad, len(want), " and ".join("%dx%d" % tuple(s) for s in sizes)))
    return (1 if bad else 0), lines


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("course")
    ap.add_argument("--module", required=True)
    ap.add_argument("--slides", help="only these slides, s05,s10")
    ap.add_argument("--viewport", action="append", help="WxH, more than once (default: %s)" % ", ".join("%dx%d" % s for s in SIZES))
    o = ap.parse_args(argv)
    import workspace
    course = workspace.work_folder(o.course, create=False)
    sizes = [tuple(int(n) for n in v.split("x")) for v in o.viewport] if o.viewport else SIZES
    code, lines = trial(course, o.module, [x.strip() for x in o.slides.split(",")] if o.slides else None, sizes)
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())
