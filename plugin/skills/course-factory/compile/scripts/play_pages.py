# -*- coding: utf-8 -*-
"""play_pages - every trainee question as a played task (course-task-ux/assets/gb_play.js), for task_pages.py.

A module whose build sheet says "task_frame": "play" has all its questions played: the new ways of answering
(scripts/play_formats.py) and every older one, turned into the data of an engine from the same approved words - a script
is never changed for it. ENGINE says which engine plays which way of answering; `_<engine or mechanic>` below makes its data.

The page carries a question's data packed (data-play) and its words in a hidden list with data-script-field="answer", so
check_script_match.py compares them with the script as on every task page."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import sys

import compile_module as cm
import content_script as cs

sys.path.insert(0, os.path.dirname(cs.__file__))
import play_formats as pf  # noqa: E402

e, a = cm.e, cm.a
INSTRUMENTS = os.path.join(os.path.dirname(os.path.dirname(cs.__file__)), "knowledge", "instruments.json")
INSTRUMENT_DIR = os.path.join(cm.SKILLS, "course-task-ux", "assets", "instruments")
# which engine plays a way of answering
ENGINE = {"single_choice": "ask", "multi_select": "ask", "choose_and_justify": "ask", "compare": "ask", "critique": "ask", "read_instrument": "ask",
          "cloze": "gaps", "panel_operate": "gaps", "scenario": "incident", "order": "nextstep", "build_the_plan": "nextstep", "timeline": "tape",
          "categorise": "stream", "match": "stream", "true_false": "stream", "hotspot": "showme", "label_diagram": "showme", "where_it_sits": "mapspot",
          "spot_the_hazard": "inspect", "spot_the_error": "paper", "find_the_fault": "parts", "fill_matrix": "table", "calculate": "number", "set_value": "number",
          "operate_system": "system", "read_meter": "instrument", "find_the_limit": "probe", "predict_curve": "predict", "fill_form": "form", "radio_call": "radio",
          "tank_test": "tanktest", "radar_traffic": "radar", "clear_inbox": "inbox", "dock_plan": "plan", "open_phase": "probes"}
SCENES = ("incident", "nextstep", "tape", "radio")          # played over a photograph of the place
# what a played question shows of its build sheet's picture: only a photograph (under its words or beside them), or none
NUMBER = re.compile(r"-?\d+(?:[.,]\d+)?$")
PHOTO_ONLY = ("scenario", "order", "build_the_plan", "timeline", "radio_call", "categorise", "match", "true_false", "find_the_fault")
NO_PICTURE = ("spot_the_error", "cloze", "fill_matrix", "compare", "operate_system", "read_meter", "find_the_limit",
              "predict_curve", "tank_test", "radar_traffic", "clear_inbox", "dock_plan", "open_phase")
CLOCK = re.compile(r"^\s*(\d{1,2}[:.]\d{2}|(?:Day|Week|Hour|Minute|Step)\s+\d+[^|]{0,12})\s*\|\s*(.+)$", re.I)


def on(build):
    return str((build or {}).get("task_frame") or "").lower() == "play"


def unshown(q, b):
    """why the picture the build sheet gives a played question is never seen, or \"\""""
    rel, m = str((b or {}).get("photo") or (b or {}).get("figure") or "").replace("\\", "/"), q.get("mechanic")
    if (b or {}).get("photo") and m not in PHOTO_ONLY + NO_PICTURE:
        return "'%s' takes its picture from \"figure\": the \"photo\" is never shown" % m
    if not rel or m not in PHOTO_ONLY + NO_PICTURE:
        return ""
    if m in NO_PICTURE:
        return "'%s' is played without a picture" % m
    photo = rel.lower().endswith((".jpg", ".jpeg", ".webp", ".png")) and "/fig/" not in rel and "still3d" not in rel
    return "" if photo else "'%s' shows only a photograph, never a drawing or a 3D scene" % m


def dashed(x):
    """the task's words as the page shows them: the bar of a "label | value" line as a dash"""
    if isinstance(x, str):
        return x.replace(" | ", " \u2013 ")
    if isinstance(x, dict):
        return {k: dashed(v) for k, v in x.items()}
    return [dashed(v) for v in x] if isinstance(x, (list, tuple)) else x


def pack(obj):
    obj = dashed(obj)
    return base64.b64encode(json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).decode("ascii")


def timed(s):
    m = CLOCK.match(s)
    return (m.group(1), m.group(2).strip()) if m else ("", s.strip())


