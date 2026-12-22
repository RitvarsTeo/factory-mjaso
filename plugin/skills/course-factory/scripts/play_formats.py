# -*- coding: utf-8 -*-
"""play_formats - how the played ways of answering are written, read into the data their engine plays.

    import play_formats as pf
    probs, data, right, wrong, items = pf.parse(mechanic, question)

The format of each is course-task-ux/references/play.md. A problem names the question and the line, so a writer mends it
without opening anything else. `right` is what a trainee must have been taught, `items` every word the page shows.
EXAMPLES holds one complete question of each (play_tasks.py example)."""
from __future__ import annotations

import re

UNIVERSAL = ("operate_system", "read_meter", "find_the_limit", "predict_curve", "fill_form", "radio_call")
COURSE_MADE = ("tank_test", "radar_traffic", "clear_inbox", "dock_plan", "open_phase")
TYPES = UNIVERSAL + COURSE_MADE
USES = {m: {"answer"} for m in TYPES}
# words that send the hand the old way: in a played set nothing is dragged or flicked, the cell comes before its value, and a
# timeline is a replay to stop, not events to order
OLD_GESTURE = re.compile(r"\bdrag (?:(?:the|each|every|all) )?(?:label|card|box|name|item|word|step|part|them|it)\w*|\b(?:flick|swipe) (?:the|each|every|a)\b|tap a value, then the cell|put the events in (?:the )?order", re.I)
OLD_SAY = "the question says \"%s\", and the played page asks for something else - write the job itself (\"Show each part of the loading line\", \"Stop the replay when you would step in\"); the page says how"

NUM = r"[-−]?\d+(?:[.,]\d+)?"
RANGE = re.compile(r"^(%s)\s*(?:-|–|to)\s*(%s)$|^(%s)$" % (NUM, NUM, NUM))


def num(s):
    return float(str(s).replace("−", "-").replace(",", "."))


def dec(s):
    m = re.search(r"[.,](\d+)", str(s))
    return len(m.group(1)) if m else 0


def lines_of(text):
    return [x.strip() for x in str(text or "").replace("\r", "").split("\n") if x.strip()]


def starred(s):
    return s.strip().endswith("*")


def unstar(s):
    return re.sub(r"\s*\*$", "", s.strip())


def span(s):
    """'3-9' -> [3, 9, decimals]; '20.9' -> [20.9, 20.9, 1]; None when it is neither"""
    m = RANGE.match(str(s).strip())
    if not m:
        return None
    a, b = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(3))
    return [num(a), num(b), max(dec(a), dec(b))]


class Read:
    """the lines of one answer as `key: value`, each taken once; what is left over is named as a problem"""

    def __init__(self, sid, text):
        self.sid, self.probs, self.rows = sid, [], []
        for ln in lines_of(text):
            m = re.match(r"^([^:|]{1,60}?):\s*(.*)$", ln)
            self.rows.append([m.group(1).strip() if m else "", m.group(2).strip() if m else ln, ln, False])

    def bad(self, words):
        self.probs.append("%s: %s" % (self.sid, words))

    def one(self, key, need=True, what=""):
        for r in self.rows:
            if not r[3] and r[0].lower() == key:
                r[3] = True
                return r[1]
        if need:
            self.bad("needs a line `%s: %s`" % (key, what))
        return ""

    def all(self, key):
        out = []
        for r in self.rows:
            if not r[3] and r[0].lower() == key:
                r[3] = True
                out.append(r[1])
        return out

    def rest(self):
        out = [r for r in self.rows if not r[3]]
        for r in out:
            r[3] = True
        return out

    def end(self):
        for r in self.rest():
            self.bad("does not know the line \"%s\"" % r[2][:80])


def two(s, sep="=>"):
    a, _, b = s.partition(sep)
    return a.strip(), b.strip()


def value(s):
    """'600 m³/h' -> (600.0, 'm³/h', decimals)"""
    m = re.match(r"^(%s)\s*(.*)$" % NUM, s.strip())
    return (num(m.group(1)), m.group(2).strip(), dec(m.group(1))) if m else (None, "", 0)


KINDS = (("pump", ("pump", "compressor", "fan", "blower")), ("valve", ("valve", "esd", "damper", "cock", "blind")),
         ("switch", ("breaker", "switch", "contactor", "isolator")), ("tank", ("tank", "sump", "drum", "bottle", "vessel", "engine", "boiler")))
OFF = ("stopped", "stop", "shut", "closed", "off", "open circuit")


def part_kind(name):
    low = name.lower()
    return next((k for k, w in KINDS if any(x in low for x in w)), "")


