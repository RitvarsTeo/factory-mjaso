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