class Ctx:
    """one question being built: its words, its build sheet entry, and where its problems and its pictures go"""

    def __init__(self, n, q, b, mdir, figdir, figs, probs):
        self.n, self.q, self.b, self.mdir, self.figdir, self.figs, self.probs = n, q, b, mdir, figdir, figs, probs
        self.where, self.m, self.nodes = "%s (%s)" % (q.get("set") or "", q["id"]), cs.mech(q), []
        self.picks = []

    def bad(self, words):
        self.probs.append("%s: %s" % (self.where, words))

    def key(self, label, ok):
        """the key a choice is reported by, so the class debrief can say how many made it: named as debrief_map.py names it"""
        k = cs.gb_key(self.q["id"], label, 1 if ok else 0)
        self.picks.append((label, k))
        return k

    def say(self, words):
        """what the script says happens at, or is true of, a step, a part or an item: its "says" """
        return next((str(v) for k, v in (self.q.get("says") or {}).items() if cs.same_words(k, words)), "")

    def look(self, words):
        """the hint for whoever got this item wrong (the script's wrong feedback) - never shown beside a right answer"""
        return cs.wrong_part(cs.wrong_entry(self.q, None, words), "feedback")

    def picture(self, rel=None, tap=False):
        """({"src", "w", "h", "alt"} or {"node", "w", "h"}, the Fig) of the question's picture - (None, None) when it has none"""
        import task_pages as tp
        b = dict(self.b, figure=rel) if rel else self.b
        if not (b.get("figure") or "").strip():
            return None, None
        fig = tp.figure_for(self.q, b, self.mdir, self.figdir, self.probs, self.where, show_only=not tap)
        if not fig:
            return None, None
        self.figs["_see"] = True                        # the page loads the full-screen viewer (task_pages.py)
        html = fig.html(False, self.q["id"])
        w, h = fig.vb[2], fig.vb[3]
        m = re.search(r'<img[^>]*\bsrc="([^"]+)"[^>]*?(?:\balt="([^"]*)")?', html) if fig.kind == "img" else None
        if m:
            c = re.search(r'<img[^>]*\bdata-credit="([^"]*)"', html)
            return dict({"src": cm.html.unescape(m.group(1)) if hasattr(cm, "html") else m.group(1).replace("&amp;", "&"), "w": w, "h": h, "alt": cs_unescape(m.group(2) or "")},
                        **({"credit": cs_unescape(c.group(1))} if c else {})), fig
        self.figs["_n2d"] = self.figs.get("_n2d") or fig.kind == "n2d"
        self.figs["_kit"] = self.figs.get("_kit") or fig.kind == "kit"
        node = "pf-%s-%d" % (self.q["id"], len(self.nodes))
        self.nodes.append('<div id="%s" class="pf" data-no-zoom hidden>%s</div>' % (a(node), html))
        d = {"node": node, "w": w, "h": h}
        if fig.kind == "n2d":
            d["n2d"] = re.search(r'data-n2d="(#[^"]+)"', html).group(1)
        return d, fig

    def ground(self):
        """the scene words are written over: only a real photograph. A drawing has words and parts of its own, and under other
        words neither is read - the build sheet's "photo" gives the scene, or its "figure" when that is a photograph"""
        rel = str(self.b.get("photo") or self.b.get("figure") or "")
        if "/fig/" not in rel.replace("\\", "/") and "still3d" not in rel and rel.lower().endswith((".jpg", ".jpeg", ".webp", ".png")):
            return self.picture(rel)[0]
        return None

    def boxes(self, names, need=True):
        """(picture, {name: [left, top, width, height] in %}) of the answers that are places on the picture"""
        import task_pages as tp
        pic, fig = self.picture(tap=True)
        if not pic:
            if need and not (self.b.get("figure") or "").strip():
                self.bad("'%s' is answered on a picture - put its photograph in the build sheet (\"figure\")" % self.m)
            return None, {}
        out = {}
        for n in names:
            box, _ = tp.area(fig, n, self.b, self.where, self.probs)
            if box:
                out[n] = box
        return pic, out


def cs_unescape(s):
    import html
    return html.unescape(s)


def opt(c, words, ok, letter=None):
    """one choice: a wrong one with the reason the script gives it"""
    return {"w": words, "ok": bool(ok), "k": c.key(words, ok), "why": "" if ok else cs.wrong_part(cs.wrong_entry(c.q, letter, words), "feedback")}


def options(c):
    right = cs.correct_letters(c.q)
    return [opt(c, str(o), L in right, L) for L, o in zip(cs.letters(len(c.q.get("options") or [])), c.q.get("options") or [])]


# ------------------------------------------------------------------ the ways of answering that were there before
def _ask(c):
    q, m, ls = c.q, c.m, cs.lines_of(c.q.get("answer"))
    d = {"words": ["Read and look", "Choose your answer", "Check it"]}
    if m == "choose_and_justify":
        d["steps"] = [{"q": "What do you do?", "opts": options(c)},
                      {"q": "Why?", "opts": [opt(c, cs.unstar(x), cs.starred(x)) for x in ls]}]
        d["words"] = ["Choose what you do", "Choose the reason", "Check it"]
    elif m == "critique":
        import interact_formats as fm
        cl = fm.parse(m, q)[1].get("claims") or []
        d["steps"] = [{"said": "“%s”" % x["text"], "keep": True, "opts": [
            {"w": "Keep it: it is right", "ok": not x["opts"][x["right"]], "why": "", "k": c.key(x["text"] + " => keep", not x["opts"][x["right"]])}] +
            [{"w": o, "ok": i == x["right"], "why": "", "k": c.key(x["text"] + " => " + o, i == x["right"])} for i, o in enumerate(x["opts"]) if o]} for x in cl]
        d["words"] = ["Read what was said", "Keep it or correct it", "Go on to the next one"]
    elif m == "compare":
        opts = q.get("options") or []
        rows = [[x.partition(":")[0].strip()] + [v.strip() for v in x.partition(":")[2].split("|")] for x in ls]
        d["steps"] = [{"table": [[""] + opts] + rows, "keep": True, "opts": options(c)}]
        d["words"] = ["Compare the columns", "Choose one", "Check it"]
    else:
        s = {"opts": options(c)}
        if m == "multi_select":
            s["multi"] = len(cs.correct_letters(q))
        shown = c.b.get("figures") or {}
        if shown:                                       # the answers are pictures to recognise
            for L, o in zip(cs.letters(len(s["opts"])), s["opts"]):
                rel = shown.get(o["w"]) or shown.get(L)
                p = c.picture(rel)[0] if rel else None
                if p and p.get("src"):
                    o["img"] = p["src"]
        d["steps"] = [s]
    d["fig"] = c.picture()[0] if m != "compare" else None      # what is compared fills the stage
    many = max([len(s["opts"]) + (1 if s.get("q") or s.get("said") else 0) for s in d["steps"]] + [0]) > 4
    if d["fig"] and d["fig"]["w"] > (1.8 if many else 1.25) * d["fig"]["h"]:      # a wide picture in a narrow column is a stamp
        d["wide"] = True
    return "ask", d, []


