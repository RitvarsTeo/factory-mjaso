#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""photo_plan - the photographs of the whole course chosen in one go, before the first build.

    photo_plan.py make    <course>                               every place that wants a photograph, grouped by subject; what
                                                                 is chosen already stays, what a rework has is taken in
    photo_plan.py offer   <course> [--subject N ...] [--web] [--library <id>] [--budget 540] [--words "<other words>"]
                                                                 one search a subject, on numbered contact sheets
    photo_plan.py pick    <course> --photo N | --file <picture> --source "<address or book, page>" [--author ..] [--licence ..]
                          --place "M05 s07" [--place "M11 q02"] --shows "<what it shows>" [--reads "<words one can read in it>"]
                          --by "<your name>"
    photo_plan.py leave   <course> --place "M05 s07" --why "<why>"     no true photograph: this place gets a figure
    photo_plan.py sheet   <course>                               every picture and shared 3D part not looked at yet, each once
    photo_plan.py verdict <course> --photo p012 | --part <3D part> --checker "<name>" --sees "<..>" --match yes|partly|no
                          [--kind component|place|drawing|screen|other] [--context aboard|ashore|neutral|no_ship] [--wrong ..]
                          [--people none|protected|unprotected]
    photo_plan.py place   <course> [--library <id>]              the passed ones into the modules' folders and build sheets
    photo_plan.py show    <course> [--module N]                  what is chosen, left for a figure, open
    photo_plan.py check   <course>                               exit 1 while a place is open or a rule is broken

WHY THIS EXISTS
Each module looked for its own photographs. The same ones came back in up to eight modules, text cards stood on pale
pictures, and all of it was found when 30 modules were built. One list for the course serves a subject with one search
and holds the rules a script can hold, before anything is built:
  * a source is shown in two modules at most, never in two that follow each other, and once in a module; crops of one
    source, copies of it and the same picture at another size are one source
  * the words one can read in a question's photograph do not say its answer
  * under a sort's cards a dark, calm picture is offered first; a pale one may stand there, the words have their own plate
  * at least 800 px on the long side (a note under 1600)
  * people only with the protection the course teaches - the checker says so, and a "no" fails the picture
The order for a place: the course's own files and the libraries, the web (any licence, the credit kept), then a figure.
There is no photograph to take. Two failed picks at one place, and it gets a figure.

Scripts are written a wave at a time: `make` again takes the new ones in. A choice stands while its place asks for the same.
Everything is in working_claude/PHOTO_PLAN.json and photo_plan/ beside it.
"""
from __future__ import annotations

import argparse
import contextlib
import glob
import hashlib
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS = os.path.dirname(os.path.dirname(HERE))
COMPILE = os.path.join(SKILLS, "course-factory", "compile", "scripts")
for _p in (HERE, COMPILE, os.path.join(SKILLS, "course-visuals", "scripts")):
    if _p not in sys.path:
        sys.path.append(_p)
import content_script as cs  # noqa: E402
import photo_search as ps  # noqa: E402
import workspace  # noqa: E402

PLAN = "PHOTO_PLAN.json"
FOLDER = "photo_plan"
MOST_MODULES = 2
SMALL, SOFT = 800, 1600                 # px on the long side: refused under the first, noted under the second
PALE, PALE_SHARE, BRIGHT, BUSY = 170, 0.30, 130, 45      # white card text: pale pixels, their share, the mean, the mean edge
SAME_SUBJECT = 0.4                      # the share of the telling words two places' wishes have in common
TELLING = 7                             # the first words of a wish name the thing; the rest is its setting
PER_SUBJECT = 8
FAILS_MOST = 2                          # picks that failed at one place before it gets a figure
SHAPES = ("box", "cylinder", "sphere", "arrow", "dimension", "flow", "zone", "outline", "pipe")    # 3D parts that are no thing
ONE_PICTURE = re.compile(r"File:|\.(?:jpe?g|png|webp)\b|\bimage[ _/]?\d", re.I)       # an origin that names one picture
PAGE = re.compile(r"https?://[^/]+/.|\bpage \d|\bp\. ?\d", re.I)                         # one that names the page it was on


# ------------------------------------------------------------------------------------------------- the plan's file
def path_of(course, *more):
    return workspace.claude_path(course, *(more or (PLAN,)))


def load(course):
    return ps._read_json(path_of(course), None)


def save(course, plan):
    os.makedirs(os.path.dirname(path_of(course)), exist_ok=True)
    ps._write_json(path_of(course), plan)


def modules(course):
    arch = ps._read_json(path_of(course, "architecture.json"), {}) or {}
    nums = []
    for m in arch.get("modules") or []:
        with contextlib.suppress(TypeError, ValueError):
            nums.append(int(m.get("module")))
    return sorted(set(nums)) + ["final"]


def script_of(course, module):
    """the module's script, when it is written to its end"""
    p = cs.paths(course, module)["script"]
    s = ps._read_json(p, None)
    whole = isinstance(s, dict) and s.get("screens") and not any(x.get("to_write") for x in s["screens"])
    return s if whole else None


# ------------------------------------------------------------------------------------------------- the places
def on_words(s):
    """white card text stands straight on this question's photograph (a sort's cards; the other scenes have a dark ground)"""
    import play_pages
    return play_pages.ENGINE.get(s.get("mechanic")) == "stream"


def places_of(script, mid):
    """[{"id", "module", "slot", "tile", "sort", "wants", "aspect", "dark", "answer"}] - every place of a script that wants a
    photograph: slides, tiles, questions whose way of answering shows one, practicals"""
    import play_pages
    out = []
    for s in script.get("screens") or []:
        pic = cs.picture_of(s)
        if s.get("picture_from") or pic["kind"] not in ("photo", "photo_to_take") or s.get("mechanic") in play_pages.NO_PICTURE:
            continue                                            # a case on another slide's picture is no place of its own
        tiles = pic["items"] or [str(t["shows"]) for t in s.get("tiles") or [] if isinstance(t, dict) and t.get("shows")]
        task = s.get("kind") in cs.TASKS
        answer = []
        if task:
            right = cs.correct_letters(s)
            opts = s.get("options") or []
            answer = [str(o) for L, o in zip(cs.letters(len(opts)), opts) if L in right] or cs.lines_of(s.get("answer"))
        for k, wants in enumerate(tiles or [pic["shows"] or s.get("title") or s.get("question") or ""], 1):
            out.append({"id": "%s %s%s" % (mid, s["id"], "#%d" % k if tiles else ""), "module": mid, "slot": s["id"],
                        "tile": k if tiles else None, "wants": ps.plain_shows(wants), "aspect": pic["aspect"], "answer": answer,
                        "sort": "tile" if tiles else "question" if task else "practical" if s.get("kind") == "activity" else "slide",
                        "dark": task and on_words(s)})
    return out


