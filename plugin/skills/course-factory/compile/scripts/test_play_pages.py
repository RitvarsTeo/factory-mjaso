# -*- coding: utf-8 -*-
"""test_play_pages - every way of answering, old and new, as a played question: the page is built from the approved words,
says exactly those words, and (with a browser) every question can be finished right and wrong.

    python test_play_pages.py [--no-browser]"""
import base64
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
UX = os.path.join(SKILLS, "course-task-ux")
sys.path[:0] = [HERE, os.path.join(SKILLS, "course-factory", "scripts"), os.path.join(UX, "scripts")]
import content_script as cs  # noqa: E402
import play_check  # noqa: E402
import play_formats as pf  # noqa: E402
import play_pages as pp  # noqa: E402
import render_tasks as rt  # noqa: E402
import task_pages as tp  # noqa: E402

N = [0, 0]


def check(what, ok, more=""):
    N[0 if ok else 1] += 1
    print("  %s  %s%s" % ("ok  " if ok else "FAIL", what, "" if ok else "  %s" % (more,)))


NAP = "const nap = (t) => new Promise((r) => setTimeout(r, t)), $ = (i) => document.getElementById(i);"
TEAM_JS = NAP + """
postMessage({type: 'gb-team', team: {name: 'Team 2', members: ['Anna', 'Juris'], me: 'Anna', role: 'Leader'}}, '*'); await nap(300);
$('go').click(); await nap(900);
const f = [...document.querySelectorAll('.gbp')].find((x) => !x.hidden), o = {bar: $('teamBar').getBoundingClientRect().bottom, win: innerHeight};
if (f) { o.frame = f.getBoundingClientRect().top; o.foot = f.shadowRoot.querySelector('.go').getBoundingClientRect().bottom; }
postMessage({type: 'gb-timer', remaining: 0}, '*'); await nap(1200);
o.left = [...document.querySelectorAll('.gbp')].filter((x) => !x.hidden).length; o.on = document.querySelector('.scr.on').id; return o;"""
TRY_JS = NAP + """
$('tryTap').click(); document.querySelectorAll('#tryPick button')[1].click(); await nap(100);
return {hello: /\\bon\\b/.test($('tryHello').className), chip: !!$('tryChip')};"""

NEAR_JS = NAP + """
$('go').click(); await nap(900);
const r = [...document.querySelectorAll('.gbp')].find((x) => !x.hidden).shadowRoot;
for (const k of '4.6') { [...r.querySelectorAll('.keys button')].find((b) => b.textContent === k).click(); }
await nap(100); r.querySelector('.go').click(); await nap(900); return {says: r.querySelector('.tk').textContent.replace(/\\s+/g, ' ')};"""


# words over a photograph as white as paper: the ground behind each line, and the line's own contrast with it
PLATE_JS = NAP + """
const lum = (c) => { const f = (v) => { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4); }; return .2126 * f(c[0]) + .7152 * f(c[1]) + .0722 * f(c[2]); };
const num = (s) => s.match(/[\\d.]+/g).map(Number);
const open = async () => { $('go').click(); await nap(900); return [...document.querySelectorAll('.gbp')].find((x) => !x.hidden).shadowRoot; };
const r = await open(), o = {};
for (const [name, sel, plate] of LINES) {
  const n = r.querySelector(sel); if (!n) { o[name] = 'none'; continue; }
  if (name === 'card') { n.textContent = 'The atmosphere passed through the flammable range while the tank was being warmed up and nobody had measured the gas at the three levels of the tank that the permit names before the first person went in'; }
  const p = n.closest(plate), a = p ? num(getComputedStyle(p).backgroundColor) : [0, 0, 0, 0], k = a[3] === undefined ? 1 : a[3], bg = a.slice(0, 3).map((v) => v * k + 255 * (1 - k));
  const x = lum(num(getComputedStyle(n).color)), y = lum(bg), q = n.getBoundingClientRect(), b = p ? p.getBoundingClientRect() : q;
  o[name] = {c: (Math.max(x, y) + .05) / (Math.min(x, y) + .05), whole: q.top >= b.top - 1 && q.bottom <= b.bottom + 1 && b.top >= 0};
}
return o;"""
# a reading of five digits on the photograph of an instrument, and on the drawn one with its unit
METER_JS = NAP + """
$('go').click(); await nap(1500);
const r = [...document.querySelectorAll('.gbp')].find((x) => !x.hidden).shadowRoot, l = r.querySelector('.lcd'), u = r.querySelector('.lcdu');
return {over: l.scrollWidth - l.clientWidth, digits: l.textContent.length, unit: u ? u.textContent : ''};"""
# a control keeps showing its position after the answer is checked
PANEL_JS = NAP + """
$('go').click(); await nap(900); await GBPlay.now.engine.play(false); await nap(300);
const r = [...document.querySelectorAll('.gbp')].find((x) => !x.hidden).shadowRoot;
return {marked: r.querySelectorAll('.ctl.n, .ctl.y').length, filter: [...r.querySelectorAll('.ctl svg')].map((s) => getComputedStyle(s).filter)};"""