def _gaps(c):
    q = c.q
    if c.m == "panel_operate":
        import task_pages as tp
        labels, gaps, start = [], [], []
        for ln in cs.lines_of(q.get("answer")):
            control, _, target = (x.strip() for x in ln.partition("="))
            states = tp.positions(control, target, c.b)
            if not states:
                c.bad("the positions of \"%s\" are not known - give them in the build sheet: \"states\": {\"%s\": [\"%s\", ...]}" % (control, control, target))
                continue
            labels.append(control)
            gaps.append([{"w": s, "ok": s.lower() == target.lower()} for s in states])
            start.append(((c.b.get("start") or {}).get(control) or "").strip())
        return "panel", {"labels": labels, "gaps": gaps, "start": start, "fig": c.picture()[0], "words": ["Look at every control", "Set each one", "Hand it over"]}, []
    text, gaps = [], []
    for i, x in enumerate(re.split(r"\[([^\]]+)\]", q.get("answer") or "")):
        if i % 2:
            gaps.append([{"w": cs.unstar(p), "ok": cs.starred(p)} for p in (y.strip() for y in x.split("|")) if p])
        else:
            text.append(x.strip())
    return "gaps", {"text": text, "gaps": gaps}, []


def _incident(c):
    nodes, ls = {}, cs.lines_of(c.q.get("answer"))
    for i, ln in enumerate(ls):
        sit, _, acts = ln.partition("=>")
        t, say = timed(sit)
        does = []
        for act in [x for x in acts.split("|") if x.strip()]:
            w, _, then = act.partition("->")
            ok = cs.starred(act.strip()) or cs.starred(w.strip())
            w = cs.unstar(w)
            x = {"w": w, "then": cs.unstar(then) or c.say(w) or (not ok and c.look(w)) or ("That was the right thing to do." if ok else "That made it worse."), "d": {"c": 14 if ok else -26}}
            x["k"] = c.key(w, ok)
            if ok:
                x["best"] = 1
            if i + 1 < len(ls):
                x["to"] = "n%d" % (i + 1)
            does.append(x)
        if not any(x.get("best") for x in does):
            c.bad("step %d marks no action *" % (i + 1))
        nodes["n%d" % i] = {"t": t or ("Step %d of %d" % (i + 1, len(ls)) if len(ls) > 1 else "Now"), "say": say, "does": does}
    pic = c.ground()
    d = {"first": "n0", "nodes": nodes, "photo": pic, "meters": [{"id": "c", "label": "Control of the situation", "v": 60, "good": "high"}]}
    f = c.b.get("effect") or {}                         # {"at": [x %, y %], "kind": "cloud" | "smoke"}: it grows while control is lost
    if pic and f.get("at"):
        d["plume"] = {"at": f["at"], "tint": {"smoke": "70,72,76"}.get(f.get("kind"), "235,242,248"), "by": "c"}
    return "incident", d, []


def _nextstep(c):
    ls = cs.lines_of(c.q.get("answer"))
    plan = c.m == "build_the_plan"
    steps = [cs.unstar(x) for x in ls if not plan or cs.starred(x)]
    traps = [x for x in ls if plan and not cs.starred(x)]
    return "nextstep", {"photo": c.ground(), "steps": [{"w": s, "then": c.say(s), "bad": c.look(s)} for s in steps], "traps": [{"w": t, "bad": c.say(t) or c.look(t)} for t in traps],
                        "ask": ["What do you do first?", "What do you do next?"] if plan else ["What comes first?", "What comes next?"],
                        "start": "Every step has to be right the first time."}, []


def _tape(c):
    ev = []
    for i, ln in enumerate(cs.lines_of(c.q.get("answer"))):
        t, w = timed(cs.unstar(ln))
        x = {"t": t or str(i + 1), "w": w}
        if cs.starred(ln):
            x["stop"] = c.say(w) or True
        ev.append(x)
    if not any("stop" in x for x in ev):
        c.bad("marks no event * as the moment to stop")
    elif "stop" in ev[0]:
        c.bad("the first event is the moment to stop, so whoever taps STOP at once is right - put an ordinary event before it, or ask it as `order`")
    return "tape", {"photo": c.ground(), "events": ev, "start": "The replay cannot be paused. Read each line as it happens."}, []


def _stream(c):
    m, into, items = c.m, [], []
    if m == "true_false":
        import interact_formats as fm
        into = ["True", "False"]
        items = [{"w": x["text"], "a": 0 if x["true"] else 1, "why": x["why"],
                  "k": [c.key(x["text"] + " => true", x["true"]), c.key(x["text"] + " => false", not x["true"])]} for x in fm.parse(m, c.q)[1].get("cards") or []]
    elif m == "categorise":
        for ln in cs.lines_of(c.q.get("answer")):
            g, _, rest = ln.partition(":")
            into.append(g.strip())
            items += [{"w": x.strip(), "a": len(into) - 1, "why": c.say(x.strip()), "look": c.look(x.strip())} for x in rest.split(";") if x.strip()]
    else:
        pairs = [[p.strip() for p in x.split("=", 1)] for x in cs.lines_of(c.q.get("answer"))]
        into = list(dict.fromkeys(p[1] for p in pairs))
        items = [{"w": p[0], "a": into.index(p[1]), "why": c.say(p[0]), "look": c.look(p[0])} for p in pairs]
    d = {"into": [{"w": x} for x in into], "items": items, "photo": c.ground(), "need": "Tap your answer", "hint": "Decide here, one at a time",
         "steps": ["Read it", "Decide where it belongs", "See if you were right"]}
    if (c.b.get("scene") or "") == "leak" and len(into) == 2:
        d["fx"], d["photo"] = "leak", None
    return "stream", d, []


