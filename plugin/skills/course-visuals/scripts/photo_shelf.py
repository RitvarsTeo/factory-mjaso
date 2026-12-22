#!/usr/bin/env python3
"""The photo shelf: the real photographs one module can have, found BEFORE its script is written.

  python photo_shelf.py make <course> --module N [--about "<a real thing>" ...] [--subject <library id>] [--web]
             [--per-point 6] [--budget 300]
      for every point of the module's Sub-ILOs: the libraries' photographs that fit its words; --web also asks Wikimedia
      Commons for the points the libraries hold fewer than two for. Writes working_claude/visuals/MNN_photo_shelf.json
      and numbered contact sheets beside it. --about names the real things the module's sources speak of ("vent mast",
      "double-walled gas pipe"), one each: a Sub-ILO's wording seldom names a thing a camera can show. A photograph another module of the course already shows is left out
  python photo_shelf.py keep <course> --module N --photo 7 --shows "<what the picture really shows>" [--for "<Sub-ILO>#<point>"]
      after LOOKING at the sheet: this one is good, and this is what it shows. Only kept photographs reach the script
  python photo_shelf.py show <course> --module N
      the kept photographs by point, for the script writer; and the points that have none

WHY: the script asked for a photograph on every second slide by its position. Where nothing on earth had been
photographed, the slot was filled with a 3D scene. Now a slide is planned as a photograph where a photograph exists, and
the writer picks from pictures somebody has looked at. module_skeleton.py reads the kept ones.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS = os.path.dirname(os.path.dirname(HERE))
for _p in (HERE, os.path.join(SKILLS, "course-factory", "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import photo_search as ps  # noqa: E402

PER_SHEET = 24
ENOUGH = 2                    # library photographs a point needs before the web is not asked for it
OWN = 1.5                     # the course's own subject library and the common one come before another subject's
WEAK = 1.3                    # a point's words must match a photograph this much more than one common word does
ABOUT = "about"               # the points --about names, beside the Sub-ILOs' own
GENERIC = set("explain describe state identify list apply use using select correct according given each between during "
              "before after main type types kind different basic general typical example including requirement "
              "requirements function purpose principle need importance information procedure".split())


def shelf_path(course, module):
    return os.path.join(course, "working_claude", "visuals", "M%02d_photo_shelf.json" % int(module))


def load(course, module):
    """the module's shelf, or None when nobody has made one"""
    p = shelf_path(course, module) if str(module).isdigit() else ""
    return ps._read_json(p, None) if p and os.path.isfile(p) else None


def kept(course, module):
    """{(Sub-ILO, point number from 0): [kept photographs]}, or None when the module has no shelf"""
    sh = load(course, module)
    if sh is None:
        return None
    out = {}
    for ph in sh.get("photos") or []:
        if ph.get("kept"):
            for sid, i in ph.get("points") or []:
                out.setdefault((str(sid), int(i)), []).append(ph)
    return out


def points(course, module):
    """[(Sub-ILO, point number, its words)] - the same points the skeleton gives a slide each"""
    import module_skeleton as sk
    got = sk._plan(course, module)
    if not got:
        raise SystemExit("no Sub-ILOs for module %s in the ILO map (working_claude/ilo_map.json)" % module)
    rows = got[1]
    by = sk.points_by_sub(rows)
    return [(p["sid"], i, x) for p in rows for i, x in enumerate(by[p["sid"]])], {p["sid"]: p["text"] for p in rows}


def text_of(a):
    shows = a.get("shows")
    return " ".join([str(a.get(k) or "") for k in ("id", "description", "teaching_purpose", "file")]
                    + [str(x) for x in (shows if isinstance(shows, list) else [shows or ""])]
                    + [str(t) for t in a.get("equipment_tags") or []])


def library(indexes):
    """every library photograph that may be shown, with its words: [(words, record)]"""
    out, seen = [], set()
    for ip in indexes:
        root = os.path.dirname(os.path.dirname(ip))
        for a in (ps._read_json(ip, {}) or {}).get("assets", []):
            if a.get("kind") not in (None, "photo") or a.get("ai_generated"):
                continue
            if str((a.get("subject_verdict") or {}).get("verdict") or "").lower() in ("fail", "wrong", "wrong_subject", "rejected"):
                continue
            path, key = os.path.normpath(os.path.join(root, a.get("file") or "")), a.get("sha256") or a.get("id")
            if key in seen or not os.path.isfile(path):
                continue
            seen.add(key)
            text = text_of(a)
            out.append((set(ps.words_of(text)), dict(a, _path=path, _library=os.path.basename(root),
                                                     _ship=a.get("ship_context") or ps.ship_context_of(text))))
    return out