PLAN_JS = NAP + """
$('go').click(); await nap(900);
const r = [...document.querySelectorAll('.gbp')].find((x) => !x.hidden).shadowRoot;
return {cards: [...r.querySelectorAll('.tap')].filter((b) => b.dataset.ok).map((b) => b.textContent)};"""


def in_page(path, js, prof):
    """what a page answers to a few lines of script, run in it once it has loaded"""
    html = io.open(path, encoding="utf-8").read()
    p = path.replace(".html", "_probe.html")
    io.open(p, "w", encoding="utf-8").write(html.replace("</body>", """<script>addEventListener('load', () => setTimeout(async () => {
  let o; try { o = await (async () => {%s})(); } catch (e) { o = {error: String(e.stack || e)}; }
  const n = document.createElement('pre'); n.id = 'OUT'; n.textContent = JSON.stringify(o); document.body.appendChild(n); }, 900))</script></body>""" % js))
    out = play_check.browser(play_check.find_browser(), prof, ["--window-size=1280,890", "--virtual-time-budget=40000", "--dump-dom", "file:///" + p.replace("\\", "/")])
    m = re.search(r'<pre id="OUT">(.*?)</pre>', out, re.S)
    return json.loads(m.group(1)) if m else {"error": "the page gave no answer"}


# a table's buttons and rows never stand in the order that fills it
def table(vals, answer):
    d = pp._table(type("C", (), {"q": {"values": vals, "answer": answer}, "b": {}}))[1]
    return d["values"], [r[0] for r in d["rows"]], {r[0]: r[1:] for r in d["rows"]}


v, r, right = table("opens, turns, lifts, carries, 1, 2, 3, 4", "Part | Job | Step\nValve | opens | 1\nPump | turns | 2\nCrane | lifts | 3\nPipe | carries | 4")
check("a table's words are mixed and its numbers rise", v[:4] != ["opens", "turns", "lifts", "carries"] and sorted(v[:4]) == ["carries", "lifts", "opens", "turns"] and v[4:] == list("1234"), v)
check("... its rows are mixed when their numbers would rise, each with its own answers",
      r != ["Valve", "Pump", "Crane", "Pipe"] and right == {"Valve": ["opens", "1"], "Pump": ["turns", "2"], "Crane": ["lifts", "3"], "Pipe": ["carries", "4"]}, (r, right))
v, r, _ = table("yes, no", "Space | Safe\nA | yes\nB | no\nC | yes")
check("... two values and rows with no rising numbers stay as written", v == ["yes", "no"] and r == ["A", "B", "C"], (v, r))
v = table("one, yes, two, no, three", "Row | A | B\nX | one | yes\nY | two | no\nZ | three | yes")[0]
check("... yes and no stand together, last", v[-2:] == ["yes", "no"] and v[:3] != ["one", "two", "three"], v)
v, r, _ = table("touch, breath, cold, no air, poison", "Harm | By | From\nBurn | touch | cold\nFaint | breath | no air\nIll | breath | poison")
check("... read across or down the table, the words give nothing away",
      v not in (["touch", "breath", "cold", "no air", "poison"], ["touch", "cold", "breath", "no air", "poison"]), v)

# the hint for a wrong answer is never the word beside a right one
ctx = lambda **q: type("C", (pp.Ctx,), {"__init__": lambda self: None, "q": dict({"id": "x", "mechanic": "categorise"}, **q), "m": q.get("mechanic", "categorise"), "b": {}, "picks": [],  # noqa: E731
                                        "ground": lambda self: None, "picture": lambda self, *a, **k: (None, None)})()