def _operate_system(r, q):
    kind = r.one("system", what="line, board or network").lower()
    if kind == "line":
        parts = [p.strip() for p in r.one("parts", what="Ship tank > Cargo pump > Manifold valve > Shore tank").split(">") if p.strip()]
        flow, funit, _ = value(r.one("flow", what="600 m³/h"))
        pr = r.one("pressure", what="6 bar, red from 10, scale 16")
        m = re.match(r"^(%s)\s*([^,]+),\s*red from\s*(%s),\s*scale\s*(%s)$" % (NUM, NUM, NUM), pr)
        if pr and not m:
            r.bad("writes the pressure as `6 bar, red from 10, scale 16`")
        end, never = r.one("end", what="Cargo pump stopped; Manifold valve shut"), r.one("never", what="what goes wrong when a valve shuts on moving liquid")
        kinds = [part_kind(p) for p in parts]
        if len(parts) < 4 or len(parts) > 6 or kinds.count("pump") != 1 or "valve" not in kinds:
            r.bad("a line has four to six parts: a tank, one pump, one to three valves, and where it goes")
        for p, k in zip(parts[1:-1], kinds[1:-1]):
            if k not in ("pump", "valve"):
                r.bad("\"%s\" is neither a pump nor a valve by its name - say which it is (\"%s valve\")" % (p, p))
        goal = {}
        for x in [x.strip() for x in end.split(";") if x.strip()]:
            p = next((p for p in sorted(parts, key=len, reverse=True) if x.lower().startswith(p.lower())), None)
            if not p:
                r.bad("the end \"%s\" starts with none of the parts" % x)
                continue
            goal[p] = x[len(p):].strip().lower() not in OFF
        if goal and not (len(goal) == sum(k in ("pump", "valve") for k in kinds[1:-1]) and not any(goal.values())):
            r.bad("the end says for every pump and valve that it is stopped or shut")
        d = {"system": "line", "parts": parts, "kinds": kinds, "flow": flow or 0, "flow_unit": funit, "never": never,
             "bar": num(m.group(1)) if m else 6, "bar_unit": m.group(2).strip() if m else "bar", "red": num(m.group(3)) if m else 10, "scale": num(m.group(4)) if m else 16}
        return d, [end, never], [], parts + [never]
    if kind not in ("board", "network"):
        r.bad("the system is a line, a board or a network, not %r" % kind)
        return {}, [], [], []
    src, br = r.one("source", what="what feeds the branches"), []
    for b in r.all("branch"):
        head, why = two(b)
        name, _, how = head.partition(",")
        how = how.strip().lower()
        if how and how not in ("must stay on", "never reached"):
            r.bad("a branch is `Name`, `Name, must stay on => what is lost` or `Name, never reached => what is lost`, not \"%s\"" % b[:60])
        if how and not why:
            r.bad("the branch \"%s\" says what is lost: `%s => ...`" % (name.strip(), head))
        br.append({"name": name.strip(), "vital": how == "must stay on", "fatal": how == "never reached", "why": why})
    free = [b for b in br if not b["vital"] and not b["fatal"]]
    if not 3 <= len(br) <= 5 or not any(b["vital"] for b in br) or len(free) < 2:
        r.bad("a %s has three to five branches: at least one that must stay on and two that may be at fault" % kind)
    d = {"system": kind, "source": src, "branches": br}
    if kind == "board":
        f = r.one("fault", what="0.02 MΩ, healthy 4.4 MΩ")
        m = re.match(r"^(%s)\s*([^,]+),\s*healthy\s*(%s)" % (NUM, NUM), f)
        if f and not m:
            r.bad("writes the fault as `0.02 MΩ, healthy 4.4 MΩ`")
        d.update({"sick": num(m.group(1)) if m else 0, "well": num(m.group(3)) if m else 5, "unit": m.group(2).strip() if m else "", "decs": [dec(m.group(1)), dec(m.group(3))] if m else [1, 1]})
    else:
        d["spread"] = value(r.one("spread", what="16 s"))[0] or 16
    return d, [b["name"] for b in br if b["vital"]], [], [src] + [x for b in br for x in (b["name"], b["why"]) if x]


BAND = re.compile(r"^(?:to\s+(%s)|(above))$" % NUM, re.I)