def _showme(c):
    ls = cs.lines_of(c.q.get("answer"))
    names = [cs.unstar(x) for x in ls]
    pic, box = c.boxes(names)
    hot = c.m == "hotspot"
    right = [cs.unstar(x) for x in ls if cs.starred(x)]
    parts = [{"name": n, "ask": n, "at": box[n], "why": c.say(n) or (c.look(n) if hot and n not in right else ""), "decoy": hot and n not in right} for n in names if n in box]
    for x in parts if hot else []:                      # which place was tapped reaches the class debrief
        x["k"] = c.key(x["name"], not x["decoy"])
    d = {"photo": pic, "parts": parts, "one": hot and len(right) == 1, "any": hot and len(right) > 1}
    return "showme", d, right if hot else names


def _mapspot(c):
    import interact_pages as ip
    ls = cs.lines_of(c.q.get("answer"))
    part = cs.unstar(ls[0]) if len(ls) == 1 else ""
    norm = lambda s: re.sub(r"\s+", " ", str(s)).strip().lower()
    if (c.b.get("figure") or "").strip().lower().endswith(cm.KIT3D_SPEC):
        import kit3d_still
        import task_pages as tp
        rel = c.b["figure"].strip().replace("\\", "/")
        body, err = cm.read_figure(c.mdir, rel, c.figdir)
        png, why = kit3d_still.still_png(body, c.mdir, os.path.join(c.mdir, cm.KIT3D_PARTS.replace("/", os.sep)), tap=True) if not err else ("", err)
        if err or why:
            c.bad("its 3D scene %s - %s" % (rel, err or why))
            return "showme", {"photo": None, "parts": []}, []
        spec, at = json.loads(body), kit3d_still.still_boxes(c.mdir, png)
        names = {p["id"]: p.get("name") or p["id"] for p in spec.get("parts") or [] if p.get("id")}
        names.update({x["part"]: x["text"] for x in spec.get("labels") or [] if x.get("part") in names and x.get("text")})
        hit = [k for k in at if norm(part) in (norm(names.get(k, k)), norm(k))]
        if len(hit) != 1:
            c.bad("\"%s\" is not one part of the 3D scene %s (parts: %s)" % (part, rel, ", ".join(sorted(names.get(k, k) for k in at))))
        fig = tp.photo_fig(c.q, c.b, png, c.mdir, c.probs, c.where, still=True)
        c.figs["_see"] = True
        names.update({k: k.split("_", 1)[-1].replace("_", " ") for k in at if names.get(k, k) == k and "_" in k})      # an id is never shown
        parts = [{"name": names.get(k, k), "ask": names.get(k, k), "at": list(at[k])[:4], "why": "", "decoy": k not in hit} for k in sorted(at, key=lambda k: at[k][2] * at[k][3])]
        return "showme", {"photo": {"src": "../" + png, "w": fig.vb[2], "h": fig.vb[3]}, "parts": parts, "one": True}, [part]
    spec = ip.map_spec(c.b, c.mdir, c.figdir, c.probs, c.where)
    if not spec:
        return "mapspot", {}, [part]
    names = [s["name"] for s in spec["spots"]]
    if norm(part) not in [norm(x) for x in names]:
        c.bad("\"%s\" is not a spot of its map - the answer is one of: %s" % (part, ", ".join(names)))
    c.figs["_n2d"] = True
    spots = [dict(s, img="../" + s["img"]) if s.get("img") else dict(s) for s in spec["spots"]]
    c.nodes.append('<script type="application/json" id="n2-%s">%s</script>' % (a(c.q["id"]), json.dumps(
        dict(spec, spots=spots, steps=[{}], tap=True), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")))
    return "mapspot", {"n2d": "#n2-" + c.q["id"], "names": names, "right": 1 + [norm(x) for x in names].index(norm(part)) if norm(part) in map(norm, names) else 0}, [part]


def _inspect(c):
    ls = cs.lines_of(c.q.get("answer"))
    names = [cs.unstar(x) for x in ls]
    pic, box = c.boxes(names)
    areas = [{"name": cs.unstar(x), "at": box[cs.unstar(x)], "wrong": cs.starred(x), "why": c.say(cs.unstar(x))} for x in ls if cs.unstar(x) in box]
    return "inspect", {"photo": pic, "areas": areas}, [x["name"] for x in areas if x["wrong"]]


def _paper(c):
    doc = c.b.get("document") or {}
    lines = []
    for ln in cs.lines_of(c.q.get("answer")):
        w, _, why = ln.partition("=>")
        lines.append({"w": cs.unstar(w), "bad": cs.starred(w), "why": why.strip()})
    return "paper", {"title": e(doc.get("title") or "Document"), "ref": e(doc.get("ref") or ""), "lines": lines}, [x["w"] for x in lines if x["bad"]]


def _parts(c):
    signs, parts = [], []
    for ln in cs.lines_of(c.q.get("answer")):
        if ln.lstrip().startswith("!"):
            signs.append(ln.strip().lstrip("!").strip())
            continue
        p, _, see = cs.unstar(ln).partition(":")
        see, _, why = see.partition("=>")
        parts.append({"w": p.strip(), "see": see.strip(), "why": why.strip(), "ok": cs.starred(ln)})
    return "parts", {"signs": signs, "parts": parts, "fig": c.ground()}, [p["w"] for p in parts if p["ok"]]


def _mixed(xs, given):
    """xs in an order of its own, the same at every build, that is none of the given ones"""
    for salt in range(20):
        out = sorted(xs, key=lambda x: hashlib.sha256(("%d %s" % (salt, x)).encode("utf-8")).hexdigest())
        if out not in given:
            break
    return out


def _unordered(vals, rows):
    """a table's values and rows so placed that tapping from first to last does not fill it: numbers rise and words are mixed;
    yes and no stand together;
    where a column's numbers rise down the rows, the rows are mixed instead"""
    cells = [list(v) for _, v in rows]
    down = [x for col in zip(*cells) for x in col] if len({len(v) for v in cells}) == 1 else []
    given = [[x for x in dict.fromkeys(way) if x in vals] for way in (down, [x for v in cells for x in v])]
    nums, says = [x for x in vals if NUMBER.match(x)], [x for x in vals if x.lower() in ("yes", "no")]
    words = [x for x in vals if x not in nums + says]
    if len(words) > 2:
        words = _mixed(words, [[x for x in way if x in words] for way in given] + [words])
    num = lambda x: float(x.replace(",", "."))
    if len(rows) > 2 and any(all(NUMBER.match(x) for x in col) and list(map(num, col)) == sorted(set(map(num, col))) for col in zip(*cells)):
        names = [r for r, _ in rows]
        rows = sorted(rows, key=lambda r, o=_mixed(names, [names]): o.index(r[0]))
    return words + sorted(nums, key=num) + says, rows


def _table(c):
    vals, head, rows = cs.matrix_of(c.q)
    vals, rows = _unordered(vals, rows)
    return "table", {"values": vals, "head": head, "rows": [[r] + list(v) for r, v in rows], "legend": c.b.get("legend") or {}}, []


def _number(c):
    import task_pages as tp
    if c.m == "set_value":
        m = cs.SET_VALUE.match(c.q.get("answer") or "")
        if not m:
            c.bad("'set the value' is not written as: value unit ± tolerance, range low to high")
            return "number", {}, []
        f = pf.num
        dec = len(re.split(r"[.,]", m.group(1))[1]) if re.search(r"[.,]", m.group(1)) else 0      # as the value is written; a tolerance is no rounding
        return "number", {"ans": f(m.group(1)), "unit": m.group(2), "tol": f(m.group(3)), "dec": dec, "round": tp.rounding_words(c.q, dec, tp.WORDS["en"]), "neg": f(m.group(4)) < 0, "reads": [], "rows": [],
                          "scale": f(m.group(5)) if f(m.group(4)) == 0 else 0, "fig": c.picture()[0]}, ["%s %s" % (m.group(1), m.group(2))]
    import interact_formats as fm
    d = fm.parse(c.m, c.q)[1]
    if not d:
        return "number", {}, []
    return "number", {"ans": d["value"], "unit": d["unit"], "tol": d["tol"], "dec": d["dec"], "round": tp.rounding_words(c.q, d["dec"], tp.WORDS["en"]), "neg": d["value"] < 0, "reads": d["reads"], "rows": d["rows"],
                      "fig": c.picture()[0]}, ["%g %s" % (d["value"], d["unit"])]


# ------------------------------------------------------------------ the new ways of answering
def _system(c):
    d = c.data
    pics = {k.lower(): v for k, v in (c.b.get("pictures") or {}).items()}
    if d["system"] == "line":
        n = len(d["parts"])
        xs = [120 + (832 - 120) * i / (n - 1) for i in range(n)]
        parts, y = [], 540
        for i, (name, kind) in enumerate(zip(d["parts"], d["kinds"])):
            pid = "p%d" % i
            if i in (0, n - 1):
                parts.append({"id": pid, "t": "tank", "x": xs[i], "y": y, "w": 160 if i == 0 else 172, "h": 330 if i == 0 else 370, "round": 26 if i == 0 else 6,
                              "label": name, "level": .36 if i == 0 else .5, "src": i == 0})
            else:
                parts.append({"id": pid, "t": kind or "valve", "gate": True, "on": True, "x": xs[i], "y": y, "label": name, "words": ["Running", "Stopped"] if kind == "pump" else ["Open", "Shut"]})
        pump = next(p["id"] for p in parts if p["t"] == "pump")
        valves = [p["id"] for p in parts if p["t"] == "valve"]
        links = [["p%d" % i, "p%d" % (i + 1)] for i in range(n - 1)]
        red = d["red"]
        return "system", {"medium": "cargo", "parts": parts, "links": links, "gauge": {"x": 330, "y": 190, "r": 118, "label": "Pressure", "unit": d["bar_unit"], "max": d["scale"], "red": red, "run": d["bar"]},
                          "flow": {"x": 600, "y": 180, "label": "Flow", "unit": d["flow_unit"], "max": d["flow"], "pump": pump, "from": "p0", "sink": "p%d" % (n - 1)},
                          "surge": {"gates": valves, "limit": max(1, d["flow"] * .04), "say": d["never"]}, "goal": dict({pump: False}, **{v: False for v in valves}),
                          "steps": ["Tap a pump or a valve to work it", "Watch the flow and the pressure", "Finish with everything stopped and shut"], "start": "Running at full rate.",
                          "hintOn": pump, "hint": "The pump and the valves can be tapped",
                          "end": {"need": "Stop the pump, shut the valves" if len(valves) > 1 else "Stop the pump, shut the valve", "button": "Check the stop", "head": "Stopped, and nothing broke", "badHead": "The pressure jumped",
                                  "good": "The pump first, then the flow died away, and only then the valves."}}, []
    br, n, board = d["branches"], len(d["branches"]), d["system"] == "board"
    xs = [130 + (810 - 130) * i / (n - 1) for i in range(n)]
    w = min(200, 840 // n - 14)
    word = ("Breaker", ["Closed", "Open"]) if board else ("Port", ["On", "Off"])
    parts = [{"id": "src", "t": "gen", "x": 150, "y": 90, "label": d["source"], "src": True}] if board else []
    if not board:
        p = c.picture(pics.get(d["source"].lower()))[0] if pics.get(d["source"].lower()) else None
        parts = [{"id": "src", "t": "thing", "x": 476, "y": 14, "w": 210, "h": 100, "photo": p["src"] if p else "", "label": d["source"], "src": True}]
    parts.append({"id": "bus", "t": "bus", "x": 476, "y": 252 if board else 226, "w": 820, "label": ""})
    by, order = (252, 342) if board else (226, 322), []
    for i, (x, b) in enumerate(zip(xs, br)):
        parts.append({"id": "g%d" % i, "t": "switch", "gate": True, "on": True, "x": x, "y": by[1], "label": "%s %d" % (word[0], i + 1), "words": word[1]})
        rel = pics.get(b["name"].lower())
        p = c.picture(rel)[0] if rel else None
        if not (p and p.get("src")):
            c.bad("the branch \"%s\" has no photograph - put it in the build sheet: \"pictures\": {\"%s\": \"assets/img/...jpg\"}" % (b["name"], b["name"]))
        t = {"id": "b%d" % i, "t": "thing", "x": x, "y": by[1] + 124, "w": w, "h": int(w * .66), "photo": p["src"] if p and p.get("src") else "", "label": b["name"]}
        if b["vital"]:
            t["vital"] = b["why"]
        if b["fatal"]:
            t["fatal"] = b["why"]
        parts.append(t)
    links = [["src", "bus"] + ([[[150, 252]]] if board else [])]
    for i, x in enumerate(xs):
        links += [["bus", "g%d" % i, [[x, by[0]]]], ["g%d" % i, "b%d" % i]]
    free = [i for i, b in enumerate(br) if not b["vital"] and not b["fatal"]]
    fault = {"among": ["b%d" % i for i in free], "gate": {"b%d" % i: "g%d" % i for i in range(n)}, "order": ["b%d" % i for i in free] + ["b%d" % i for i, b in enumerate(br) if b["fatal"]]}
    out = {"medium": "power" if board else "data", "parts": parts, "links": links, "fault": fault, "hintOn": "g%d" % free[0], "hint": "Each %s can be tapped" % word[0].lower()}
    if board:
        out["gauge"] = {"x": 660, "y": 122, "r": 92, "label": "", "unit": d["unit"], "max": max(5, d["well"] * 1.15), "red": None, "sick": d["sick"], "sickW": "%.*f %s" % (d["decs"][0], d["sick"], d["unit"]),
                        "well": d["well"], "wellW": "%.*f %s" % (d["decs"][1], d["well"], d["unit"])}
        out.update({"steps": ["Tap a breaker to open it", "Watch the meter", "Close every healthy one again"], "start": "The meter shows %s. A healthy board shows %s." % (out["gauge"]["sickW"], out["gauge"]["wellW"]),
                    "end": {"button": "Check my isolation", "head": "Found and isolated", "badHead": "Not isolated", "still": "The fault is still on the board: %.", "good": "The fault was on: %. Everything else is running."}})
    else:
        fault["spread"] = int(d["spread"])
        out.update({"lost": "lost its connection", "steps": ["Find the infected device", "Tap its port to cut it off", "Leave everything healthy connected"], "start": "Tap a port to switch it off or on.",
                    "end": {"button": "Check the network", "head": "Contained", "badHead": "It got further", "still": "Still infected and still connected: %. It went on spreading.", "good": "You cut off: %. Everything else kept working."}})
    return "system", out, []


def device(c):
    """the instrument the build sheet names (knowledge/instruments.json): its photograph, shipped into the module, and its display"""
    name = (c.b.get("instrument") or "").strip()
    if not name:
        return None
    lib = json.load(open(INSTRUMENTS, encoding="utf-8"))["instruments"]
    x = lib.get(name)
    if not x:
        c.bad("there is no instrument %r - one of: %s" % (name, ", ".join(sorted(lib))))
        return None
    src, dst = os.path.join(INSTRUMENT_DIR, x["photo"]["file"]), os.path.join(c.mdir, "assets", "img", x["photo"]["file"])
    if not os.path.isfile(dst) or open(dst, "rb").read() != open(src, "rb").read():
        import shutil
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src, dst)
        cm_meta(os.path.dirname(dst), x["photo"])
    return dict(x, src="../assets/img/" + x["photo"]["file"])


def cm_meta(folder, photo):
    """the shipped instrument photograph's own record beside the module's others"""
    p = os.path.join(folder, "_photo_meta.json")
    try:
        d = json.load(open(p, encoding="utf-8")) if os.path.isfile(p) else {}
    except ValueError:
        return
    if isinstance(d, dict) and photo["file"] not in d:
        d[photo["file"]] = {k: photo[k] for k in ("description", "source", "author", "licence") if photo.get(k)}
        json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def _instrument(c):
    d, dev = c.data, device(c)
    rounds = [{"place": p["place"], "ask": "The display reads in %s." % d["unit"] if d["unit"] else "", "gen": p["gen"], "bands": p["bands"]} for p in d["places"]]
    out = {"unit": d["unit"], "dec": d["dec"], "tol": 0 if not d["dec"] else 10 ** -d["dec"] / 2, "settle": 1.1, "askDo": "What does it tell you?", "rounds": rounds,
           "steps": ["Wait until the number stands still", "Decide what the reading means", "Go on to the next place"]}
    if dev:
        out.update({"photo": {"src": dev["src"], "w": dev["photo"]["w"], "h": dev["photo"]["h"], "fit": dev.get("fit")}, "lcd": dev["display"], "ground": dev.get("ground") or "#fff"})
    return "instrument", out, []


def _probe(c):
    d = c.data
    col = {"flame": ["#8FC2FF", "#FF8A1F", "#A2B7CF"], "crack": ["#FF8C82", "#E9A51E", "#4FD6A0"]}
    scene = (c.b.get("scene") or "").strip()
    if scene and scene not in col:
        c.bad("\"scene\": %r - find_the_limit is played on \"flame\", \"crack\" or, with none, a plain test bench" % scene)
    cols = col.get(scene) or ["#8FC2FF", "#E9A51E", "#4FD6A0", "#A2B7CF"]
    z = [{"to": (d["edges"][i] + (1e-6 if i else 0)) if i < len(d["edges"]) else 1e9, "name": n, "col": cols[i % len(cols)], "say": r} for i, (n, r) in enumerate(zip(d["names"], d["results"]))]
    if scene == "flame":
        z[len(z) // 2]["hot"] = True
    span = d["max"] - d["min"]
    tick = next((t for t in (.1, .2, .5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000) if span / t <= 12), span / 10)
    unit = d["unit"].split()[0] if d["unit"].startswith("%") else d["unit"]
    mid = round((d["min"] + span * .42) / d["step"]) * d["step"]
    return "probe", {"skin": scene if scene in col else "bench", "caption": c.b.get("caption") or d["unit"], "testWord": d["word"], "tests": d["tests"],
                     "v": {"unit": unit, "min": d["min"], "max": d["max"], "step": d["step"], "start": round(mid, 3), "tick": tick}, "zones": z,
                     "marks": [{"id": "m%d" % i, "label": f["name"] + " is here", "short": f["name"], "ans": f["ans"], "tol": d["step"] if d["step"] < 1 else 0} for i, f in enumerate(d["find"])],
                     "steps": ["Set a value and test it", "Close in on the edge%s, then mark %s" % (("s", "them") if len(d["find"]) > 1 else ("", "it")), "Check it"],
                     "start": "You have %d tests. Use them close to where the result changes." % d["tests"]}, []


def _predict(c):
    d = c.data
    xs = [p[0] for p in d["curve"]]
    pad, span = (xs[-1] - xs[0]) * .06, d["hi"] - d["lo"]
    tick = next(t for t in (.1, .2, .5, 1, 2, 3, 5, 10, 20, 25, 50, 100, 200, 500, 1000, 1e9) if span / t <= 8)
    return "predict", {"x": {"label": d["x"], "min": xs[0] - pad, "max": xs[-1] + pad}, "y": {"label": d["y"], "min": d["lo"], "max": d["hi"], "tick": tick, "dec": d["dec"]},
                       "at": d["ask"], "given": d["given"], "givenWord": "given", "real": d["curve"], "tol": span * .11, "start": "Nobody marks a wrong guess. Commit to one.", "run": "Show the real curve"}, []


def _form(c):
    d = c.data
    pic = c.picture()[0]
    rows = [dict(r, id="r%d" % i, limit=r["limit"]) for i, r in enumerate(d["rows"])]
    return "form", {"photo": pic if pic and pic.get("src") else {}, "paper": {"title": e(d["title"]), "ref": e(d["ref"]), "word": (d["title"].split() or ["form"])[-1].lower(), "cols": ["What, and its limit", "Reading", "Within the limit?"]},
                    "rows": rows, "decide": {"ask": d["decide"]}, "steps": ["Copy each reading and judge it", "Decide the last line", "Sign"], "start": "Tap a reading box, then type."}, []


def _radio(c):
    d = c.data
    turns = []
    for t in d["turns"]:
        sl = []
        for s in t["slots"]:
            right = [o for o in s["opts"] if o["ok"]]
            rest = [o for o in s["opts"] if not o["ok"]]
            sl.append({"label": s["label"], "opts": [o["w"] for o in right + rest], "bad": [o["bad"] for o in right + rest]})
        turns.append({"who": t["who"], "says": t["says"], "slots": sl, "reply": t["reply"]})
    return "radio", {"me": "You, " + d["me"], "turns": turns, "photo": c.ground()}, []


def _tanktest(c):
    d, dev = c.data, device(c)
    L = d["limits"]
    out = {"lag": [4, 5.5, 7], "cases": d["cases"], "rule": {"title": "This permit allows entry at", "lines": ["Oxygen: %g to %g %%" % (L[0], L[1]), "Flammable gas: %g %% LEL or less" % L[3], "at every level"]}}
    if dev:
        out["photo"], out["lcd"] = {"src": dev["src"], "w": dev["photo"]["w"], "h": dev["photo"]["h"]}, dev["display"]
    return "tanktest", out, []


def _radar(c):
    return "radar", {"names": c.data["names"], "land": "M24 354A330 330 0 0 1 190 67L215 130L170 190L120 200L90 280L60 354Z"}, []


def _inbox(c):
    ms = [dict(m, body="<p>%s</p>" % e(m["body"]), addr=e(m["addr"]), url=e(m["url"]), why=e(m["why"]), subject=e(m["subject"]), **{"from": e(m["from"])}) for m in c.data["mails"]]
    return "inbox", {"mails": ms}, []


def _plan(c):
    d = c.data
    ids = {j["w"]: "j%d" % i for i, j in enumerate(d["jobs"])}
    jobs = [{"id": ids[j["w"]], "w": j["w"], "s": j["w"], "len": j["len"], "at": j["at"], "after": [ids[x] for x in j["after"] if x in ids], "crane": j["crane"]} for j in d["jobs"]]
    return "plan", {"due": d["due"], "cost": d["cost"], "money": d["money"], "crane": d["crane"], "days": max([d["due"] + 2] + [j["at"] + j["len"] - 1 for j in jobs]), "jobs": jobs,
                    "best": dict(zip([j["id"] for j in jobs], d["best"] or [])), "hint": max(range(len(jobs)), key=lambda i: jobs[i]["at"] if len(jobs) - 1 != i else 0), "start": "Every day after day %d is paid extra." % d["due"]}, []


def _probes(c):
    dev = device(c)
    out = {"note": e(c.data["note"]), "volts": c.data["volts"], "start": "Between two healthy phases you should read %g V." % c.data["volts"]}
    if dev:
        out["photo"], out["lcd"] = {"src": dev["src"], "w": dev["photo"]["w"], "h": dev["photo"]["h"]}, dev["display"]
    return "probes", out, []


# words inside an engine's data that are shown as HTML by the engine
def clean(x):
    if isinstance(x, str):
        return x
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items()}
    return [clean(v) for v in x] if isinstance(x, list) else x


def right_words(q, right):
    """the right answer in words, for the class debrief"""
    import answer_key
    try:
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", "; ".join(right))) if right else re.sub(r"<[^>]+>", " ", " ".join(answer_key.right_of(q)))[:600]
    except AttributeError:
        return "; ".join(right)


def section(n, q, b, mdir, figdir, figs, probs):
    """the <section> of one played question"""
    c = Ctx(n, q, b, mdir, figdir, figs, probs)
    m = c.m
    if m not in ENGINE:
        c.bad("no engine plays %r" % m)
        return ""
    items, marked = cs.answer_items(q) if m not in pf.TYPES else ([], [])
    if m in pf.TYPES:
        found, c.data, right0, _, items = pf.parse(m, q)
        if found:
            probs += ["%s: %s" % (q.get("set") or "", x) for x in found if x not in probs]
            return ""
    else:
        right0 = cs.read_answer(q)[1]
    engine, data, right = globals()["_" + ENGINE[m]](c)
    job = re.sub(r"\s+", " ", str(q.get("question") or "")).strip()
    # an older question often opens with its situation: "You are on watch at the manifold. Decide at each step."
    sit = str(q.get("situation") or "").strip()
    if not sit:
        parts = re.split(r"(?<=[.!])\s+", job)
        if len(parts) > 1 and len(parts[-1]) > 8:
            sit, job = " ".join(parts[:-1]), parts[-1]
    if pf.OLD_GESTURE.search(str(q.get("question") or "")):
        c.bad(pf.OLD_SAY % pf.OLD_GESTURE.search(q["question"]).group(0))
    if len(job) > 150:
        cm.note_once("Note: %s - the job in \"question\" has %d characters; one short sentence that starts with a verb reads at a glance (references/play.md)" % (q["id"], len(job)))
    task = {"engine": engine, "situation": e(sit), "job": e(job), "why": e(q.get("feedback")), "brief": e(q.get("brief") or ""), "right": "; ".join(right or right0)[:600], "data": clean(data)}
    # the question's words with their keys, hidden: check_script_match.py reads the approved words and the right ones here
    li = lambda field, w, ok: '<li data-script-field="%s" data-key="%s">%s</li>' % (field, cs.gb_key(q["id"], w, 1 if ok else 0), e(w))
    letters = cs.correct_letters(q)
    words = [li("answer", w, w in marked) for w in items if w] + \
            [li("opt." + L, str(o), L in letters) for L, o in zip(cs.letters(len(q.get("options") or [])), q.get("options") or [])]
    says = [str(v) for v in (q.get("says") or {}).values()]
    out = ['  <section class="scr" data-script="%s" data-mech="%s" data-lab-type="play" data-engine="%s">' % (a(q["id"]), a(m), engine),
           '    <h1 class="q"><span class="num">%d</span><span class="stem" data-script-field="question">%s</span></h1>' % (n, e(q.get("question"))),
           '    <div class="lab" data-lab="play" data-play="%s"></div>' % pack(task)]
    if engine in SCENES and not data.get("photo") and not data.get("fx"):
        cm.note_once("Note: %s - a real photograph of the place under the words makes the scene: \"photo\": \"assets/img/<file>\" in the build sheet (a drawing is not shown there)" % q["id"])
    out += ["    " + x for x in c.nodes]
    out.append('    <ul class="pl-words" hidden>%s%s%s%s</ul>' % (
        "".join('<li data-pick="%s" data-key="%s"></li>' % (a(w), k) for w, k in c.picks),
        '<li data-script-field="situation">%s</li>' % e(q["situation"]) if q.get("situation") else "",
        "".join(words),
        "".join('<li data-script-field="says">%s</li>' % e(x) for x in says)))
    import task_pages as tp
    out += [tp.q_why(q), "  </section>"]
    if data.get("photo") or data.get("fig"):
        figs["_pic_play"] = True
    elif m in cs.MEDIA.get("wants_picture", ()):
        cm.note_once("Note: %s (%s) has no picture" % (q["id"], m))
    return "\n".join(out)