def telling(wants):
    """the first words that name the thing; what must NOT be in the picture says nothing about its subject"""
    return ps.words_of(re.sub(r"\b(?:no|not|without|never)\b[^,;.]*", " ", wants))[:TELLING]


def group(places, subjects):
    """each place's "subject": a number of `subjects` [{"n", "words"}], new ones added - one search serves all its places"""
    words = [telling(p["wants"]) for p in places]
    df = {}
    for ws in words + [g["words"] for g in subjects]:
        for w in ws:
            df[w] = df.get(w, 0) + 1
    weight = lambda ws: sum(math.log(1 + (len(words) + 1) / float(df[w])) for w in ws)       # noqa: E731
    for p, ws in zip(places, words):
        if p.get("subject"):
            continue
        best = max(subjects, key=lambda g: weight([w for w in ws if w in g["words"]]) / (min(weight(ws), weight(g["words"])) or 1),
                   default=None)
        if not best or weight([w for w in ws if w in best["words"]]) < SAME_SUBJECT * (min(weight(ws), weight(best["words"])) or 1):
            best = {"n": max([g["n"] for g in subjects], default=0) + 1, "words": ws, "about": p["wants"][:160]}
            subjects.append(best)
        p["subject"] = best["n"]


# ------------------------------------------------------------------------------------------------- one source
def source_keys(meta, path=None, more=()):
    """what makes two files one source: the address, the library's record, the file they were cut or copied from, the bytes"""
    said = [str(meta.get(k) or "").strip() for k in ("url_or_origin", "page_url", "original_url", "source", "source_file",
                                                     "commons_title", "commons_page")]
    # a page may hold several pictures: it stands for the picture only where no record names the picture itself
    said = [v for v in said if ONE_PICTURE.search(v)] or [v for v in said if PAGE.search(v)]
    keys = {"u:" + ps.url_key("/wiki/" + v if v.startswith("File:") else v) for v in said}
    for k in ("copied_from", "cropped_from", "derived_from", "origin_library", "origin"):
        m = re.search(r"([\w.-]{8,})\.(?:jpe?g|png|webp)\s*$", str(meta.get(k) or ""), re.I)
        if m:
            keys.add("o:" + m.group(1).lower())
    keys |= {"i:" + str(meta[k]) for k in ("library_id", "gas_library_id") if meta.get(k)}
    keys |= {"h:" + str(meta[k]) for k in ("sha256", "library_sha256") if meta.get(k)}
    if path and os.path.isfile(path):
        keys.add("h:" + sha(path))
    return sorted(keys | set(more))


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def one_source(a, b):
    """two of the plan's photographs come from one: an address, bytes or origin in common, one cut from the other, or alike"""
    ka, kb = set(a["keys"]), set(b["keys"])
    return bool(ka & kb or a.get("name") in kb or b.get("name") in ka or ps.same_picture({"dhash": a.get("dhash")}, "", b.get("dhash")))


def measure(path):
    """(width, height, white text can stand on it)"""
    from PIL import Image, ImageFilter, ImageStat
    with Image.open(path) as im:
        w, h = im.size
        g = im.convert("L").resize((160, 100))
    edge = ImageStat.Stat(g.filter(ImageFilter.FIND_EDGES).crop((2, 2, 158, 98))).mean[0]
    pale = sum(g.histogram()[PALE:]) / 16000.0
    return w, h, pale <= PALE_SHARE and ImageStat.Stat(g).mean[0] <= BRIGHT and edge <= BUSY


def photo_of(path, meta, shows, by, where, course):
    """the plan's record of one picture file"""
    w, h, dark = measure(path)
    return {"file": os.path.relpath(path, course).replace("\\", "/"), "from": where, "shows": shows, "picked_by": by, "w": w, "h": h,
            "dark": dark, "keys": source_keys(meta, path), "name": "o:" + os.path.splitext(os.path.basename(path))[0].lower(),
            "dhash": ps.dhash_of(path), "meta": meta}


# ------------------------------------------------------------------------------------------------- the rules
def number(mid, plan):
    """the final assessment follows the last module"""
    return int(mid[1:]) if mid != "FINAL" else max([int(p["module"][1:]) for p in plan["places"] if p["module"] != "FINAL"], default=0) + 1


def says_answer(place, reads):
    """an answer whose telling words can all be read in the picture"""
    have = set(re.findall(r"[a-z0-9]+", str(reads or "").lower()))
    for a in place.get("answer") or []:
        ws = [w for w in re.findall(r"[a-z0-9]+", a.lower()) if len(w) > 2 or w.isdigit()]
        if ws and set(ws) <= have:
            return a
    return ""


def verdict_fails(ph):
    """why the look at this picture does not pass, \"\" when it does, None when nobody has looked at it for its places"""
    import picture_check
    v = ph.get("verdict")
    if not v:
        return None
    why = picture_check.failing(dict(v, picked_by=ph.get("picked_by")))
    if v.get("people") == "unprotected":
        why = "; ".join(x for x in (why, "people without the protection the course teaches") if x)
    return why


def blocks(plan, place, pid, ph, had=False):
    """[why] this photograph may not stand at this place. had: the module already shows it (its size is not judged again)"""
    why, users = [], {}
    for p in plan["places"]:
        if p["id"] != place["id"] and p.get("pick") and (p["pick"] == pid or one_source(plan["photos"][p["pick"]], ph)):
            users.setdefault(p["module"], p["id"])
    if place["module"] in users:
        why.append("%s of the same module shows this source" % users.pop(place["module"]))
    if len(users) >= MOST_MODULES:
        why.append("two modules show this source already: %s" % ", ".join(sorted(users.values())))
    near = [i for m, i in users.items() if abs(number(m, plan) - number(place["module"], plan)) == 1]
    if near:
        why.append("the module next to it shows this source: %s" % ", ".join(near))
    if pid in (place.get("failed") or []):
        why.append("it failed the look at this place")
    elif verdict_fails(ph):
        why.append("it failed the look: " + verdict_fails(ph))
    if max(ph["w"], ph["h"]) < SMALL and not had:
        why.append("%d px on the long side, %d is the least" % (max(ph["w"], ph["h"]), SMALL))
    said = says_answer(place, ph.get("reads"))
    if said:
        why.append("one can read the answer in it: " + said)
    return why