def _read_meter(r, q):
    unit, places, bands, cur = r.one("unit", what="% LEL"), [], [], None
    for key, val, ln, _ in r.rest():
        m = BAND.match(key)
        if m:
            act, why = two(val)
            if not why:
                r.bad("\"%s\" says why: `%s: %s => ...`" % (ln[:50], key, act))
            b = {"to": num(m.group(1)) if m.group(1) else 1e9, "act": act, "why": why}
            # bands straight after a place are that place's own; those after the last place are for every place without its own
            (cur["bands"] if cur is not None and cur.get("own") else bands).append(b)
            continue
        own = False
        if val.endswith("="):
            val, own = val[:-1].strip(), True
        s = span(val)
        if not key or not s:
            r.bad("a place is `Where: lowest-highest`, not \"%s\"" % ln[:60])
            continue
        cur = {"place": key, "gen": s[:2], "dec": s[2], "bands": [], "own": own}
        places.append(cur)
    for p in places:
        p["bands"] = p["bands"] or bands
        b = p["bands"]
        if len(b) < 2 or b[-1]["to"] < 1e9:
            r.bad("%s: what a reading means is at least one `to N: action => why` and one `above: action => why`" % p["place"])
        elif [x["to"] for x in b] != sorted(x["to"] for x in b):
            r.bad("%s: the limits go up from line to line" % p["place"])
        elif next(i for i, x in enumerate(b) if p["gen"][0] <= x["to"]) != next(i for i, x in enumerate(b) if p["gen"][1] <= x["to"]):
            r.bad("%s: %g-%g crosses a limit - keep the readings of one place on one side of it" % (p["place"], *p["gen"]))
    if len(places) < 2 or len(places) > 4:
        r.bad("reads the instrument at two to four places")
    acts = [x for p in places for x in p["bands"]]
    return {"unit": unit, "places": places, "dec": max([p["dec"] for p in places] or [0])}, sorted({x["why"] for x in acts}), [], \
        [unit] + [p["place"] for p in places] + list(dict.fromkeys(y for x in acts for y in (x["act"], x["why"]) if y))


def _find_the_limit(r, q):
    t = r.one("test", what="Spark, 9 tries")
    word, _, n = t.partition(",")
    n = value(n.strip())[0] or 8
    sc = r.one("scale", what="0-14 % propane, step 0.5")
    m = re.match(r"^(%s)\s*[-–]\s*(%s)\s*(.*?),\s*step\s*(%s)$" % (NUM, NUM, NUM), sc)
    if sc and not m:
        r.bad("writes the scale as `0-14 % propane, step 0.5`")
    lo, hi, unit, step = (num(m.group(1)), num(m.group(2)), m.group(3).strip(), num(m.group(4))) if m else (0, 10, "", 1)
    z = [x.strip() for x in r.one("zones", what="Too lean | 2 | It burns | 9.5 | Too rich").split("|")]
    res = [x.strip() for x in r.one("results", what="what one test shows in each zone, in the same order").split("|")]
    names, edges = z[0::2], z[1::2]
    try:
        edges = [num(x) for x in edges]
    except ValueError:
        r.bad("the zones go name | limit | name | limit | name")
        edges = []
    if len(names) != len(edges) + 1 or not 2 <= len(names) <= 4 or edges != sorted(edges):
        r.bad("the zones go name | limit | name, with the limits going up")
    if len(res) != len(names):
        r.bad("has %d zones and %d results" % (len(names), len(res)))
    find = []
    for x in [x for x in r.one("find", what="Lower limit = 2; Upper limit = 9.5").split(";") if x.strip()]:
        a, b = two(x, "=")
        if not b or value(b)[0] is None:
            r.bad("finds a limit as `Lower limit = 2`")
        elif value(b)[0] not in edges and not any(abs(value(b)[0] - e) <= step for e in edges):
            r.bad("\"%s\" is not at an edge of the zones" % x.strip())
        else:
            find.append({"name": a, "ans": value(b)[0]})
    if not 1 <= len(find) <= 2:
        r.bad("asks for one or two limits")
    d = {"word": word.strip() or "Test", "tests": int(n), "min": lo, "max": hi, "unit": unit, "step": step, "names": names, "edges": edges, "results": res, "find": find}
    return d, ["%s %g %s" % (f["name"], f["ans"], unit) for f in find], [], [word.strip()] + names + res + [f["name"] for f in find]


def _predict_curve(r, q):
    x = r.one("x", what="Temperature of the propane, °C")
    y = r.one("y", what="Pressure, bar, 0-18")
    m = re.match(r"^(.*),\s*(%s)\s*[-–]\s*(%s)$" % (NUM, NUM), y)
    if y and not m:
        r.bad("the y line ends with its scale: `Pressure, bar, 0-18`")
    pts = []
    for p in [p for p in r.one("curve", what="-42=1.0; 0=4.7; 40=13.7").split(";") if p.strip()]:
        a, b = two(p, "=")
        try:
            pts.append([num(a), num(b)])
        except ValueError:
            r.bad("\"%s\" is not a point `x=y`" % p.strip())
    ps = lambda k, need: [num(v) for v in r.one(k, need, "0; 20; 40").split(";") if re.match("^%s$" % NUM, v.strip())]
    ask, given = ps("ask", True), ps("given", False)
    xs = [p[0] for p in pts]
    if len(pts) < 3 or xs != sorted(set(xs)):
        r.bad("the curve is at least three points `x=y`, with x going up")
    if not 3 <= len(ask) <= 5:
        r.bad("asks for three to five points")
    if xs and any(not xs[0] <= a <= xs[-1] for a in ask + given):
        r.bad("asks only inside the curve (%g to %g)" % (xs[0], xs[-1]))
    lo, hi = (num(m.group(2)), num(m.group(3))) if m else (0, 10)
    if m and any(not lo <= p[1] <= hi for p in pts):
        r.bad("the curve leaves the scale %g-%g" % (lo, hi))
    d = {"x": x, "y": m.group(1).strip() if m else y, "lo": lo, "hi": hi, "curve": pts, "ask": ask, "given": given, "dec": 1 if hi - lo <= 20 else 0}
    return d, [], [], [x, d["y"]]