def rarity(lib):
    """how much a word says about WHICH photograph: a word on every record says nothing"""
    n, df = len(lib) or 1, {}
    for ws, _ in lib:
        for w in ws:
            df[w] = df.get(w, 0) + 1
    return lambda w: math.log(1 + n / float(1 + df.get(w, 0)))


def matches(words, lib, weight, most, own=()):
    """the photographs whose record shares the most telling words with the point, best first"""
    want = [w for w in ps.words_of(words) if w not in GENERIC]
    hits = []
    for ws, a in lib:
        got = [w for w in want if w in ws]
        score = sum(weight(w) for w in got) * (OWN if os.path.normcase(a["_library"]) in own else 1)
        if len(got) >= 2 or (got and len(want) <= 2):
            hits.append((score, a))
    if not hits:
        return []
    floor = max(h[0] for h in hits) / 2.0
    hits = [h for h in hits if h[0] >= floor and h[0] > WEAK]
    return [a for _, a in sorted(hits, key=lambda h: (-round(h[0], 1), ps.SHIP_RANK.get(h[1]["_ship"], 1)))[:most]]


def shown_already(course, module):
    """what the course's other modules show: {photo ids, page urls, sha256} - a photograph is shown once in a course"""
    out, root = set(), os.path.join(course, "modules")
    for d in sorted(os.listdir(root)) if os.path.isdir(root) else []:
        if re.fullmatch(r"module\d+", d) and int(d[6:]) != int(module):
            for name, m in (ps._read_json(os.path.join(root, d, "assets", "img", "_photo_meta.json"), {}) or {}).items():
                if isinstance(m, dict):
                    out |= {str(m[k]) for k in ("page_url", "url_or_origin", "sha256", "library_id") if m.get(k)}
    return out