# ------------------------------------------------------------------------------------------------- make
def sheet_of(course, module):
    import compile_module as cm
    p = cm.build_path(course, module)
    return p, ps._read_json(p, {}) or {}


def folder_of(course, module):
    import compile_module as cm
    return cm.module_folder(course, module)[0] or ""


def finished(course, module):
    import run_status
    try:
        return run_status.built(course, module)
    except Exception:                                           # noqa: BLE001 - files that cannot be read are no finished module
        return False


def tile_of(entry, rel):
    tiles = [str((t.get("photo") or t.get("figure") or "") if isinstance(t, dict) else t or "").replace("\\", "/")
             for t in entry.get("tiles") or entry.get("items") or []]
    return tiles.index(rel) + 1 if rel in tiles else None


def make(course):
    """the plan as the scripts and build sheets are now: earlier choices kept, new places added, the pictures a course already
    has taken in under the same rules (finished modules first: they keep what they show)"""
    import compile_module as cm
    import picture_check
    import precheck
    old = load(course) or {}
    was = {p["id"]: p for p in old.get("places") or []}
    plan = {"places": [], "subjects": old.get("subjects") or [], "photos": old.get("photos") or {}, "offers": old.get("offers") or [],
            "parts": old.get("parts") or {}}
    scripts, changed = {cs.mid(m): (m, script_of(course, m)) for m in modules(course)}, set()
    for mid, (m, script) in scripts.items():
        for p in places_of(script, mid) if script else []:
            before = was.get(p["id"]) or {}
            if before.get("wants") == p["wants"]:
                p.update({k: before[k] for k in ("subject", "pick", "left", "failed", "refused", "had", "placed") if before.get(k)})
            elif before:
                changed.add(p["id"])
            plan["places"].append(p)
    group(plan["places"], plan["subjects"])
    known = {(p["module"], p["slot"], p["tile"]): p for p in plan["places"]}
    done = {mid: finished(course, m) for mid, (m, s) in scripts.items() if s}
    for mid in sorted(done, key=lambda x: (not done[x], number(x, plan) if plan["places"] else 0)):
        m, script = scripts[mid]
        sheet, mdir = sheet_of(course, m)[1], folder_of(course, m)
        by = {s["id"]: s for s in script["screens"]}
        kind = lambda x: ("slide", "activity").index(k) if (k := (by.get(x[0]) or {}).get("kind")) in ("slide", "activity") else 2    # noqa: E731
        for sid, rel, _ in sorted(precheck.sheet_photos(sheet), key=kind):          # a slide keeps its photograph before a question does
            path, s = os.path.join(mdir, rel), by.get(sid) or {}
            if s.get("picture_from") or not s or not os.path.isfile(path):
                continue
            tile = tile_of(sheet["screens"][sid], rel)
            p = known.get((mid, sid, tile)) or known.get((mid, sid, None))
            if p and p.get("pick"):
                continue
            pid = "o" + sha(path)[:10]
            if p and (pid in (p.get("refused") or {}) or p.get("left")):
                continue                                        # it was turned down here before
            if not p:                                           # a picture on a screen whose script asks for none: looked at all the same
                p = {"id": "%s %s%s" % (mid, sid, "#%d" % tile if tile else ""), "module": mid, "slot": sid, "tile": tile, "extra": True,
                     "wants": ps.plain_shows(cs.picture_of(s)["shows"] or s.get("title") or s.get("question") or ""), "aspect": "",
                     "answer": [], "sort": "has", "dark": s.get("kind") in cs.TASKS and on_words(s), "subject": None}
                if any(x["id"] == p["id"] for x in plan["places"]):
                    continue                                    # its second picture (a pair's two): the module's own check has it
                plan["places"].append(p)
                known[(mid, sid, tile)] = p
            ph = plan["photos"].get(pid)
            if ph is None:
                meta = cm.photo_meta(mdir, rel)
                shows = meta.get("shows")
                try:
                    ph = photo_of(path, meta, "; ".join(map(str, shows)) if isinstance(shows, list) else str(shows or ""),
                                  str(meta.get("picked_by") or ""), "had", course)
                except OSError:
                    continue
                st, rec = picture_check.state(course, mid, rel, path, (sid,))
                if st in ("pass", "accepted"):                  # looked at already, and nothing changed since
                    ph["seen_in_module"] = True
                plan["photos"][pid] = ph
            why = [] if done[mid] else blocks(plan, p, pid, ph, had=True)
            if p["id"] in changed and not done[mid]:
                why.append("the place asks for something else now (pick --photo %s when it still shows that)" % pid)
            if why:
                p.setdefault("refused", {})[pid] = "; ".join(why)
            else:
                p.update(pick=pid, had=rel)
    plan["places"] = [p for p in plan["places"] if not (p.get("extra") and not p.get("pick") and not p.get("refused"))]
    for p in open_places(plan):
        now = str(in_sheet(course, scripts[p["module"]][0], p) or "")
        if done.get(p["module"]):
            p["left"] = "the module is finished without one"
        elif now and not p.get("refused") and not now.lower().endswith(precheck.PHOTO_EXT):
            p["left"] = "the module shows a drawing here"
    plan["parts"] = parts_of(course, scripts, plan["parts"])
    save(course, plan)
    return plan


def parts_of(course, scripts, before):
    """{type: {"modules", "see", "on", "verdict"}} - each distinct 3D part of the scenes the build sheets name, once"""
    out = {}
    for mid, (m, script) in scripts.items():
        for sid, b in sorted((sheet_of(course, m)[1].get("screens") or {}).items()) if script else []:
            name = str(b.get("figure") or "") if isinstance(b, dict) else ""
            spec = path_of(course, "figures", mid, name)
            if not name.endswith(".kit3d.json") or not os.path.isfile(spec):
                continue
            for t in {str(x.get("type")) for x in (ps._read_json(spec, {}) or {}).get("parts") or [] if isinstance(x, dict)} - set(SHAPES):
                part = out.setdefault(t, {"modules": [], "see": "", "specs": []})
                part["modules"] += [mid] if mid not in part["modules"] else []
                part["specs"].append(os.path.relpath(spec, course).replace("\\", "/"))
                shots = sorted(glob.glob(path_of(course, "_build", "walk", mid, sid + "_k*.png")), key=lambda x: (len(x), x))
                part["see"] = part["see"] or (os.path.relpath(shots[-1], course).replace("\\", "/") if shots else "")
    kit = os.path.join(SKILLS, "course-visuals", "kit3d", "kit3d.js")
    for t, part in out.items():
        # a part found wrong is looked at again once the kit or a scene it is in has changed
        part["on"] = hashlib.sha256("".join(sha(p) for p in [kit] + [os.path.join(course, x) for x in part["specs"]]).encode()).hexdigest()[:16]
        v = (before.get(t) or {}).get("verdict")
        if v and (v["ok"] or v.get("on") == part["on"]):
            part["verdict"] = v
    return out