def _fill_form(r, q):
    title, _, ref = r.one("form", what="Enclosed space entry permit | Part 3: atmosphere").partition("|")
    ask, rows = r.one("decide", what="May entry go ahead?"), []
    for key, val, ln, _ in r.rest():
        c = [x.strip() for x in ln.split("|")]
        m = re.match(r"^(.*?)(?:\s*\(([^)]+)\))?$", c[0])
        lim = re.match(r"^(%s)\s*[-–]\s*(%s)\s*(.*)$" % (NUM, NUM), c[1]) if len(c) == 3 else None
        gens = [span(x) for x in c[2].split(";")] if len(c) == 3 else []
        if not lim or not gens or not all(gens):
            r.bad("a row is `Oxygen (O₂) | 20.8-21.0 %% | 20.9; 18.9-20.2` (name | limit | readings), not \"%s\"" % ln[:70])
            continue
        a, b = num(lim.group(1)), num(lim.group(2))
        for g in gens:
            if (a <= g[0] <= b) != (a <= g[1] <= b):
                r.bad("%s: the readings %g-%g cross the limit - keep each range on one side" % (c[0], g[0], g[1]))
        if not any(a <= g[0] <= b for g in gens):
            r.bad("%s: at least one of its readings is within the limit" % c[0])
        rows.append({"name": m.group(1).strip(), "short": m.group(2) or m.group(1).strip(), "limit": c[1], "ok": [a, b], "unit": lim.group(3).strip(),
                     "gen": [g[:2] for g in gens], "dec": max(g[2] for g in gens)})
    if not 2 <= len(rows) <= 4:
        r.bad("a form has two to four rows")
    if rows and not any(len(x["gen"]) > 1 for x in rows):
        r.bad("at least one row can also fail, or the decision is always yes")
    return {"title": title.strip(), "ref": ref.strip(), "decide": ask, "rows": rows}, ["%s %s" % (x["name"], x["limit"]) for x in rows], [], \
        [title.strip(), ref.strip(), ask] + [y for x in rows for y in (x["name"], x["limit"])]


def _radio_call(r, q):
    me, turns, cur, items, right = r.one("me", what="Harbour VTS"), [], None, [], []
    for key, val, ln, _ in r.rest():
        if ln.startswith(">"):
            who, _, says = ln[1:].partition(":")
            cur = {"who": who.strip(), "says": says.strip(), "slots": [], "reply": ""}
            turns.append(cur)
            items += [who.strip(), says.strip()]
        elif ln.startswith("<") and cur:
            cur["reply"] = ln[1:].strip()
            items.append(cur["reply"])
        elif cur and key:
            opts = []
            for o in val.split("|"):
                w, bad = two(o)
                opts.append({"w": unstar(w), "ok": starred(w), "bad": bad})
            if sum(o["ok"] for o in opts) != 1 or len(opts) < 2:
                r.bad("\"%s\" offers two or three choices, exactly one marked *" % key)
            for o in opts:
                if not o["ok"] and not o["bad"]:
                    r.bad("\"%s\": the choice \"%s\" says what it causes: `%s => ...`" % (key, o["w"][:40], o["w"][:40]))
            cur["slots"].append({"label": key, "opts": opts})
            items += [key] + [y for o in opts for y in (o["w"], o["bad"]) if y]
            right += [o["w"] for o in opts if o["ok"]]
        else:
            r.bad("starts a call with `> Station: what it says`, not \"%s\"" % ln[:60])
    if not 1 <= len(turns) <= 4:
        r.bad("has one to four calls")
    for t in turns:
        if not t["reply"] or not t["slots"]:
            r.bad("the call of %s needs its parts and the reply `< ...`" % (t["who"] or "?"))
    return {"me": me, "turns": turns}, right, [], [me] + items