sort = pp._stream(ctx(answer="Cold: LNG\nWarm: Steam", wrong={"LNG": {"feedback": "Ask at which temperature it is a liquid."}}))[1]["items"]
check("a sort's hint is kept apart from its reason", [(x["why"], x["look"]) for x in sort] == [("", "Ask at which temperature it is a liquid."), ("", "")], sort)
chain = pp._nextstep(ctx(mechanic="order", answer="Purge\nCool", wrong={"Purge": "Ask what is in the pipe."}))[1]["steps"]
check("... and a step done right is not answered with its hint", [(x["then"], x["bad"]) for x in chain] == [("", "Ask what is in the pipe."), ("", "")], chain)
told = lambda ans, **q: pp._number(ctx(mechanic="set_value", answer=ans, **q))[1]  # noqa: E731
check("a value is asked for as its question rounds it, else as it is written - a tolerance is no rounding",
      [told("1200 ppm ± 50, range 0 to 6000", rounding="to the nearest 100 ppm")["round"], told("6 bar ± 0.2, range 0 to 12")["round"], told("7.5 bar(a) ± 0, range 0 to 12", rounding="one decimal")["round"],
       told("87 h ± 0, range 40 to 120", rounding="nearest hour")["round"], told("2.5 kg ± 0.2, range 0 to 5")["round"]]
      == ["to the nearest 100 ppm", "as a whole number", "to one decimal", "to the nearest hour", "to 1 decimal place"], told("6 bar ± 0.2, range 0 to 12"))

FX = os.path.join(UX, "templates", "every_play.json")
JS = io.open(os.path.join(UX, "assets", "gb_play.js"), encoding="utf-8").read()
fx = json.load(io.open(FX, encoding="utf-8"))
used = {s["mechanic"] for s in fx["script"]["screens"] if s["kind"] in cs.TASKS}
check("the fixture has every way of answering", used == set(cs.USES), set(cs.USES) ^ used)
check("every way of answering has its engine", set(pp.ENGINE) == set(cs.USES), set(pp.ENGINE) ^ set(cs.USES))
KIN = {"gaps": "ask", "panel": "system", "mapspot": "showme"}         # the same thing to do as its kin, counted with it for variety
told = {m: v["engine"] for m, v in cs.MEDIA["mechanics"].items() if isinstance(v, dict) and v.get("engine")}
wrong = {m: (told.get(m), n) for m, n in pp.ENGINE.items() if m != "panel_operate" and told.get(m) != KIN.get(n, n)}
check("media-and-tasks.json counts each way of answering by the engine that plays it", not wrong and told.get("panel_operate") == KIN["panel"], wrong)
check("every engine is in gb_play.js", all("P.engine('%s'" % n in JS for n in set(pp.ENGINE.values())), [n for n in set(pp.ENGINE.values()) if "P.engine('%s'" % n not in JS])
check("nothing in gb_play.js is dragged", not re.search(r"pointermove|touchmove|dragstart|draggable", JS))