# ------------------------------------------------------------------------------------------------- offer
def own_files(course):
    """the course's own photographs with words to find them by: (words, record) - what earlier searches kept, and the shelves'"""
    import photo_shelf
    out, root = [], os.path.join(course, "found_sources")
    rows = ps.credits_rows(course)
    for d, _, files in os.walk(root) if os.path.isdir(root) else []:
        meta = ps._read_json(os.path.join(d, "_photo_meta.json"), {}) or {}
        for f in files:
            rec = dict(meta.get(f) or {})
            if f in rows and not rec:
                r = rows[f]
                rec = {"shows": r["shows"], "author": r["owner"], "source": r["page"], "url_or_origin": r["image"], "licence": r["licence"]}
            if rec and f.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
                out.append((set(ps.words_of(photo_shelf.text_of(rec))), dict(rec, _path=os.path.join(d, f), _library="course", _ship="neutral")))
    for m in modules(course):
        for ph in (photo_shelf.load(course, m) or {}).get("photos") or []:
            if ph.get("kept") and os.path.isfile(str(ph.get("path"))):
                out.append((set(ps.words_of(ph.get("shows"))), dict(ph, _path=ph["path"], _library="shelf", _ship=ph.get("ship_context"))))
    return out


def usable(plan, subject, keys):
    """a source with these keys can still stand at an open place of the subject"""
    ph = {"keys": keys, "w": SMALL, "h": SMALL, "dark": True}
    return any(not blocks(plan, p, "", ph) for p in open_places(plan) if p["subject"] == subject)


def open_places(plan):
    return [p for p in plan["places"] if not p.get("pick") and not p.get("left")]


def offer(course, only=(), web=False, budget=540.0, library=None, words="", indexes=None, search=None):
    """-> (the plan, [contact sheets], the subjects still to search on the web, busy). One search a subject: the course's own
    files and the libraries, then - asked - the web where those have fewer than its places need. words: other words for the one
    subject named, searched again"""
    import photo_shelf
    plan = load(course) or make(course)
    need = {}
    for p in open_places(plan):
        need[p["subject"]] = need.get(p["subject"], 0) + 1
    subjects = [g for g in plan["subjects"] if need.get(g["n"]) and (not only or g["n"] in only)]
    extra = [os.path.join(workspace.master_of(course), "photo_library")]
    lib = own_files(course) + photo_shelf.library(indexes if indexes is not None else ps.library_indexes(extra))
    first = {os.path.normcase(os.path.basename(os.path.dirname(x))) for x in (ps.subject_assets(library), ps.subject_assets("common")) if x}
    first |= {"course", "shelf"}
    weight, t0, busy, left = photo_shelf.rarity(lib), time.time(), False, []
    have = {(o["subject"], k) for o in plan["offers"] for k in o["keys"]}

    def put(g, keys, rec):
        if any((g["n"], k) in have for k in keys) or not usable(plan, g["n"], keys):
            return
        have.update((g["n"], k) for k in keys)
        plan["offers"].append(dict(rec, n=len(plan["offers"]) + 1, subject=g["n"], keys=keys))

    for g in subjects:
        for a in photo_shelf.matches(words or " ".join(g["words"]), lib, weight, PER_SUBJECT, first):
            meta = {k: v for k, v in a.items() if not k.startswith("_") and k not in ("path", "points", "n", "kept", "key")}
            if a["_library"] not in ("course", "shelf"):
                meta["library_id"] = a.get("id")
            rec = {"from": a["_library"], "path": a["_path"], "meta": meta, "px": a.get("px") or "", "licence": a.get("licence") or "",
                   "says": ps.strip_html(str(a.get("shows") or a.get("description") or ""))[:160]}
            if a.get("candidates"):                              # a shelf's web photograph: only its small picture is here so far
                rec.update({"candidates": a["candidates"], "candidate": a["candidate"]})
                meta = next((c for c in (ps._read_json(a["candidates"], {}) or {}).get("candidates") or [] if c.get("n") == a["candidate"]), {})
            put(g, source_keys(meta), rec)
        mine = sum(o["subject"] == g["n"] for o in plan["offers"])
        if not words and (mine >= need[g["n"]] + 1 or g.get("searched")):
            continue
        if not web or busy or budget - (time.time() - t0) < 30:
            left.append(g["n"])
            continue
        out = path_of(course, FOLDER, "web", "%03d%s" % (g["n"], "_" + ps.slug(words, 24) if words else ""))
        try:
            res = (search or ps.search)(words or " ".join(g["words"][:3]), n=PER_SUBJECT, out=out, budget=60.0, max_queries=4)
        except (ps.CommonsBusy, RuntimeError):
            busy = True
            left.append(g["n"])
            continue
        g["searched"] = time.strftime("%Y-%m-%d")
        for c in res.get("candidates") or []:
            put(g, source_keys(c), {"from": "web", "path": os.path.join(out, "thumbs", "%02d.jpg" % c["n"]), "candidates":
                                    os.path.join(out, "candidates.json"), "candidate": c["n"], "px": c.get("size") or "",
                                    "licence": c.get("licence") or "", "says": (c.get("description") or c["title"])[:160]})
        save(course, plan)
    show_ = [o for g in subjects for o in plan["offers"] if o["subject"] == g["n"] and usable(plan, g["n"], o["keys"])]
    sheets = sheets_of(course, "offer", [(o["n"], o["path"], o["px"], o["licence"], "S%d %s" % (o["subject"], o["says"])) for o in show_], 24)
    save(course, plan)
    return plan, sheets, left, busy