def _tank_test(r, q):
    lim = r.one("limits", what="O₂ 20.8-21.0; LEL 0-1")
    m = re.match(r"^\S+\s+(%s)\s*[-–]\s*(%s)\s*;\s*\S+\s+(%s)\s*[-–]\s*(%s)$" % (NUM, NUM, NUM, NUM), lim)
    if lim and not m:
        r.bad("writes the limits as `O₂ 20.8-21.0; LEL 0-1`")
    L, cases = [num(g) for g in m.groups()] if m else [20.8, 21, 0, 1], []
    for key, val, ln, _ in r.rest():
        head, say = two(ln)
        c = [x.strip() for x in head.split("|")]
        lv = [[span(v) for v in x.split(",")] for x in c[1:]]
        if c[0].lower() not in ("safe", "unsafe") or len(lv) != 3 or any(len(v) != 2 or not all(v) for v in lv) or not say:
            r.bad("a case is `unsafe | 20.9, 0 | 20.8, 1 | 19.2-19.8, 24-41 => what was in the tank` (top, middle, bottom: oxygen, LEL)")
            continue
        fit = all(L[0] <= o[0] and o[1] <= L[1] and L[2] <= g[0] and g[1] <= L[3] for o, g in lv)
        if fit != (c[0].lower() == "safe"):
            r.bad("the case \"%s\" is called %s, but its readings are %s the limits" % (say[:40], c[0].lower(), "within" if fit else "outside"))
        cases.append({"safe": fit, "o2": [v[0][:2] for v in lv], "lel": [v[1][:2] for v in lv], "say": say})
    if not any(c["safe"] for c in cases) or all(c["safe"] for c in cases):
        r.bad("needs at least one safe and one unsafe case")
    return {"limits": L, "cases": cases}, [lim], [], [c["say"] for c in cases]


def _radar_traffic(r, q):
    names = [x.strip() for x in r.one("ships", what="BALTIC STAR; NORD WIND; ...").split(";") if x.strip()]
    if len(set(names)) < 5:
        r.bad("names at least five different ships")
    return {"names": names}, [], [], names


def _clear_inbox(r, q):
    mails, cur, items = [], None, []
    for key, val, ln, _ in r.rest():
        c = [x.strip() for x in ln.split("|")]
        if len(c) == 3 and key.lower() not in ("body", "link"):
            cur = {"from": c[0], "addr": c[1], "subject": c[2], "body": "", "link": "", "url": "", "bad": None, "why": ""}
            mails.append(cur)
        elif cur and key.lower() == "body":
            cur["body"] = val
        elif cur and key.lower() == "link":
            cur["link"], cur["url"] = two(val, "->")
        elif cur and re.match(r"^(real|false)\s*=>", ln):
            cur["bad"], cur["why"] = ln.startswith("false"), two(ln)[1]
        else:
            r.bad("a message is `from | address | subject`, then body:, link: and `real => why` or `false => why`, not \"%s\"" % ln[:60])
    for m in mails:
        if m["bad"] is None or not m["why"] or not m["body"]:
            r.bad("the message from %s needs its body and `real => why` or `false => why`" % m["from"])
        items += [m[k] for k in ("from", "addr", "subject", "body", "link", "url", "why") if m[k]]
    if not 4 <= len(mails) <= 5 or len({m["bad"] for m in mails}) != 2:
        r.bad("has four or five messages, both real and false ones")
    return {"mails": mails}, [m["why"] for m in mails], [], items


def _dock_plan(r, q):
    due = value(r.one("due", what="10"))[0]
    cost, money, _ = value(r.one("late", what="38000 euro"))
    crane, jobs = r.one("crane", what="one job at a time"), []
    for key, val, ln, _ in r.rest():
        c = [x.strip() for x in ln.split("|")]
        if len(c) != 5 or not c[1].isdigit() or not c[4].isdigit():
            r.bad("a job is `Steel repair | 4 | Dock and wash | crane | 5` (job | days | after | crane or - | first plan's day), not \"%s\"" % ln[:60])
            continue
        jobs.append({"w": c[0], "len": int(c[1]), "after": [x.strip() for x in c[2].split(",") if x.strip() not in ("", "-")], "crane": c[3].lower() not in ("", "-", "no"), "at": int(c[4])})
    names = [j["w"] for j in jobs]
    for j in jobs:
        for a in j["after"]:
            if a not in names:
                r.bad("\"%s\" comes after \"%s\", which is not a job here" % (j["w"], a))
    best = None
    if jobs and due and not r.probs:
        best = plan_that_fits(jobs, int(due))
        if not best:
            r.bad("no order of these jobs fits into %d days" % due)
        if max(j["at"] + j["len"] - 1 for j in jobs) <= due:
            r.bad("the first plan is already in time - there is nothing to rescue")
    if not 4 <= len(jobs) <= 6:
        r.bad("has four to six jobs")
    return {"due": int(due or 0), "cost": cost or 0, "money": money, "crane": crane, "jobs": jobs, "best": best}, [], [], [crane] + names


def plan_that_fits(jobs, due):
    """the first day of each job in a plan that keeps the order, one crane and the due day - or None"""
    order, done = [], set()
    while len(order) < len(jobs):
        nxt = [i for i, j in enumerate(jobs) if i not in done and all(any(jobs[k]["w"] == a for k in done) for a in j["after"])]
        if not nxt:
            return None
        order += nxt
        done.update(nxt)
    at = {}

    def fit(n):
        if n == len(order):
            return True
        j = jobs[order[n]]
        first = max([at[k] + jobs[k]["len"] for k in at if jobs[k]["w"] in j["after"]] or [1])
        for d in range(first, due - j["len"] + 2):
            if j["crane"] and any(jobs[k]["crane"] and d < at[k] + jobs[k]["len"] and at[k] < d + j["len"] for k in at):
                continue
            at[order[n]] = d
            if fit(n + 1):
                return True
            del at[order[n]]
        return False
    return [at[i] for i in range(len(jobs))] if fit(0) else None


