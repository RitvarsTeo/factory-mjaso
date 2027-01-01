# -*- coding: utf-8 -*-
"""test_photo_plan - the places of a made-up course, one source in two modules at most, the look, the way into the modules,
and a later module that joins without the earlier ones being chosen again.

    python test_photo_plan.py
"""
from __future__ import annotations

import io
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import photo_plan as pp  # noqa: E402
import content_script as cs  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    if not ok:
        FAILS.append(name)
    print(("  ok    " if ok else "  FAIL  ") + name + (("  -> " + str(detail)[:700]) if detail and not ok else ""))


def put(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with io.open(path, "w", encoding="utf-8") as f:
        f.write(json.dumps(data, ensure_ascii=False))


def picture(path, k, size=(1700, 1000), ground=(40, 50, 60)):
    """a picture that looks like no other: a few boxes placed by its number"""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    im = Image.new("RGB", size, ground)
    d = ImageDraw.Draw(im)
    for j in range(5):
        x, y = (k * 311 + j * 557) % (size[0] - 300), (k * 173 + j * 389) % (size[1] - 200)
        d.rectangle((x, y, x + 300, y + 200), fill=tuple(min(255, c + 25 + (j * k * 7) % 50) for c in ground))
    im.save(path)
    return path


def slide(sid, shows, **more):
    return dict({"id": sid, "kind": "slide", "title": "A slide", "visual_kind": "photo",
                 "picture": {"kind": "photo", "aspect": "16:9", "shows": shows}}, **more)


def course_in(tmp, name, modules):
    course = os.path.join(tmp, name, "course")
    put(os.path.join(course, "working_claude", "architecture.json"), {"modules": [{"module": n} for n in range(1, modules + 1)]})
    return course


def write(course, module, *screens):
    put(cs.paths(course, module)["script"], {"module": module, "screens": list(screens)})


def sheet(course, module, screens):
    put(pp.sheet_of(course, module)[0], {"module": module, "screens": screens})


def choose(course, place, file, source, shows="a cargo pump on deck", **more):
    return pp.pick(course, [place] if isinstance(place, str) else place, shows, "picker", file=file, source=source, **more)


YES = {"sees": "a pump on a deck", "subject_match": "yes", "subject_kind": "component", "ship_context": "aboard", "wrong_subject": [],
       "people": "none"}

with tempfile.TemporaryDirectory() as tmp:
    pics = os.path.join(tmp, "pics")
    a, b, d = (picture(os.path.join(pics, "%s.png" % n), k) for n, k in (("a", 1), ("b", 2), ("d", 9)))
    pale = picture(os.path.join(pics, "pale.png"), 5, ground=(225, 225, 225))
    small = picture(os.path.join(pics, "small.png"), 6, size=(640, 480))

    # ---------------------------------------------------------------- the places
    c = course_in(tmp, "places", 6)
    sort = {"id": "q01", "kind": "self-check", "mechanic": "categorise", "question": "Sort them.", "answer": "Open: valve one\nShut: valve two",
            "picture": {"kind": "photo", "aspect": "4:3", "shows": "a control room on a ship"}, "visual_kind": "photo"}
    choice = {"id": "q02", "kind": "self-check", "mechanic": "single_choice", "question": "Which pressure is it?", "options": ["7 bar", "9 bar"],
              "correct": "B", "picture": {"kind": "photo", "aspect": "4:3", "shows": "a pressure gauge"}, "visual_kind": "photo"}
    write(c, 1, slide("s01", "a cargo pump on deck, no people"), slide("s02", "", picture={"kind": "photo", "items": ["a gauge", "a valve"]}),
          slide("s03", "a drawing", picture={"kind": "figure", "shows": "a flow"}, visual_kind="schematic"),
          slide("s04", "a cargo pump again", picture_from="s01"), sort, choice)
    write(c, 3, slide("s01", "a cargo pump on the deck of a ship"))
    write(c, 4, slide("s01", "a cargo pump on deck seen close"))
    write(c, 6, slide("s01", "two people signing a contract"))
    plan = pp.make(c)
    ids = [p["id"] for p in plan["places"]]
    check("every slide, tile and question that wants a photograph is a place; a figure and another slide's picture are not",
          ids == ["M01 s01", "M01 s02#1", "M01 s02#2", "M01 q01", "M01 q02", "M03 s01", "M04 s01", "M06 s01"], ids)
    by = {p["id"]: p for p in plan["places"]}
    check("places that ask for one thing are one subject, whatever the module", by["M01 s01"]["subject"] == by["M03 s01"]["subject"]
          == by["M04 s01"]["subject"] != by["M06 s01"]["subject"], [(p["id"], p["subject"]) for p in plan["places"]])
    check("only the sort's cards stand on their photograph", [p["id"] for p in plan["places"] if p["dark"]] == ["M01 q01"])

    # ---------------------------------------------------------------- the rules
    code, lines = choose(c, "M01 s01", a, "https://commons.wikimedia.org/wiki/File:Pump_a.jpg")
    check("a photograph is chosen for a place", code == 0 and "M01 s01: p001" in lines[0], lines)
    crop = os.path.join(pics, "crop.png")
    Image.open(a).crop((100, 100, 1500, 900)).save(crop)
    code, lines = choose(c, "M03 s01", crop, "https://upload.wikimedia.org/wikipedia/commons/1/1a/Pump_a.jpg")
    check("a crop of it may stand in one module further on", code == 0, lines)
    code, lines = choose(c, "M06 s01", crop, "https://commons.wikimedia.org/wiki/File:Pump_a.jpg")
    check("the third module is refused, crops counted as one source", code == 1 and "two modules show this source" in lines[0], lines)
    code, lines = choose(c, "M04 s01", b, "a maker's book, page 3")
    check("another one for the next place", code == 0, lines)
    code, lines = pp.pick(c, ["M03 s01"], "a cargo pump on deck", "picker", photo="p003")
    check("the module next to it may not show the same", code == 1 and "next to it" in lines[0], lines)
    code, lines = choose(c, "M01 s02#1", a, "somewhere else")
    check("nor the same module twice, the same bytes under another name", code == 1 and "of the same module" in lines[0], lines)
    check("... and stands well on a slide", choose(c, "M06 s01", pale, "https://example.org/pale.jpg", "two people and a paper")[0] == 0)
    check("under 800 px is refused", "800 is the least" in choose(c, "M01 s02#1", small, "https://example.org/small.jpg")[1][0])
    check("a question's picture says what one can read in it", choose(c, "M01 q02", d, "https://example.org/d.jpg")[0] == 2)
    code, lines = choose(c, "M01 q02", d, "https://example.org/d.jpg", reads="PUMP 2, 9 bar")
    check("the answer in it is refused", code == 1 and "answer in it: 9 bar" in lines[0], lines)
    check("... another number is not", choose(c, "M01 q02", d, "https://example.org/d.jpg", reads="0 to 16")[0] == 0)
    left = pp.problems(c)
    check("what is still open is named", len(left) == 3 and all("nothing is chosen" in x for x in left), left)
    pp.leave(c, ["M01 s02#1", "M01 s02#2", "M01 q01"], "nothing true in the libraries or on the web")
    check("left for a figure, the choice is done: there is no photograph to take", pp.problems(c) == [], pp.problems(c))

    # ---------------------------------------------------------------- the one look
    sheets, lines = pp.sheet(c)
    check("one sheet for the whole course, each picture once", len(sheets) == 1 and os.path.isfile(sheets[0])
          and sum(x[:1].isdigit() for x in lines) == 5, lines)
    check("the picker is not the checker", pp.verdict(c, "p001", "picker", dict(YES))[0] == 2)
    page = dict(YES, subject_kind="document", ship_context="")
    check("a page of a document is asked its own two questions", pp.verdict(c, "p001", "looker", page)[0] == 2)
    check("... and passes with them, without a ship", pp.verdict(c, "p001", "looker", dict(page, readable="yes", personal="no"))[1].endswith("passes"))
    pp.verdict(c, "p001", "looker", dict(YES))
    check("nothing goes into a module before its look", not any("M04" in x for x in pp.status(c, 4)["place"]) and pp.status(c, 4)["look"] == ["M04 s01"])
    code, line = pp.verdict(c, "p003", "looker", dict(YES, people="unprotected"))
    check("people without the protection taught fail it, and its place is open again", "does not pass" in line
          and pp.status(c, 4)["open"] == ["M04 s01"], line)
    check("the same one is refused there from now on", pp.pick(c, ["M04 s01"], "a cargo pump on deck", "picker", photo="p003")[0] == 1)
    e_ = picture(os.path.join(pics, "e.png"), 13)
    code, lines = choose(c, "M04 s01", e_, "https://example.org/e.jpg")
    pp.verdict(c, lines[0].split(": ")[1], "looker", dict(YES, subject_match="partly"))
    code, lines = choose(c, "M04 s01", picture(os.path.join(pics, "f.png"), 17), "https://example.org/f.jpg")
    check("after two that failed the place gets a figure", code == 1 and "leave it for a figure" in lines[0], lines)

    # ---------------------------------------------------------------- into the modules
    sheet(c, 1, {"s01": {"figure": "assets/img/_placeholder_s01.png", "placeholder": "photo", "why": "kept"}})
    sheet(c, 3, {})
    for pid in pp.unseen(pp.load(c)):
        pp.verdict(c, pid, "looker", dict(YES))
    lines = pp.place(c)
    s1, s3 = (json.load(io.open(pp.sheet_of(c, n)[0], encoding="utf-8"))["screens"]["s01"] for n in (1, 3))
    rel = s1["figure"]
    check("the passed one is in the module, its build sheet names it, the placeholder's marks are gone",
          os.path.isfile(os.path.join(c, "modules", "module01", rel)) and "placeholder" not in s1 and s1["why"] == "kept", (lines, s1))
    check("the second module says why the source is shown again", "M01 s01" in s3.get("reuse_why", ""), s3)
    meta = json.load(io.open(os.path.join(c, "modules", "module01", "assets", "img", "_photo_meta.json"), encoding="utf-8"))
    check("its record keeps the source and the picker", meta[os.path.basename(rel)]["picked_by"] == "picker"
          and "Pump_a" in meta[os.path.basename(rel)]["source"], meta)
    import picture_check
    st = picture_check.state(c, "M01", rel, os.path.join(c, "modules", "module01", rel), ("s01",), "picker")[0]
    check("the look counts as the module's own subject check: no second one", st == "pass", st)
    plan = pp.load(c)
    place = next(p for p in plan["places"] if p["id"] == "M01 q01")
    light = {"keys": ["u:light"], "w": 1600, "h": 1000, "dark": False, "reads": "none"}
    check("a pale picture may stand under a sort's cards: their words have a plate", pp.blocks(plan, place, "p99", light) == [], pp.blocks(plan, place, "p99", light))
    check("the module has nothing left but its figures", pp.status(c, 1)["figures"] == ["M01 s02#1", "M01 s02#2", "M01 q01"]
          and not any(pp.status(c, 1)[k] for k in ("open", "look", "place")), pp.status(c, 1))

    # ---------------------------------------------------------------- a later module
    before = {p["id"]: (p.get("pick"), p["subject"]) for p in pp.load(c)["places"]}
    write(c, 5, slide("s01", "a cargo pump on deck, running"), slide("s02", "a lifeboat"))
    after = {p["id"]: (p.get("pick"), p["subject"]) for p in pp.make(c)["places"]}
    check("a module written later joins; the earlier choices stand", all(after[k] == v for k, v in before.items())
          and set(after) - set(before) == {"M05 s01", "M05 s02"} and after["M05 s01"][1] == after["M01 s01"][1], after)
    write(c, 3, slide("s01", "a fire hose on deck"))
    pp.make(c)
    check("a place that asks for something else now is open again", pp.status(c, 3)["open"] == ["M03 s01"], pp.status(c, 3))

    # ---------------------------------------------------------------- the search
    asked = []

    def search(q, n, out, budget, max_queries):
        asked.append(q)
        t = picture(os.path.join(out, "thumbs", "01.jpg"), 40 + len(asked), size=(500, 300))
        cand = {"n": 1, "title": "File:Found %d.jpg" % len(asked), "page_url": "https://commons.wikimedia.org/wiki/File:Found_%d.jpg" % len(asked),
                "original_url": "https://upload.wikimedia.org/wikipedia/commons/1/1a/Found_%d.jpg" % len(asked), "width": 1700, "height": 1000,
                "size": "1700x1000", "bytes": 10, "licence": "CC BY 4.0", "artist": "A. Person", "thumb_url": t}
        put(os.path.join(out, "candidates.json"), {"candidates": [cand]})
        return {"candidates": [cand]}

    c2 = course_in(tmp, "search", 5)
    write(c2, 1, slide("s01", "a lifeboat in its davits"))
    write(c2, 3, slide("s01", "a lifeboat in its davits, stowed"))
    write(c2, 5, slide("s01", "a windlass with its chain"))
    pp.make(c2)
    plan, sheets, left, busy = pp.offer(c2, indexes=[])
    check("without --web the thin subjects are named", len(left) == 2 and not asked, left)
    plan, sheets, left, busy = pp.offer(c2, web=True, indexes=[], search=search)
    check("one search serves every place of a subject", len(asked) == 2 and not left and len(plan["offers"]) == 2 and sheets, (asked, left))
    pp.offer(c2, web=True, indexes=[], search=search)
    check("a subject is searched once", len(asked) == 2, asked)
    raw = io.BytesIO()
    Image.open(a).convert("RGB").save(raw, "JPEG")
    code, lines = pp.pick(c2, ["M01 s01", "M03 s01"], "a lifeboat in its davits", "picker", photo="1", fetch=lambda url, end: raw.getvalue())
    check("one photograph for two modules that are not neighbours, its credit kept", code == 0
          and pp.load(c2)["photos"]["p001"]["meta"]["licence"] == "CC BY 4.0", lines)

    # ---------------------------------------------------------------- a rework: what the course has
    c3 = course_in(tmp, "rework", 5)
    spec = {"parts": [{"type": "vent_mast"}, {"type": "box"}]}
    for n in (1, 3, 5):
        write(c3, n, slide("s01", "a cargo pump on deck"), slide("s02", "", picture={"kind": "3d", "shows": "a mast"}, visual_kind="model_3d"))
        img = os.path.join(c3, "modules", "module%02d" % n, "assets", "img")
        picture(os.path.join(img, "pump%d.png" % n), n * 3)
        put(os.path.join(img, "_photo_meta.json"), {"pump%d.png" % n: {"source": "https://commons.wikimedia.org/wiki/File:Pump.jpg", "shows": "a pump"}})
        put(os.path.join(c3, "working_claude", "figures", "M%02d" % n, "s02.kit3d.json"), spec)
        sheet(c3, n, {"s01": {"figure": "assets/img/pump%d.png" % n}, "s02": {"figure": "s02.kit3d.json"}})
    plan = pp.make(c3)
    by = {p["id"]: p for p in plan["places"]}
    check("the course's own pictures are taken in; the third module with one source is turned down with the reason",
          by["M01 s01"].get("pick") and by["M03 s01"].get("pick") and not by["M05 s01"].get("pick")
          and "two modules" in list(by["M05 s01"]["refused"].values())[0], by)
    check("a shared 3D part is looked at once for all its modules", list(plan["parts"]) == ["vent_mast"]
          and plan["parts"]["vent_mast"]["modules"] == ["M01", "M03", "M05"], plan["parts"])
    pp.part_verdict(c3, "vent_mast", "looker", False, "it carries a cap")
    check("a wrong part keeps every module with it from being built", all(pp.status(c3, n)["wrong"] for n in (1, 3, 5)))
    put(os.path.join(c3, "working_claude", "figures", "M01", "s02.kit3d.json"), {"parts": [{"type": "vent_mast", "h": 3}]})
    pp.make(c3)
    check("mended, it is looked at again", "the 3D part vent_mast" in pp.status(c3, 1)["look"] and not pp.status(c3, 1)["wrong"])

print("\n%d failed" % len(FAILS) if FAILS else "\nall passed")
sys.exit(1 if FAILS else 0)