def sheets_of(course, name, rows, most):
    """numbered contact sheets of rows (n, path, size, licence, words) -> their paths"""
    folder, out = path_of(course, FOLDER), []
    os.makedirs(folder, exist_ok=True)
    for f in glob.glob(os.path.join(folder, name + "_*.png")):
        os.remove(f)
    for k in range(0, len(rows), most):
        part = rows[k:k + most]
        p = os.path.join(folder, "%s_%02d.png" % (name, k // most + 1))
        ps.contact_sheet([{"n": n, "size": px, "licence": lic, "title": w} for n, _, px, lic, w in part], {r[0]: r[1] for r in part}, p)
        out.append(p)
    return out


# ------------------------------------------------------------------------------------------------- pick, leave
def find_place(plan, text):
    want = " ".join(str(text).split()).lower()
    p = next((p for p in plan["places"] if p["id"].lower() == want), None)
    if p is None:
        raise SystemExit("Not done - %s is no place of the plan: photo_plan.py show" % text)
    return p


def fetched(course, plan, off, shows, fetch=None):
    """the offered photograph's own file in photo_plan/picks, and its record"""
    folder = path_of(course, FOLDER, "picks")
    os.makedirs(folder, exist_ok=True)
    stem = "p%03d" % (max([int(k[1:]) for k in plan["photos"] if re.fullmatch(r"p\d+", k)], default=0) + 1)
    if off.get("candidates"):
        c = next((c for c in (ps._read_json(off["candidates"], {}) or {}).get("candidates") or [] if c.get("n") == off["candidate"]), None)
        if c is None:
            raise SystemExit("Not done - the search result of offer %s is gone: photo_plan.py offer again" % off["n"])
        big = c.get("bytes", 0) > ps.HUGE_BYTES or max(c["width"], c["height"]) > ps.HUGE_PX
        url = (big and ps.thumb_for(c["original_url"], c["width"], c["height"])) or c["original_url"]
        dest = os.path.join(folder, stem + ".jpg")
        size = ps.store((fetch or ps.fetch)(url, time.time() + 60), dest)
        return stem, dest, ps.meta_record(c, shows, size, 0, "")
    dest = os.path.join(folder, stem + os.path.splitext(off["path"])[1].lower())
    shutil.copyfile(off["path"], dest)
    return stem, dest, dict(off["meta"], shows=shows)


def pick(course, places, shows, by, photo=None, file=None, source="", author="", licence="", reads="", fetch=None):
    """-> (exit code, [lines])"""
    plan = load(course)
    if plan is None:
        return 2, ["Not done - there is no plan yet: photo_plan.py make"]
    if len(ps.words_of(shows)) < 2 or not by.strip():
        return 2, ["Not done - --shows says in a few words what the picture shows, --by names who picked it"]
    at = [find_place(plan, x) for x in places]
    asked = [p["id"] for p in at if p["answer"] and not reads.strip()]
    if asked:
        return 2, ["Not done - %s is a question: --reads gives the words and numbers one can read in the picture, or \"none\"" % ", ".join(asked)]
    if str(photo or "") in plan["photos"]:
        pid, ph = str(photo), plan["photos"][str(photo)]
    else:
        off = next((o for o in plan["offers"] if str(o["n"]) == str(photo)), None) if photo else None
        if photo and not off:
            return 2, ["Not done - there is no photograph %s on the sheets" % photo]
        if not photo and not (file and os.path.isfile(file) and source.strip()):
            return 2, ["Not done - --file needs the picture itself and --source, where it comes from"]
        off = off or {"path": file, "meta": {k: v for k, v in (("source", source), ("url_or_origin", source), ("author", author),
                                                               ("credit", author), ("licence", licence)) if v}}
        try:
            pid, dest, meta = fetched(course, plan, off, shows, fetch)
        except (RuntimeError, OSError) as e:
            return 1, ["Not picked - the picture did not come (%s): try again at the end, or take another" % e]
        ph = photo_of(dest, meta, shows, by.strip(), off.get("from", "file"), course)
        ph["keys"] = sorted(set(ph["keys"]) | set(off.get("keys") or []))
    ph["reads"] = (ph.get("reads") or "") if reads.strip().lower() in ("", "none") else reads.strip()
    lines, some = [], False
    for p in at:
        free, p2 = p.get("pick"), dict(p, pick=None)
        if len(p.get("failed") or []) >= FAILS_MOST:
            why = ["%d picks failed here: leave it for a figure" % FAILS_MOST]
        else:
            why = blocks(plan, p2, pid, ph)
        if why:
            lines.append("REFUSED %s: %s" % (p["id"], "; ".join(why)))
            continue
        plan["photos"][pid] = ph
        p.pop("left", None)
        p.pop("had", None)
        p["pick"] = pid
        some = True
        lines.append("%s: %s%s" % (p["id"], pid, " (instead of %s)" % free if free and free != pid else ""))
    if max(ph["w"], ph["h"]) < SOFT and some:
        lines.append("note: %dx%d px - a larger original would be sharper (%d px)" % (ph["w"], ph["h"], SOFT))
    if not some and pid not in plan["photos"] and os.path.isfile(os.path.join(course, ph["file"])):
        os.remove(os.path.join(course, ph["file"]))
    save(course, plan)
    return 0 if all(not x.startswith("REFUSED") for x in lines) else 1, lines


def leave(course, places, why):
    plan = load(course) or make(course)
    for p in [find_place(plan, x) for x in places]:
        p.pop("pick", None)
        p.pop("had", None)
        p["left"] = why.strip()
    save(course, plan)


# ------------------------------------------------------------------------------------------------- the one look
def used_photos(plan):
    """{photo id: [its places]}"""
    out = {}
    for p in plan["places"]:
        if p.get("pick"):
            out.setdefault(p["pick"], []).append(p)
    return out


def unseen(plan):
    """[photo ids] nobody but the picker has looked at for the places they stand at"""
    out = []
    for pid, at in used_photos(plan).items():
        ph = plan["photos"][pid]
        if ph.get("verdict"):
            if not {p["id"] for p in at} <= set(ph["verdict"].get("places") or []):
                out.append(pid)
        elif not (ph.get("seen_in_module") and all(p.get("had") for p in at)):
            out.append(pid)
    return sorted(out)


def sheet(course):
    """-> (the sheets, [lines]): every picture not looked at yet, each once, with what its places ask for; the 3D parts after"""
    plan = load(course) or make(course)
    ids, at = unseen(plan), used_photos(plan)
    rows = [(k, os.path.join(course, plan["photos"][i]["file"]), "%dx%d" % (plan["photos"][i]["w"], plan["photos"][i]["h"]), i,
             " / ".join(p["id"] for p in at[i])) for k, i in enumerate(ids, 1)]
    lines = []
    for k, i in enumerate(ids, 1):
        lines.append("%d. %s  %s" % (k, i, os.path.join(course, plan["photos"][i]["file"])))
        lines += ["      %s (%s) names: %s%s" % (p["id"], p["sort"], p["wants"][:200],
                                                 "  | its answer: " + " / ".join(p["answer"])[:160] if p["answer"] else "") for p in at[i]]
    for t, part in sorted(plan["parts"].items()):
        if not part.get("verdict"):
            lines.append("3D part %s, in %s: %s" % (t, ", ".join(part["modules"]), os.path.join(course, part["see"]) if part["see"] else
                                                    "no picture of it yet - render %s (course-visuals/kit3d/scripts/shot3d.mjs)" % part["specs"][0]))
    return sheets_of(course, "check", rows, 12), lines


def verdict(course, photo, checker, rec):
    """-> (exit code, line). A picture that does not pass leaves its places open again"""
    import picture_check
    plan = load(course) or {}
    ph = (plan.get("photos") or {}).get(photo)
    if ph is None:
        return 2, "Not done - there is no photograph %s in the plan" % photo
    if not checker.strip() or checker.strip().lower() == str(ph.get("picked_by") or "").strip().lower():
        return 2, "Not done - the checker is somebody else than the picker (%s)" % (ph.get("picked_by") or "-")
    if rec["subject_kind"] == "document" and not (rec.get("readable") and rec.get("personal")):
        return 2, "Not done - a page of a document needs --readable (can its words be read on a tablet) and --personal yes|no"
    if rec["subject_kind"] not in picture_check.NO_SHIP and not rec["ship_context"]:
        return 2, "Not done - --context: is it aboard, ashore, neutral, or no_ship when its place is not about a ship"
    at = used_photos(plan).get(photo) or []
    ph["verdict"] = dict(rec, checked_by=checker.strip(), places=[p["id"] for p in at])
    why = verdict_fails(ph)
    if why:
        for p in at:
            p.setdefault("failed", []).append(photo)
            p.pop("pick", None)
            p.pop("had", None)
    save(course, plan)
    return 0, "%s: %s" % (photo, "does not pass - %s. Open again: %s" % (why, ", ".join(p["id"] for p in at)) if why else "passes")


def part_verdict(course, part, checker, ok, sees):
    plan = load(course) or {}
    rec = (plan.get("parts") or {}).get(part)
    if rec is None:
        return 2, "Not done - no scene of the course has the 3D part %s" % part
    rec["verdict"] = {"ok": ok, "sees": sees, "checked_by": checker, "on": rec["on"]}
    save(course, plan)
    return 0, "%s: %s" % (part, "passes" if ok else "is wrong - the modules %s wait until it is mended" % ", ".join(rec["modules"]))


# ------------------------------------------------------------------------------------------------- into the modules
def starter_sheet(course, module):
    """the module's build sheet, made the factory's own way when there is none -> "" or why not"""
    if os.path.isfile(sheet_of(course, module)[0]):
        return ""
    r = subprocess.run([sys.executable, os.path.join(COMPILE, "compile_module.py"), course, "--module", str(module), "--init-build"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return "" if os.path.isfile(sheet_of(course, module)[0]) else (r.stdout + r.stderr).strip()[-300:] or "no build sheet was made"


def put_in_sheet(sheet_, script, p, rel):
    """the build sheet's entry of this place names the picture; the placeholder that stood there is let go"""
    import play_pages
    s = next((x for x in script["screens"] if x["id"] == p["slot"]), {})
    e = sheet_.setdefault("screens", {}).setdefault(p["slot"], {})
    if p["tile"]:
        tiles = e.setdefault("tiles", [])
        while len(tiles) < p["tile"]:
            tiles.append("")
        k = p["tile"] - 1
        tiles[k] = dict(tiles[k], photo=rel) if isinstance(tiles[k], dict) else rel
        still = any("_placeholder_" in str(t) for t in tiles)
    else:
        keys = ["photo"] if s.get("mechanic") in play_pages.PHOTO_ONLY or (s.get("kind") in cs.TASKS and e.get("photo")) else \
            ["figure", "photo"] if s.get("kind") == "activity" else ["figure"]
        for k in ("figure", "photo"):
            if k not in keys and "_placeholder_" in str(e.get(k) or ""):
                e.pop(k)
        e.update({k: rel for k in keys})
        still = False
    if s.get("kind") in ("slide", "activity"):
        e["visual_kind"] = "photo"
    if not still:
        for k in ("placeholder", "_placeholder", "no_picture", "photo_to_take"):
            e.pop(k, None)
    if e.get("areas"):
        e["_areas"] = "a new picture: put each answer's box on its thing (picture_briefs.py areas)"
    return e


def place(course, library=None):
    """-> [lines]. Each passed photograph into its modules: the file, its record and credit, the build sheet, the subject
    check's verdict. What a module already shows only gets the verdict"""
    import picture_check
    import placeholder
    plan, lines = load(course) or make(course), []
    waiting, at = set(unseen(plan)), used_photos(plan)
    for m in modules(course):
        mid = cs.mid(m)
        todo = [p for p in plan["places"] if p["module"] == mid and p.get("pick") and p["pick"] not in waiting
                and to_place(course, m, plan, p)]
        if not todo:
            continue
        why = starter_sheet(course, m)
        if why:
            lines.append("%s: not placed - %s" % (mid, why))
            continue
        script, mdir = script_of(course, m), folder_of(course, m)
        bp, sheet_ = sheet_of(course, m)
        img = os.path.join(mdir, "assets", "img")
        os.makedirs(img, exist_ok=True)
        records = picture_check.load(course, mid)
        for p in todo:
            ph = plan["photos"][p["pick"]]
            src, rel = os.path.join(course, ph["file"]), p.get("had")
            if not rel:
                rel = "assets/img/%s_%s%s_%s%s" % (mid.lower(), p["slot"], "_%d" % p["tile"] if p["tile"] else "",
                                                   ps.slug(ph["shows"], 24), os.path.splitext(src)[1].lower())
                shutil.copyfile(src, os.path.join(mdir, rel))
                meta = dict(ph["meta"], picked_by=ph["picked_by"], used_in="%s %s" % (mid, p["slot"]), px="%dx%d" % (ph["w"], ph["h"]))
                mp = os.path.join(img, "_photo_meta.json")
                ps._write_json(mp, dict(ps._read_json(mp, {}) or {}, **{os.path.basename(rel): meta}))
                e = put_in_sheet(sheet_, script, p, rel)
                others = [x["id"] for x in at[p["pick"]] if x["id"] != p["id"]]
                others += [x["id"] for k, xs in at.items() for x in xs if k != p["pick"] and one_source(plan["photos"][k], ph)]
                if others:
                    e["reuse_why"] = "The photo plan shows this source in two modules at most: here and at %s." % ", ".join(others)
                else:
                    e.pop("reuse_why", None)
                placeholder.remove(mdir, p["slot"] + ("_%d" % p["tile"] if p["tile"] else ""))
                if ph["from"] == "web" and not ph.get("filed"):
                    ph["filed"] = credit(course, m, os.path.join(mdir, rel), meta, library)
                lines.append("%s: %s" % (p["id"], rel))
            p["placed"] = p["pick"]
            v = ph.get("verdict")
            if v:
                slots = sorted({x["slot"] for x in at[p["pick"]] if x["module"] == mid})
                records[rel] = dict({k: v.get(k) for k in ("sees", "subject_match", "subject_kind", "ship_context", "wrong_subject", "checked_by")},
                                    sha256=sha(os.path.join(mdir, rel)), slots=slots, part="", picked_by=ph["picked_by"] or picture_check.UNRECORDED,
                                    note="looked at once for the whole course (photo_plan.py)")
        cs.save(bp, sheet_)
        picture_check.save(course, mid, records)
        save(course, plan)
    return lines


def credit(course, module, path, meta, library):
    """a web photograph's credit line, and - a subject library named - its copy there, so the next course finds it"""
    cr = os.path.join(course, "found_sources", "photos", "web", "WEB_PHOTO_CREDITS.md")
    os.makedirs(os.path.dirname(cr), exist_ok=True)
    head = "" if os.path.exists(cr) else ps.CREDITS_HEAD
    with io.open(cr, "a", encoding="utf-8") as f:
        f.write(head + ps.credit_row(os.path.basename(path), meta))
    lib = ps.library_for(course, library) if library else None
    if lib and module != "final":
        ps.add_to_library(lib, path, os.path.basename(path), meta, course, module, path)
    return True


def to_place(course, module, plan, p):
    """a passed choice that is not in its module yet - or, for a picture the module had, whose verdict is not"""
    if p.get("had"):
        return p.get("placed") != p["pick"] and not plan["photos"][p["pick"]].get("seen_in_module")
    return p.get("placed") != p["pick"] or not in_sheet(course, module, p)


def in_sheet(course, module, p):
    """the build sheet's own picture at this place, or \"\""""
    e = (sheet_of(course, module)[1].get("screens") or {}).get(p["slot"])
    e = e if isinstance(e, dict) else {}
    if p["tile"]:
        t = (e.get("tiles") or []) + [""] * p["tile"]
        t = t[p["tile"] - 1]
        got = (t.get("photo") or t.get("figure")) if isinstance(t, dict) else t
    else:
        got = e.get("photo") or e.get("figure") or e.get("custom_figure") or e.get("tiles")
    return "" if "_placeholder_" in str(got or "") else got or ""


# ------------------------------------------------------------------------------------------------- where it stands
def status(course, module, script=None, plan=None):
    """a module's part of the plan: {"open": places to choose for, "look": pictures to look at, "place": passed and not in the
    module yet, "figures": places left for a figure that have none, "wrong": 3D parts found wrong}"""
    mid = cs.mid(module)
    script, plan = script or script_of(course, module), plan if plan is not None else load(course)
    out = {"open": [], "look": [], "place": [], "figures": [], "wrong": []}
    by = {p["id"]: p for p in (plan or {}).get("places") or [] if p["module"] == mid}
    waiting = set(unseen(plan)) if plan else set()
    for p in places_of(script, mid) if script else []:
        q = by.get(p["id"])
        if not q or q["wants"] != p["wants"] or not (q.get("pick") or q.get("left")):
            out["open"].append(p["id"])
        elif q.get("left"):
            now = in_sheet(course, module, q)
            turned = {plan["photos"][k]["file"].rsplit("/", 1)[-1] for k in q.get("refused") or {} if k in plan["photos"]}
            if not now or os.path.basename(str(now)) in turned:
                out["figures"].append(p["id"])
        elif q["pick"] in waiting:
            out["look"].append(p["id"])
        elif to_place(course, module, plan, q):
            out["place"].append(p["id"])
    for t, part in sorted((plan or {}).get("parts", {}).items()):
        if mid in part["modules"] and not (part.get("verdict") or {}).get("ok"):
            out["wrong" if part.get("verdict") else "look"].append("the 3D part " + t)
    return out


def problems(course):
    """[lines] - what keeps the choice from being done: a place with nothing chosen, a choice that breaks a rule"""
    plan = load(course)
    if plan is None:
        return ["there is no plan yet: photo_plan.py make"]
    out = []
    for m in modules(course):
        script = script_of(course, m)
        if script and not finished(course, m):
            out += ["%s: nothing is chosen, and it is not left for a figure" % i for i in status(course, m, script, plan)["open"]]
    for p in plan["places"]:
        if p.get("pick") and not p.get("had"):
            out += ["%s: %s" % (p["id"], x) for x in blocks(plan, dict(p, pick=None), p["pick"], plan["photos"][p["pick"]])]
    return out


def to_look_at(course):
    """[lines] - pictures and 3D parts nobody has looked at yet, and passed ones that are in no module yet"""
    plan = load(course) or {"places": [], "photos": {}, "parts": {}}
    out = ["%s has no verdict" % i for i in unseen(plan)]
    out += ["the 3D part %s has no verdict" % t for t, part in sorted(plan["parts"].items()) if not part.get("verdict")]
    for m in modules(course):
        out += ["%s: passed and not in the module yet (photo_plan.py place)" % i for i in status(course, m, None, plan)["place"]]
    return out


def lines_of(plan, module=None):
    out, subjects = [], {g["n"]: g for g in plan["subjects"]}
    rows = [p for p in plan["places"] if module is None or p["module"] == module]
    for n in sorted({p["subject"] for p in rows if p.get("subject")}):
        mine = [p for p in rows if p.get("subject") == n]
        out.append("S%d  %s  (%d place%s)" % (n, subjects[n]["about"][:110], len(mine), "" if len(mine) == 1 else "s"))
        for p in mine:
            ph = plan["photos"].get(p.get("pick")) or {}
            now = "%s: %s" % (p["pick"], ph.get("shows", "")[:80]) if p.get("pick") else "a figure: " + p["left"] if p.get("left") else "OPEN"
            out.append("      %-10s %-9s %s\n                 -> %s" % (p["id"], p["sort"], p["wants"][:130], now))
            out += ["                 turned down: %s - %s" % (os.path.basename(plan["photos"][k]["file"]), why)
                    for k, why in (p.get("refused") or {}).items() if k in plan["photos"]]
    open_ = [p for p in rows if not p.get("pick") and not p.get("left")]
    out.append("%d place(s) for a photograph, %d subject(s): %d chosen, %d left for a figure, %d open; %d picture(s) and %d 3D "
               "part(s) to look at" % (len(rows), len({p["subject"] for p in rows if p.get("subject")}), sum(bool(p.get("pick")) for p in rows),
                                       sum(bool(p.get("left")) for p in rows), len(open_), len(unseen(plan)),
                                       sum(not x.get("verdict") for x in plan["parts"].values())))
    return out


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    import picture_check
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = {n: sub.add_parser(n) for n in ("make", "offer", "pick", "leave", "sheet", "verdict", "place", "show", "check")}
    for x in p.values():
        x.add_argument("course")
    p["offer"].add_argument("--subject", type=int, action="append", default=[])
    p["offer"].add_argument("--web", action="store_true")
    p["offer"].add_argument("--words", default="", help="other words to search one --subject by")
    p["offer"].add_argument("--budget", type=float, default=540.0)
    for n in ("offer", "place"):
        p[n].add_argument("--library", help="the course's subject library, by id or name")
    for n in ("pick", "leave"):
        p[n].add_argument("--place", action="append", required=True)
    for k in ("--photo", "--file", "--source", "--author", "--licence", "--reads"):
        p["pick"].add_argument(k, default="")
    p["pick"].add_argument("--shows", required=True)
    p["pick"].add_argument("--by", required=True)
    p["leave"].add_argument("--why", required=True)
    v = p["verdict"]
    v.add_argument("--photo")
    v.add_argument("--part")
    v.add_argument("--checker", required=True)
    v.add_argument("--sees", required=True)
    v.add_argument("--match", required=True, choices=picture_check.MATCH)
    v.add_argument("--kind", default="component", choices=picture_check.KIND)
    v.add_argument("--context", default="", choices=picture_check.CONTEXT + ("",))
    v.add_argument("--readable", default="", choices=picture_check.READABLE + ("",), help="a page of a document: can its words be read on a tablet")
    v.add_argument("--personal", default="", choices=("yes", "no", ""), help="a page of a document: a real person's name, signature or number on it")
    v.add_argument("--wrong", default="")
    v.add_argument("--people", default="none", choices=("none", "protected", "unprotected"))
    p["show"].add_argument("--module")
    o = ap.parse_args(argv)
    course = workspace.work_folder(os.path.abspath(o.course), create=False)
    if o.cmd == "make":
        plan = make(course)
        print("\n".join(lines_of(plan)))
        return 0
    if o.cmd == "offer":
        if o.words and len(o.subject) != 1:
            print("Not done - --words are for one --subject")
            return 2
        plan, sheets, left, busy = offer(course, o.subject, o.web, o.budget, o.library, o.words)
        print("Look at each once:\n  %s" % ("\n  ".join(sheets) or "- nothing was found"))
        has = {x["subject"] for x in plan["offers"]}
        none = [g for g in plan["subjects"] if g.get("searched") and g["n"] not in has and g["n"] in {p["subject"] for p in open_places(plan)}]
        print("".join("nothing for S%d %s (searched: %s) - other words once (offer --subject %d --web --words \"..\"), then leave it for a "
                      "figure\n" % (g["n"], g["about"][:80], " ".join(g["words"][:3]), g["n"]) for g in none), end="")
        if left:
            print("%d subject(s) have too few: %s\n%s" % (len(left), ", ".join("S%d" % n for n in left),
                  "COMMONS BUSY - run it again later" if busy else "run it again" + ("" if o.web else " with --web")))
        return 3 if busy else 0
    if o.cmd == "pick":
        code, lines = pick(course, o.place, o.shows, o.by, o.photo, o.file, o.source, o.author, o.licence, o.reads)
        print("\n".join(lines))
        return code
    if o.cmd == "leave":
        leave(course, o.place, o.why)
        print("left for a figure: %s" % ", ".join(o.place))
        return 0
    if o.cmd == "sheet":
        sheets, lines = sheet(course)
        print("\n".join(["Look at each sheet once:"] + ["  " + x for x in sheets] + lines) if lines else "Every picture has its look.")
        return 0
    if o.cmd == "verdict":
        if bool(o.photo) == bool(o.part):
            print("Not done - --photo <id> or --part <3D part>")
            return 2
        wrong = [w.strip() for w in o.wrong.split(",") if w.strip()]
        if [w for w in wrong if w not in picture_check.WRONG]:
            print("Not done - --wrong is one or more of: " + ", ".join(picture_check.WRONG))
            return 2
        code, line = part_verdict(course, o.part, o.checker, o.match == "yes" and not wrong, o.sees) if o.part else verdict(
            course, o.photo, o.checker, {"sees": o.sees.strip(), "subject_match": o.match, "subject_kind": o.kind, "ship_context": o.context,
                                         "wrong_subject": wrong, "people": o.people, "readable": o.readable, "personal": o.personal})
        print(line)
        return code
    if o.cmd == "place":
        lines = place(course, o.library)
        print("\n".join(lines) or "nothing to place")
        return 1 if any(": not placed - " in x for x in lines) else 0
    plan = load(course)
    if o.cmd == "show":
        print("\n".join(lines_of(plan, cs.mid(o.module) if o.module else None)) if plan else "There is no plan yet: photo_plan.py make")
        return 0
    found = problems(course)
    print("\n".join(found) or "Every place has its photograph or is left for a figure, and no rule is broken.")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