def _open_phase(r, q):
    note, volts = r.one("note", what="what to wear and how the meter is set"), value(r.one("volts", what="400"))[0]
    return {"note": note, "volts": volts or 400}, [], [], [note]


def parse(m, q):
    f = globals().get("_" + m) if m in TYPES else None
    if not f:
        return ["%s: unknown way of answering %r" % (q.get("id"), m)], {}, [], [], []
    r = Read(q.get("id"), q.get("answer"))
    try:
        d, right, wrong, items = f(r, q)
    except (ValueError, IndexError, StopIteration) as x:
        return r.probs + ["%s: %s cannot be read - %s" % (q.get("id"), m, x)], {}, [], [], []
    r.end()
    return r.probs, d, [x for x in right if x], wrong, [x for x in items if x]


def shown(m, q):
    """the words and numbers a played question shows before the trainee answers: never a limit to find, a verdict, what a choice
    leads to or why - what a cold reader may see"""
    d = parse(m, q)[1]
    if not d:
        return []
    g = lambda x: "%g" % x
    if m == "operate_system":
        if d["system"] == "line":
            return ["The line: " + " > ".join(d["parts"]), "Flow: %s %s" % (g(d["flow"]), d["flow_unit"]),
                    "Pressure: %s %s, red from %s" % (g(d["bar"]), d["bar_unit"], g(d["red"]))]
        out = ["%s feeds: %s" % (d["source"], "; ".join(b["name"] for b in d["branches"]))]
        return out + (["The meter shows %s %s. A healthy board shows %s %s" % (g(d["sick"]), d["unit"], g(d["well"]), d["unit"])] if d["system"] == "board" else [])
    if m == "read_meter":
        return ["%s: the display settles %s %s. Choose: %s" % (p["place"], "at " + g(p["gen"][0]) if p["gen"][0] == p["gen"][1]
                else "between %s and %s" % (g(p["gen"][0]), g(p["gen"][1])), d["unit"],
                " | ".join(sorted({b["act"] for b in p["bands"]}))) for p in d["places"]]
    if m == "find_the_limit":
        return ["%s, %d tests, from %s to %s %s in steps of %s" % (d["word"], d["tests"], g(d["min"]), g(d["max"]), d["unit"], g(d["step"])),
                "A test shows one of: " + " | ".join(sorted(set(d["results"])))] + ["To mark: " + f["name"] for f in d["find"]]
    if m == "predict_curve":
        real = dict(d["curve"])
        return ["Across: %s. Up: %s, %s to %s" % (d["x"], d["y"], g(d["lo"]), g(d["hi"]))] + \
            ["Given: %s at %s" % (g(real[x]), g(x)) for x in d["given"] if x in real] + ["To set: the value at " + ", ".join(g(x) for x in d["ask"])]
    if m == "fill_form":
        return [" - ".join(x for x in (d["title"], d["ref"]) if x)] + ["%s, limit %s: the display shows %s" % (r["name"], r["limit"], " or ".join(
            g(a) if a == b else "%s to %s" % (g(a), g(b)) for a, b in r["gen"])) for r in d["rows"]] + [d["decide"]]
    if m == "radio_call":
        return ["You are " + d["me"]] + [x for t in d["turns"] for x in ["%s: %s" % (t["who"], t["says"])] + [
            "%s: %s" % (s["label"], " | ".join(sorted(o["w"] for o in s["opts"]))) for s in t["slots"]]]
    if m == "tank_test":
        L = d["limits"]
        return ["This permit allows entry at: oxygen %s to %s %%, flammable gas %s %% LEL or less, at every level" % (g(L[0]), g(L[1]), g(L[3])),
                "The meter is lowered to the top, the middle and the bottom", "Entry: yes | no"]
    if m == "radar_traffic":
        return ["Ships: " + "; ".join(d["names"])]
    if m == "clear_inbox":
        return ["From %s <%s>, \"%s\": %s%s. Real | false" % (x["from"], x["addr"], x["subject"], x["body"],
                " [%s -> %s]" % (x["link"], x["url"]) if x["link"] else "") for x in d["mails"]]
    if m == "dock_plan":
        return ["Due on day %d; each day late costs %s %s; the crane: %s" % (d["due"], g(d["cost"]), d["money"], d["crane"])] + [
            "%s: %d days%s%s, first planned from day %d" % (j["w"], j["len"], ", after " + " and ".join(j["after"]) if j["after"] else "",
                                                         ", needs the crane" if j["crane"] else "", j["at"]) for j in d["jobs"]]
    return [d["note"], "Between two healthy phases: %s V" % g(d["volts"])]          # open_phase