def make(course, module, web=False, per_point=6, budget=300.0, indexes=None, search=None, about=(), subject=None):
    pts, texts = points(course, module)
    pts += [(ABOUT, i, x.strip()) for i, x in enumerate(about) if x.strip()]
    own = {os.path.normcase(os.path.basename(os.path.dirname(x))) for x in (ps.subject_assets(subject), ps.subject_assets("common")) if x}
    lib = library(indexes if indexes is not None else ps.library_indexes())
    weight, used = rarity(lib), shown_already(course, module)
    lib = [(ws, a) for ws, a in lib if not used & {str(a.get(k)) for k in ("id", "sha256", "page_url") if a.get(k)}]
    old = {p.get("key"): p for p in (load(course, module) or {}).get("photos") or [] if p.get("kept")}
    photos, by_key, thin, t0, busy = [], {}, [], time.time(), False

    def put(key, rec, sid, i):
        ph = by_key.get(key)
        if ph is None:
            ph = dict(rec, key=key, n=len(photos) + 1, kept=False, points=[])
            if key in old:                                # looked at before: its verdict and its words stand
                ph.update(kept=True, shows=old[key].get("shows"), points=[list(x) for x in old[key].get("points") or []])
            by_key[key] = ph
            photos.append(ph)
        if [sid, i] not in ph["points"] and key not in old:
            ph["points"].append([sid, i])

    for sid, i, point in pts:
        words = point if len(ps.words_of(point)) > 2 else "%s %s" % (point, texts.get(sid) or "")
        hits = matches(words, lib, weight, per_point, own)
        for a in hits:
            put(a.get("sha256") or a["_path"], {"from": "library", "path": a["_path"], "library": a["_library"], "id": a.get("id"),
                                                "says": ps.strip_html(a.get("description"))[:200], "px": a.get("px") or "",
                                                "licence": a.get("licence") or "", "ship_context": a["_ship"]}, sid, i)
        if len(hits) < ENOUGH:
            thin.append((sid, i, words))
    out = os.path.join(os.path.dirname(shelf_path(course, module)), "M%02d_photo_shelf" % int(module))
    os.makedirs(out, exist_ok=True)
    for sid, i, words in thin if web else []:
        left = budget - (time.time() - t0)
        if left < 30:
            break
        q = " ".join([w for w in ps.words_of(words) if w not in GENERIC][:4])
        try:
            res = (search or ps.search)(q, n=per_point, out=os.path.join(out, ps.slug("%s_%d" % (sid, i))), budget=min(60.0, left))
        except ps.CommonsBusy:
            busy = True
            break
        for c in res.get("candidates") or []:
            if c.get("page_url") in used:
                continue
            thumb = os.path.join(out, ps.slug("%s_%d" % (sid, i)), "thumbs", "%02d.jpg" % c["n"])
            put(c.get("page_url") or c["title"], {
                "from": "web", "candidates": os.path.join(out, ps.slug("%s_%d" % (sid, i)), "candidates.json"), "candidate": c["n"],
                "path": thumb, "says": c.get("description") or c["title"], "px": c.get("size") or "", "licence": c.get("licence") or "",
                "ship_context": ps.ship_context_of("%s %s" % (c["title"], c.get("description") or ""))}, sid, i)
    sheets = []
    for k in range(0, len(photos), PER_SHEET):
        part = photos[k:k + PER_SHEET]
        p = os.path.join(out, "sheet_%d.png" % (k // PER_SHEET + 1))
        ps.contact_sheet([{"n": x["n"], "size": x["px"], "licence": x["licence"], "title": str(x["says"])} for x in part],
                         {x["n"]: x["path"] for x in part}, p)
        sheets.append(p)
    shelf = {"module": int(module), "points": [{"sub_ilo": s, "point": i, "words": w} for s, i, w in pts], "photos": photos, "sheets": sheets}
    ps._write_json(shelf_path(course, module), shelf)
    return shelf, busy


def keep(course, module, n, shows, where=None):
    sh = load(course, module)
    ph = next((p for p in (sh or {}).get("photos") or [] if p["n"] == n), None)
    if ph is None:
        raise SystemExit("no photograph %s on the shelf of module %s" % (n, module))
    if len(ps.words_of(shows)) < 2:
        raise SystemExit("--shows says what the picture really shows, in a few words: it is what the slide is written on")
    ph.update(kept=True, shows=shows.strip())
    if where:
        known = {(p["sub_ilo"], p["point"]) for p in sh["points"]}
        want = []
        for x in where:
            sid, _, i = x.rpartition("#")
            if not i.isdigit() or (sid, int(i)) not in known:
                raise SystemExit("%s is not a point of this module - `show` lists them" % x)
            want.append([sid, int(i)])
        ph["points"] = want
    ps._write_json(shelf_path(course, module), sh)
    return ph


def show(course, module):
    sh = load(course, module)
    if sh is None:
        return ["No photo shelf for module %s yet: photo_shelf.py make" % module]
    got, out, none = kept(course, module), [], []
    for p in sh["points"]:
        k = (p["sub_ilo"], p["point"])
        out.append("%s#%d  %s" % (k + (p["words"][:120],)))
        for ph in got.get(k) or []:
            out.append("      photo %d: %s (%s, %s)" % (ph["n"], ph["shows"], ph["px"] or "size not recorded", ph["from"]))
        if k not in got:
            none.append("%s#%d" % k)
    n = sum(1 for ph in sh["photos"] if ph.get("kept"))
    out.append("%d photographs found, %d kept; %d of %d points have one%s" % (
        len(sh["photos"]), n, len(sh["points"]) - len(none), len(sh["points"]),
        "" if n else " - look at the sheets and keep the good ones: %s" % ", ".join(sh.get("sheets") or [])))
    if none and n:
        out.append("no photograph: %s - these slides are drawings, tables, cases or numbers, not 3D by default" % ", ".join(none))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=("make", "keep", "show"))
    ap.add_argument("course")
    ap.add_argument("--module", required=True)
    ap.add_argument("--about", action="append", default=[], help="a real thing the module is about, more than once")
    ap.add_argument("--subject", help="the course's subject library, by id or name: its photographs come first")
    ap.add_argument("--web", action="store_true")
    ap.add_argument("--per-point", type=int, default=6)
    ap.add_argument("--budget", type=float, default=300.0)
    ap.add_argument("--photo", type=int)
    ap.add_argument("--shows", default="")
    ap.add_argument("--for", dest="where", action="append", help="<Sub-ILO>#<point>, more than once: only these points")
    o = ap.parse_args(argv)
    import workspace
    course = workspace.work_folder(o.course, create=False)
    if o.cmd == "make":
        shelf, busy = make(course, o.module, o.web, o.per_point, o.budget, about=o.about, subject=o.subject)
        print("%s: %d photographs for %d points\n  look at: %s" % (shelf_path(course, o.module), len(shelf["photos"]),
                                                                   len(shelf["points"]), "\n           ".join(shelf["sheets"]) or "-"))
        if busy:
            print("COMMONS BUSY - the web part stopped; run it again later (what is kept stays kept)")
            return 3
        return 0
    if o.cmd == "keep":
        ph = keep(course, o.module, o.photo, o.shows, o.where)
        print("kept photo %d: %s" % (ph["n"], ph["shows"]))
        return 0
    print("\n".join(show(course, o.module)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
