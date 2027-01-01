#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""The printed cards and sheets an activity hands out - written once beside the script, printed with the day's papers.

    activity_cards.py check   <course> [--module N]         what is missing or wrong, with the words to write a card from
    activity_cards.py approve <course> --module N --by "<name>"   the cards were read and may be handed out

THE COURSE'S FILES (working_claude/cards/MNN.json, FINAL.json) - outside the content script on purpose: a card added or
corrected reopens no approved script and no built module.
    {"a01": [{"title": "Sheet 1: the cargo table",
              "kind": "sheet",                            a page of its own; "card" (the default): several on an A4, cut apart
              "text": "one line a line",                  and / or
              "rows": [["Cargo", "Marked"], ["...", "..."]],   a table, its head first
              "picture": "assets/img/deck.jpg",           a file of the module
              "blank": 3  or  ["Correction", "Rule"],     lines the trainee writes on
              "copies": "pair"}],                         trainee, pair, group, team, room (the default)
     "a12": {"none": "the ship's own general arrangement"},    the words say print or card, and nothing is to be made
     "approved": {"by", "date", "hash"}}                  set by `approve`; a card changed after it carries DRAFT again

A card holds what the trainee gets, never the answer: the values of the activity's "case_data", not its "what".
additional_materials.py prints them into additional-materials\\practical-kit\\Day_N\\<task>_CARDS.pdf / .docx.
"""
from __future__ import annotations

import argparse
import base64
import datetime
import glob
import hashlib
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import content_script as cs  # noqa: E402
import workspace  # noqa: E402

COPIES = {"trainee": "one per trainee", "pair": "one per pair", "group": "one per group", "team": "one per team",
          "room": "one for the room"}
FIELDS = ("text", "rows", "picture", "blank")
# a data sheet, or the sheet of a named publication, is the source's own; the observation card is the practical kit's
NOT_OURS = re.compile(r"\b(?:(?i:data sheets?|observation cards?|no (?:printed )?(?:cards?|sheets?))|[A-Z]{2,} sheets?)\b")
PRINTED = re.compile(r"\bprint(?:s|ed|outs?)?\b|\b(?:cards?|sheets?)\b", re.I)
ANSWER = re.compile(r"\bplanted\b|\b(?:in)?correctly\b|\b(?:wrong|right)(?:ly)?\b", re.I)
ASKED = re.compile(r"\b(?:find|correct|cross|ring|circle|mark|which|what|name|write|tick|choose|decide|sort)\b", re.I)
MAX_PX = 1600


def folder(course):
    return workspace.claude_path(course, "cards")


def load(course, mid):
    """a module's cards file, {} when it has none"""
    p = os.path.join(folder(course), "%s.json" % mid)
    if not os.path.isfile(p):
        return {}
    try:
        with io.open(p, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return {"_broken": True}
    return d if isinstance(d, dict) else {"_broken": True}


NOT_APPROVED = "the cards are not approved, or changed since"


def cards_hash(doc):
    keep = {k: v for k, v in doc.items() if k != "approved"}
    return hashlib.sha256(json.dumps(keep, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def approved(doc):
    a = doc.get("approved")
    return isinstance(a, dict) and cs.course_mode.person(a.get("by")) and a.get("hash") == cards_hash(doc)


def of(doc, sid):
    """the cards of one activity - [] when it has none, or a file that cannot be read"""
    got = doc.get(str(sid).lower())
    return [c for c in got if isinstance(c, dict)] if isinstance(got, list) else []


def activities(script):
    return [s for s in script.get("screens") or [] if isinstance(s, dict) and s.get("kind") == "activity"]


def words(s, *keys):
    out = []
    for k in keys:
        v = s.get(k)
        out += [str(x) for x in v] if isinstance(v, list) else [str(v)] if v else []
    return out


def hands_out(s):
    """the activity's own words that speak of something printed - [] when it hands out nothing"""
    return [x for x in words(s, "equipment", "setup", "text") if PRINTED.search(NOT_OURS.sub("", x))]


PAPER = re.compile(r"\b(?:lists?|plans?|charts?|forms?|tables?|records?|logs?|notices?|permits?|drawings?|diagrams?|graphs?|procedures?|instructions?|"
                   r"checklists?|schedules?|registers?|letters?|reports?|scripts?)\b", re.I)


def unwritten(s):
    """the papers in an activity's equipment that its set-up never speaks of: does the centre have them, or has nobody written them"""
    setup = {w[:5] for w in re.findall(r"[^\W\d_]{4,}", " ".join(words(s, "setup")).lower())}
    out = []
    for x in words(s, "equipment"):
        m = [w.group(0).lower()[:5] for w in PAPER.finditer(NOT_OURS.sub("", x))]
        if m and not any(w in setup or w.rstrip("s") in setup for w in m):
            out.append(x)
    return out


def lines_of(card):
    """every line of words on a card: [(line, True for a table's cell)]"""
    out = [(str(card.get("title") or ""), False)] + [(x, False) for x in cs.lines_of(card.get("text"))]
    for r in card.get("rows") or []:
        out += [(str(x), True) for x in (r if isinstance(r, list) else [r])]
    return out + [(str(x), False) for x in (card["blank"] if isinstance(card.get("blank"), list) else [])]


def runs(text, n=4):
    w = re.findall(r"[^\W_]+", text.lower())
    return {" ".join(w[i:i + n]) for i in range(len(w) - n + 1)}


def gives_away(card, s):
    """the line of a card that tells the answer: it calls something planted, wrong or right without asking for it, or
    repeats what "case_data" says about a planted value"""
    told = set()
    for x in s.get("case_data") or []:
        what = str(x.get("what") or "") if isinstance(x, dict) else ""
        if ANSWER.search(what):
            told |= runs(what.partition(":")[2] or what)
    for line, cell in lines_of(card):
        if (ANSWER.search(line) and (cell or not ASKED.search(line))) or runs(line) & told:
            return line
    return ""


def picture_file(course, mid, rel):
    """the picture's file in its module (the final's module has its own number), or in the module's assets/img/_unused/: the
    build puts there a picture no tablet page shows, and a card is no tablet page"""
    rel = str(rel).replace("\\", "/").lstrip("/")
    name = "module%s" % mid[1:] if re.match(r"M\d+$", mid) else "module*"
    for x in (rel, "assets/img/_unused/" + rel.split("/")[-1]):
        hits = sorted(glob.glob(os.path.join(glob.escape(os.path.join(course, workspace.MODULES)), name, *glob.escape(x).split("/"))))
        if hits:
            return hits[0]
    return ""


def picture(path):
    """a picture as a print carries it: a JPEG of at most 1600 px, inside the page itself"""
    from PIL import Image, ImageOps
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im)
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
            im = Image.alpha_composite(Image.new("RGBA", im.size, "white"), im)
        im = im.convert("RGB")
        im.thumbnail((MAX_PX, MAX_PX))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=88)
        return {"w": im.width, "h": im.height, "b64": base64.b64encode(buf.getvalue()).decode("ascii")}


# ------------------------------------------------------------------ what is missing or wrong
def problems_of(course, mid, script, doc):
    """[(activity id, problem)] of one module"""
    if doc.get("_broken"):
        return [("", "cards/%s.json cannot be read as JSON" % mid)]
    acts = activities(script)
    out = [(k, "cards/%s.json names %s, which is no activity of the module" % (mid, k)) for k in sorted(doc)
           if k != "approved" and k not in {str(s.get("id")).lower() for s in acts}]
    for s in acts:
        sid = str(s.get("id")).lower()
        got = doc.get(sid)
        none = str(got.get("none") or "").strip() if isinstance(got, dict) else ""
        said = hands_out(s)
        if said and not none and not of(doc, sid):
            out.append((sid, "it hands out something printed (\"%s\") and no card is written: cards/%s.json \"%s\", or "
                             "{\"none\": \"<why nothing is to be made>\"}" % (said[0][:90], mid, sid)))
        for n, c in enumerate(of(doc, sid), 1):
            name = "card %d (%s)" % (n, c.get("title") or "no title")
            if not str(c.get("title") or "").strip() or not any(c.get(k) for k in FIELDS):
                out.append((sid, "%s: a card needs its \"title\" and one of %s" % (name, ", ".join(FIELDS))))
            if c.get("kind", "card") not in ("card", "sheet") or c.get("copies", "room") not in COPIES:
                out.append((sid, "%s: \"kind\" is card or sheet, \"copies\" one of %s" % (name, ", ".join(COPIES))))
            if c.get("picture") and not picture_file(course, mid, c["picture"]):
                out.append((sid, "%s: its picture %s is not in the module" % (name, c["picture"])))
            told = gives_away(c, s)
            if told:
                out.append((sid, "%s gives the answer away: \"%s\"" % (name, told[:90])))
    if any(of(doc, s.get("id")) for s in acts) and not approved(doc):
        out.append(("", NOT_APPROVED + " - they are printed with DRAFT on them "
                        "(activity_cards.py approve --module %s --by)" % (mid[1:].lstrip("0") if mid != "FINAL" else "final")))
    return out


def problems(course, module=None):
    """["M05 a01: ..."] over the course's finished scripts; the modules still being written are not judged, and cards that only
    wait for their approval are the final approval's (course_mode.py), not a fault"""
    import instructor_led as il
    return ["%s%s: %s" % (mid, " " + sid if sid else "", p) for mid, script in il.scripts(course)
            if (module is None and cs.cleared(script)) or mid == module
            for sid, p in problems_of(course, mid, script, load(course, mid)) if NOT_APPROVED not in p]


def unapproved(course):
    """the modules whose printed cards wait for a person, as course_mode.py names them"""
    import instructor_led as il
    return [cs.module_key(mid) for mid, script in il.scripts(course)
            if any(NOT_APPROVED in p for _, p in problems_of(course, mid, script, load(course, mid)))]


def asked_of(course):
    """does the package wait for the cards: a course that has begun them, or is judged by the enforced frameworks. An
    older course is told, not stopped"""
    import ilo_elevation
    return os.path.isdir(folder(course)) or ilo_elevation.enforced(course)


# ------------------------------------------------------------------ the print
def inside(course, mid, card):
    out = []
    src = picture_file(course, mid, card["picture"]) if card.get("picture") else ""
    if src:
        out.append(("picture", picture(src)))
    out += [("p", x) for x in cs.lines_of(card.get("text"))]
    rows = [[str(x) for x in r] for r in card.get("rows") or [] if isinstance(r, list) and r]
    if rows:
        n = max(len(r) for r in rows)
        rows = [r + [""] * (n - len(r)) for r in rows]
        out.append(("table", rows[0], rows[1:]))
    blank = card.get("blank")
    if blank:
        out.append(("lines", [str(x) for x in blank] if isinstance(blank, list) else [""] * int(blank)))
    return out


def blocks_of(course, mid, code, cards, draft):
    """the document of one activity: each sheet on its own page, the cards that follow each other cut from one"""
    out, pile = [], []

    def put(*blocks):
        if out:
            out.append(("page",))
        out.extend(blocks)

    def cut():
        if pile:
            put(("cards", list(pile)))
            del pile[:]

    for c in cards:
        foot = "%s%s - %s" % ("DRAFT - " if draft else "", code, COPIES.get(c.get("copies", "room"), COPIES["room"]))
        if c.get("kind") == "sheet":
            cut()
            put(("h1", c.get("title")), *inside(course, mid, c), ("small", foot))
        else:
            pile.append({"title": c.get("title"), "blocks": inside(course, mid, c), "foot": foot})
    cut()
    return out


def to_print(cards, stem):
    """the instructor's lines: the file, and what comes out of it"""
    out = []
    for key, label in COPIES.items():
        names = [str(c.get("title")) for c in cards if c.get("copies", "room") == key]
        if names:
            out.append("%s_CARDS.pdf, %s: %s" % (stem, label, "; ".join(names)))
    return out


def files(course, mid, code, stem, sid, base, to_html):
    """[(path, kind, payload)] for additional_materials.plan(): one activity's cards as PDF and Word"""
    doc = load(course, mid)
    cards = of(doc, sid)
    if not cards:
        return []
    blocks = blocks_of(course, mid, "%s %s" % (mid, code), cards, not approved(doc))
    return [(base + "_CARDS.pdf", "pdf", to_html("%s %s - cards" % (mid, code), blocks)), (base + "_CARDS.docx", "docx", blocks)]


# ------------------------------------------------------------------ the commands
def cmd_check(course, module):
    import instructor_led as il
    n = 0
    for mid, script in il.scripts(course):
        if module and mid != module:
            continue
        for s in activities(script):
            if not load(course, mid).get(str(s.get("id")).lower()):
                for x in unwritten(s):
                    print("LOOK: %s %s: \"%s\" - the set-up does not say where this paper comes from, and it has no card" % (mid, s.get("id"), x[:110]))
        by = {}
        for sid, p in problems_of(course, mid, script, load(course, mid)):
            by.setdefault(sid, []).append(p)
        for sid, ps in by.items():
            n += len(ps)
            for p in ps:
                print("PROBLEM: %s%s: %s" % (mid, " " + sid if sid else "", p))
            s = next((x for x in activities(script) if str(x.get("id")).lower() == sid), None)
            if s and any("no card is written" in p for p in ps):
                for k in ("title", "text", "equipment", "setup"):
                    for x in words(s, k):
                        print("    %s: %s" % (k, x.replace("\n", "\n        ")))
                for x in s.get("case_data") or []:
                    if isinstance(x, dict):
                        print("    value: %s (%s) - for you, never on the card: %s" % (x.get("value"), x.get("where"), x.get("what")))
    print("activity_cards: %d problem(s)" % n if n else "activity_cards: every activity that hands out something printed has it")
    return 1 if n else 0


def cmd_approve(course, module, by):
    import instructor_led as il
    doc = load(course, module)
    script = dict(il.scripts(course)).get(module)
    if not script or not doc or doc.get("_broken"):
        print("activity_cards: no readable script or cards/%s.json" % module)
        return 1
    bad = [(sid, p) for sid, p in problems_of(course, module, script, doc) if NOT_APPROVED not in p]
    if bad:
        for sid, p in bad:
            print("PROBLEM: %s %s: %s" % (module, sid, p))
        print("activity_cards: not approved")
        return 1
    doc["approved"] = {"by": by, "date": datetime.date.today().isoformat(), "hash": cards_hash(doc)}
    cs.save(os.path.join(folder(course), "%s.json" % module), doc)
    print("activity_cards: the cards of %s approved by %s" % (module, by))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=("check", "approve"))
    ap.add_argument("course")
    ap.add_argument("--module")
    ap.add_argument("--by")
    a = ap.parse_args(argv)
    course = workspace.work_folder(a.course, create=False)
    module = cs.mid(re.sub(r"^M(?=\d)", "", a.module, flags=re.I)) if a.module else None
    if a.cmd == "check":
        return cmd_check(course, module)
    if not module or not str(a.by or "").strip():
        ap.error("approve needs --module and --by")
    return cmd_approve(course, module, a.by.strip())


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