def key_lines(m, q):
    """the answer key's lines for a played question: what is right, and what the task draws anew each time"""
    probs, d, right, _, _ = parse(m, q)
    if probs:
        return []
    g = lambda x: "%g" % x
    if m == "operate_system":
        if d["system"] == "line":
            return right[:1] + ["Never a shut valve against a running pump: %s" % d["never"]]
        safe = [b["name"] for b in d["branches"] if not b["vital"] and not b["fatal"]]
        return ["The fault is on one of these, another one each time: %s" % ", ".join(safe)] + ["Never cut off: %s - %s" % (b["name"], b["why"]) for b in d["branches"] if b["vital"]]
    if m == "read_meter":
        out = []
        for p in d["places"]:
            seen = []
            for i, b in enumerate(p["bands"]):
                low = -1e18 if not i else p["bands"][i - 1]["to"]
                if p["gen"][1] > low and p["gen"][0] <= b["to"]:
                    seen.append(b["act"])
            out.append("%s, %s to %s %s: %s" % (p["place"], g(p["gen"][0]), g(p["gen"][1]), d["unit"], " or ".join(seen)))
        return out + ["The number is taken only when it stands still. The values are new each time."]
    if m == "find_the_limit":
        return ["%s: %s %s" % (f["name"], g(f["ans"]), d["unit"]) for f in d["find"]]
    if m == "predict_curve":
        real = dict((p[0], p[1]) for p in d["curve"])
        return ["%s = %s" % (g(x), g(real[x])) for x in d["ask"] if x in real] + ["Close to the curve counts as right."]
    if m == "radar_traffic":
        return ["Two of the ships pass closer than the limit. Which two changes each time: the plot shows it when the time is run forward."]
    if m == "clear_inbox":
        return ["%s: <b>%s</b> - %s" % (x["from"], "false" if x["bad"] else "real", x["why"]) for x in d["mails"]]
    if m == "dock_plan":
        jobs = d["jobs"]
        return ["One plan that fits: " + "; ".join("%s from day %d" % (j["w"], s) for j, s in zip(jobs, d["best"] or []))]
    if m == "open_phase":
        return ["The open part changes each time: before it there is %s V to the other phases, after it none." % g(d["volts"])]
    if m == "tank_test":
        return ["Entry only when every level is inside: %s" % x for x in right] + ["The readings change each time."]
    return list(right)