tmp = tempfile.mkdtemp(prefix="cf_playp_")
try:
    pages, probs, sc = rt.build(tmp, FX)
    check("the set is built with no problem", not probs, probs[:4])
    page = next(h for p, h in pages.items() if "data-play=" in h)
    key = next((h for p, h in pages.items() if "ANSWER_KEY" in os.path.basename(p).upper()), "")
    qs = {s["id"]: s for s in sc["screens"] if s["kind"] in cs.TASKS}
    data = {i: json.loads(base64.b64decode(x).decode("utf-8")) for i, x in
            re.findall(r'<section class="scr"[^>]*data-script="([^"]+)".*?data-play="([^"]+)"', page, re.S)}
    check("every question is played", set(data) == set(qs), set(qs) - set(data))
    check("a \"label | value\" line is shown with a dash, never with its bar", pp.pack({"a": ["Alarm | at once"]}) == pp.pack({"a": ["Alarm \u2013 at once"]})
          and not [i for i, d in data.items() if " | " in json.dumps(d, ensure_ascii=False)])
    check("each has a job and a reason", all(d["job"] and d["why"] for d in data.values()), [i for i, d in data.items() if not d["job"] or not d["why"]])
    check("a question's own situation is not in its job", data["p02"]["situation"].startswith("You carry"))
    check("every question has its line in the answer key", all("<small>%s</small>" % i in key for i in qs), [i for i in qs if "<small>%s</small>" % i not in key])
    check("the page brings the played engine before the set's own", 0 < page.find("gb_play.js") < page.find("gb_task.js"))
    check("a page with a picture brings the full-screen viewer (play_check.py opens every picture with it)", "../assets/gb_deck.js" in page)
    md = os.path.join(tmp, "course", "modules", "module01")
    r = subprocess.run([sys.executable, os.path.join(SKILLS, "course-factory", "scripts", "check_script_match.py"), os.path.join(tmp, "course"), "--module", "1", "--part", "trainee"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    check("the page says exactly the approved words", r.returncode == 0, (r.stdout + r.stderr)[-400:])

    # the class debrief: every choice a trainee can make has its name and its key, the right ones and the wrong ones apart
    import debrief_map
    rows = debrief_map.choices(page)
    for m in ("single_choice", "multi_select", "choose_and_justify", "scenario", "true_false", "critique", "compare", "hotspot"):
        i = next(i for i, s in qs.items() if s["mechanic"] == m)
        keys = json.dumps(data[i]["data"])
        check("%s: its choices reach the class debrief" % m, {x["wrong"] for x in rows.get(i, [])} == {True, False} and all('"%s"' % x["key"] in keys for x in rows[i]), rows.get(i))

    # only a photograph goes under words, and a reason is never run into what is seen
    drawn = [i for i in data if data[i]["engine"] in ("incident", "nextstep", "tape", "radio", "stream") and (data[i]["data"].get("photo") or {}).get("node")]
    check("no drawing lies under a question's words", not drawn, drawn)
    check("no arrow of the script reaches the trainee", not [i for i in data if "=>" in json.dumps({k: v for k, v in data[i]["data"].items()}, ensure_ascii=False)])

    # the same script without the flag keeps the pages it had, and names what only the played frame can show
    old = json.loads(json.dumps(fx["build"]))
    old.pop("task_frame")
    p2 = tp.compile_tasks(sc, old, md, os.path.join(tmp, "course", "working_claude", "figures", "M01"), "test", True)
    check("without the flag a played kind is told, and the page is the old one", any("task_frame" in x for x in p2[1]) and not any("gb_play" in h for h in p2[0].values()), p2[1][:2])

    if "--no-browser" not in sys.argv:
        if play_check.find_browser():
            bad, n = play_check.check(md)
            check("every question is finished right and wrong, on the tablet and on a wide window, and counted (%d plays)" % n, not bad and n == 3 * len(qs), bad[:8])

            # the page round the frame: a team's bar, the class timer, the course's first screen
            team = json.loads(json.dumps(fx))
            team["script"]["screens"] = [s for s in team["script"]["screens"] if s["kind"] not in cs.TASKS or s["id"] in ("q06", "p05")]
            next(s for s in team["script"]["screens"] if s["kind"] == "task-slide")["team"] = {
                "size": "3", "scope": "team", "roles": ["Leader: keeps the time", "Logger: writes it down"], "debrief": ["What did you see first?", "Who decided?"]}
            again = json.loads(json.dumps(fx))
            again["script"]["screens"] = [s for s in fx["script"]["screens"] if s["kind"] not in cs.TASKS or s["id"] == "q01"]
            again["build"].setdefault("screens", {}).setdefault("t01", {})["try_tablet"] = True
            near = json.loads(json.dumps(fx))
            near["script"]["screens"] = [s for s in near["script"]["screens"] if s["kind"] not in cs.TASKS or s["id"] in ("q23", "q24")]
            next(s for s in near["script"]["screens"] if s["id"] == "q24")["answer"] += "\nVent valve = closed"        # four: two rows of controls
            plan = json.loads(json.dumps(fx))
            pq = next(s for s in plan["script"]["screens"] if s.get("mechanic") == "build_the_plan")
            plan["script"]["screens"] = [s for s in plan["script"]["screens"] if s["kind"] not in cs.TASKS or s["id"] == pq["id"]]
            traps = [x for x in cs.lines_of(pq["answer"]) if not cs.starred(x)]
            got = {}
            for name, f, js in (("team", team, TEAM_JS), ("first", again, TRY_JS), ("near", near, NEAR_JS), ("plan", plan, PLAN_JS)):
                out = os.path.join(tmp, name)
                src = os.path.join(os.path.dirname(FX), "_%s_test.json" % name)     # beside the fixture: its photos are named from there
                try:
                    io.open(src, "w", encoding="utf-8").write(json.dumps(f, ensure_ascii=False))
                    built, p3, _ = rt.build(out, src)
                finally:
                    os.remove(src)
                path = next(p for p, h in built.items() if "data-play=" in h)
                check("%s: built with no problem" % name, not p3, p3[:3])
                if name == "team":
                    bad, n = play_check.check(out)
                    check("a team's page is played too: a role is tapped, then every question (%d plays)" % n, not bad and n == 6, bad[:4])
                if name == "near":
                    bad, n = play_check.check(out)
                    check("a panel of four controls shows every position whole (%d plays)" % n, not bad and n == 6, bad[:4])
                got[name] = in_page(path, js, os.path.join(tmp, "prof_" + name))
            only = lambda *ids: [s for s in json.loads(json.dumps(fx["script"]["screens"])) if s["kind"] not in cs.TASKS or s["id"] in ids]  # noqa: E731
            of = lambda m: next(s["id"] for s in fx["script"]["screens"] if s.get("mechanic") == m)  # noqa: E731
            for name, m, js in (("card", "categorise", PLATE_JS.replace("LINES", "[['card', '.one h3', '.plate']]")),
                                ("told", "scenario", PLATE_JS.replace("LINES", "[['bar', '.gauges div', '.gauges'], ['time', '.tell time', '.tell'], ['said', '.tell p', '.tell']]")),
                                ("meter", "read_meter", METER_JS), ("drawn", "read_meter", METER_JS), ("panel", "panel_operate", PANEL_JS)):
                f = json.loads(json.dumps(fx))
                i = of(m)
                f["script"]["screens"] = only(i)
                b = f["build"].setdefault("screens", {}).setdefault(i, {})
                if name in ("card", "told"):
                    b["photo"] = "assets/img/play_quay.jpg"
                if name in ("meter", "drawn"):
                    b.pop("instrument", None)
                    b.update({"instrument": "draeger_xam5600"} if name == "meter" else {})
                    next(s for s in f["script"]["screens"] if s["id"] == i)["answer"] = "unit: ppm\nAt the hatch: 12000-13000\nAt the bottom: 14000-15000\nto 13500: Go on => It is low.\nabove: Stop => It is high."
                out, src = os.path.join(tmp, "x" + name), os.path.join(os.path.dirname(FX), "_x%s_test.json" % name)
                try:
                    io.open(src, "w", encoding="utf-8").write(json.dumps(f, ensure_ascii=False))
                    built, p3, _ = rt.build(out, src)
                finally:
                    os.remove(src)
                got[name] = in_page(next(p for p, h in built.items() if "data-play=" in h), js, os.path.join(tmp, "prof_" + name))
            lines = dict(got["card"], **got["told"])
            check("words over a photograph are read on the whitest picture, the longest card too (4.5:1)",
                  set(lines) == {"card", "bar", "time", "said"} and all(isinstance(x, dict) and x["c"] >= 4.5 and x["whole"] for x in lines.values()), lines)
            check("a reading of five digits stays inside the instrument's display", got["meter"].get("over") == 0 and got["meter"].get("digits") == 5, got["meter"])
            check("... and a drawn instrument says its unit", got["drawn"].get("unit") == "ppm" and got["drawn"].get("over") == 0, got["drawn"])
            check("a panel's controls still show their positions after the check", got["panel"].get("marked", 0) > 1 and set(got["panel"]["filter"]) == {"none"}, got["panel"])
            g = got["team"]
            check("a team's bar stays in sight above the frame", g.get("bar", 0) > 30 and abs(g["bar"] - g["frame"]) < 2 and g["foot"] <= g["win"] + 1, g)
            check("the class timer ends a played set: the frame goes, the result shows", g.get("left") == 0 and g.get("on") == "resScr", g)
            cards = got["plan"].get("cards") or []
            check("a card that does not belong lies among the first ones", traps and any(t in cards for t in traps), (traps, got["plan"]))
            says = got["near"].get("says", "")
            check("a number accepted beside the exact one says the exact one and the range", "The value is 4.5 bar" in says and "from 4.3 to 4.7 bar" in says, got["near"])
            check("the first screen of a played course asks for a choice, not for a card", got["first"].get("hello") and not got["first"].get("chip"), got["first"])
        else:
            print("  (no browser: the questions were not played)")
finally:
    shutil.rmtree(tmp, ignore_errors=True)
print("\n%d passed, %d failed" % tuple(N))
sys.exit(1 if N[1] else 0)