EXAMPLES = {
    "operate_system": {"situation": "Discharge is finished. Cargo is still running to the shore tank at full rate.", "question": "Stop the transfer without a pressure surge.",
                       "answer": "system: line\nparts: Ship tank > Cargo pump > Manifold valve > Shore ESD valve > Shore tank\nflow: 600 m³/h\npressure: 6 bar, red from 10, scale 16\n"
                                 "end: Cargo pump stopped; Manifold valve shut; Shore ESD valve shut\nnever: The moving cargo has nowhere to go, so the pressure jumps.",
                       "feedback": "Liquid moving through a long line cannot stop at once. Shut a valve in front of it and the pressure jumps.", "brief": "What makes the liquid move, and what happens to it when the way is shut?"},
    "read_meter": {"situation": "You carry the explosimeter round the deck before work starts.", "question": "Take three readings and act on each one.",
                   "answer": "unit: % LEL\nAt the pump room door: 0-1\nBeside the drip tray: 3-9\nBehind the compressor house: 34-62\nto 1: Work may go on => It is within the limit on the permit.\n"
                             "to 10: Stop work and ventilate => It cannot burn yet, but there is a source of gas here.\nabove: Leave and raise the alarm => It is close to burning.",
                   "feedback": "The sensor needs time. A number taken while it still climbs is too low, and too low is the dangerous direction.", "brief": "Look at the limit on the permit, and at whether the number has stopped."},
    "find_the_limit": {"situation": "A closed chamber, propane, air and one spark.", "question": "Find the lowest and the highest mixture that burns.",
                       "answer": "test: Spark, 9 tries\nscale: 0-14 % propane, step 0.5\nzones: Too lean | 2 | It burns | 9.5 | Too rich\nresults: nothing, there is too little propane | it burns | nothing, there is too little air\nfind: Lower limit = 2; Upper limit = 9.5",
                       "feedback": "Vapour burns only between its two limits. A tank that is too rich is not safe: air that gets in brings it back into the range.", "brief": "Test close to where the result changed."},
    "predict_curve": {"situation": "A closed tank of propane sits in the sun.", "question": "Predict the pressure as the propane gets warmer.",
                      "answer": "x: Temperature of the propane, °C\ny: Pressure in the tank, bar absolute, 0-18\ncurve: -42=1.0; -20=2.4; 0=4.7; 20=8.4; 40=13.7\ngiven: -42\nask: -20; 0; 20; 40",
                      "feedback": "More liquid turns to vapour with each degree, so the pressure does not rise in a straight line.", "brief": "Does each degree add the same?"},
    "fill_form": {"situation": "The gas test is done. The display shows the readings from inside the space.", "question": "Fill in the permit and decide if entry may go ahead.",
                  "answer": "form: Enclosed space entry permit | Part 3: atmosphere\nOxygen (O₂) | 20.8-21.0 % | 20.9; 18.9-20.2\nFlammable gas (LEL) | 0-1 % | 0-1; 3-8\nHydrogen sulphide (H₂S) | 0-5 ppm | 0-4\ndecide: May entry go ahead?",
                  "feedback": "Every line has to pass. One good reading never makes up for a bad one.", "brief": "Compare each reading with its own limit."},
    "radio_call": {"situation": "Channel 12, in fog. You are the one voice everybody hears.", "question": "Answer so that nobody can misunderstand you.",
                   "answer": "me: Harbour VTS\n> Baltic Star: Harbour VTS, this is Baltic Star. I am not under command.\nCall: Baltic Star, this is Harbour VTS.* | All ships, this is Harbour VTS. => Baltic Star did not answer.\n"
                             "Message: Question. Can you anchor in your position?* | Do you maybe need something? => That gave them nothing to answer.\n< Answer. Yes. I can anchor in my position in five minutes.",
                   "feedback": "Say who you call, say what kind of message it is, then say one thing.", "brief": "Who has to hear this, and what should they do next?"},
    "tank_test": {"situation": "A cargo tank has carried propane. It was washed with air, and a surveyor wants to go in.", "question": "Test the air at three levels and decide if anybody may enter.",
                  "answer": "limits: O₂ 20.8-21.0; LEL 0-1\nunsafe | 20.9, 0 | 20.8-20.9, 0-1 | 19.2-19.8, 24-41 => The top was clean. The gas was lying on the bottom.\nsafe | 20.9, 0 | 20.9, 0 | 20.9, 0-1 => All three levels were within the permit.",
                  "feedback": "Propane vapour is heavier than air, so it stays at the bottom. One test at the hatch tells you about the hatch.", "brief": "Where does a heavy vapour go?"},
    "radar_traffic": {"situation": "You have just taken over the watch. Five ships are under way in your area.", "question": "Find the two ships that will come too close.",
                      "answer": "ships: BALTIC STAR; NORD WIND; AMBER BAY; KURSA; SOLVEIG; RIGA TRADER", "feedback": "Look where the ships will be at the same time, not where they are now.", "brief": "Look ahead with the vectors."},
    "clear_inbox": {"situation": "You are the ship's IT contact. The inbox must be cleared before the port call.", "question": "Decide which messages are real, without opening a bad one.",
                    "answer": "Port Agency Riga | arrivals@portagency-riga.example | Crew list for arrival\nbody: Please send the updated crew list by 12:00.\nreal => The address is the agency's own, and it asks for the usual thing.\n"
                              "Microsoft Account Team | support@micros0ft-verify.example | Your mailbox closes today\nbody: Your mailbox is full and will be deleted in 2 hours.\nlink: Keep my mailbox -> http://login.micros0ft-verify.example/ship\nfalse => A zero instead of an o, a rushed deadline, and a link to the same false address.\n"
                              "Fleet Manager | fleet.manager.office@freemail.example | Quick favour, urgent\nbody: I am in a meeting, do not call. Pay the attached invoice today.\nfalse => A private address, a reason not to call, and money.\n"
                              "Chart Service | updates@chartservice.example | Weekly chart update\nbody: Update week 51 is ready for your vessel.\nlink: Open the update page -> https://portal.chartservice.example/week51\nreal => The sender and the link belong to the same company, and nobody is rushing you.",
                    "feedback": "The name in a message can say anything. The address, and the place a link goes to, cannot hide.", "brief": "Look at the address, and at where the link goes."},
    "dock_plan": {"situation": "The dock is booked for ten days. The first plan needs twelve, and uses the crane twice at once.", "question": "Make the work fit into ten days.",
                  "answer": "due: 10\nlate: 38000 euro\ncrane: one job at a time\nDock and wash | 2 | - | - | 1\nBlast the hull | 3 | Dock and wash | - | 3\nSteel repair | 4 | Dock and wash | crane | 5\nSea valves | 3 | Dock and wash | crane | 6\nPaint the hull | 3 | Blast the hull, Steel repair | - | 9\nUndock | 1 | Paint the hull, Sea valves | - | 12",
                  "feedback": "You gain time where jobs can run side by side. What stops you is their order and the crane they share.", "brief": "Which jobs can run at the same time?"},
    "open_phase": {"situation": "A pump motor hums and does not turn. The motor cable is off, the contactor is held in.", "question": "Find the part that is open with as few measurements as you can.",
                   "answer": "note: Set to V AC. Live work: gloves, insulated probes and a second person.\nvolts: 400", "feedback": "Measure in the middle, not from the top down: one reading tells you which half the fault is in.", "brief": "Where does one measurement split the circuit in two?"},
}
