#!/usr/bin/env python3
"""test_n2d.py - the 2D kit for new courses.

Without a browser: every demo figure passes the check; the check refuses what a form cannot hold (too many things, long
names, a thing with no picture, a tag too long, a step naming a line the slide has not); a module's system ("world") is
joined in; the things list the check reads is the one n2d-things.js draws; code chooses the figure from the slide's words
and the starter names what the writer writes.
In a hidden browser: every demo figure walked step by step in a projector box and a tablet box, N2D.audit clean at the
end of each step (no words over words, none cut at the edge), audit_contrast.js clean at the last step (every mark and
drawing word 3 : 1, on the demo ground and on a deck's white figure panel), and a step lighting the slide's line in a deck.

    python -I test_n2d.py            about a minute
    python -I test_n2d.py --quick    the checks only, no browser
"""
from __future__ import annotations

import io
import json
import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = Path(__file__).resolve().parent
KIT = HERE.parent
SKILLS = KIT.parents[1]
sys.path.insert(0, str(HERE))
import figure_plan  # noqa: E402
import n2d_check  # noqa: E402

FAILS = []


def check(what, ok, detail=""):
    print("  %s  %s%s" % ("ok  " if ok else "FAIL", what, "" if ok else "  -> %s" % str(detail)[:600]))
    if not ok:
        FAILS.append(what)


def demos():
    text = io.open(KIT / "demo-specs.js", encoding="utf-8").read()
    return json.loads(text[text.index("["):text.rindex("]") + 1])


def test_checks():
    print("the check")
    for d in demos():
        check("demo passes: %s" % d["title"], not n2d_check.check(d["spec"]), n2d_check.check(d["spec"]))
    base = {"form": "path", "say": "A reading travels to shore.", "things": [{"id": "s", "is": "sensor", "name": "Sensor"},
            {"id": "o", "is": "office", "name": "Office ashore"}], "links": ["s>o"], "steps": [{"line": 1, "go": "s>o"}]}
    check("a plain path passes", not n2d_check.check(base), n2d_check.check(base))
    many = dict(base, things=[{"id": "t%d" % i, "is": "pc", "name": "PC %d" % i} for i in range(8)], links=[], steps=[{"line": 1}])
    check("8 things refused", any("at most 7" in p for p in n2d_check.check(many)))
    six = [{"id": "t%d" % i, "is": "pc", "name": "PC %d" % i} for i in range(6)]
    check("a single chain of 6 folds and passes", not n2d_check.check(dict(base, things=six, links=["t0>t1>t2>t3>t4>t5"], steps=[{"line": 1}])))
    branch = six + [{"id": "x", "is": "sensor", "name": "Sensor"}]
    check("6 long with a branch refused (pictures would shrink past reading)",
          any("at most 5 long" in p for p in n2d_check.check(dict(base, things=branch, links=["t0>t1>t2>t3>t4>t5", "x>t2"]))))
    long_ = dict(base, things=[{"id": "s", "is": "sensor", "name": "The alarm and monitoring system"}, base["things"][1]])
    check("a 5-word name refused", any("5 words" in p for p in n2d_check.check(long_)))
    nopic = dict(base, things=[{"id": "s", "is": "flux capacitor", "name": "Unit"}, base["things"][1]])
    check("a thing with no picture refused", any("no picture" in p for p in n2d_check.check(nopic)))
    tag = dict(base, steps=[{"line": 1, "tag": {"o": "The office ashore reads it every morning"}}])
    check("a long tag refused", any("tag" in p for p in n2d_check.check(tag)))
    check("a line past the slide's refused", any("line 5" in p for p in n2d_check.check(dict(base, steps=[{"line": 5}]), n_lines=3)))
    check("a step naming a thing not drawn refused", any('"x"' in p for p in n2d_check.check(dict(base, steps=[{"line": 1, "go": "s>x"}]))))
    check("no say refused", any('"say"' in p for p in n2d_check.check(dict(base, say=""))))
    check("an unknown form refused", n2d_check.check(dict(base, form="hologram")) != [])
    # the new forms: what each cannot hold is refused with the reason
    def refused(what, spec, words):
        P = n2d_check.check(dict({"say": "x.", "steps": [{"line": 1}]}, **spec))
        check(what, any(words in p for p in P), P)
    lay = [{"id": "l%d" % i, "name": "Layer %d" % i} for i in range(7)]
    refused("7 layers refused", {"form": "layers", "layers": lay}, "2 to 6")
    refused("a layer failing that is not drawn refused", {"form": "layers", "layers": lay[:3], "steps": [{"line": 1, "fail": "zz"}]}, '"zz"')
    ev = [{"id": "e%d" % i, "at": "%02d:00" % (8 + i), "name": "Event %d" % i} for i in range(9)]
    refused("9 events refused", {"form": "timeline", "events": ev}, "2 to 8")
    refused("events out of time order refused", {"form": "timeline", "events": [ev[2], ev[1]]}, "order they happened")
    refused("a gap between words code cannot read refused", {"form": "timeline", "events": [dict(ev[0], at="Morning"), dict(ev[1], at="Noon")],
                                                            "steps": [{"line": 1, "gap": ["e0", "e1"]}]}, "times code can read")
    st = [{"id": "s%d" % i, "is": "check", "name": "Stage %d" % i} for i in range(7)]
    refused("7 stages refused", {"form": "cycle", "stages": st}, "3 to 6")
    refused("a stage with no picture refused", {"form": "cycle", "stages": [dict(x, **{"is": "unicorn"}) for x in st[:3]]}, "no picture")
    deep = {"name": "Whole", "parts": [{"name": "A", "parts": [{"name": "A1", "parts": [{"name": "A1a"}]}]}, {"name": "B"}]}
    refused("a 4-level tree refused", {"form": "tree", "root": deep}, "3 levels")
    refused("6 parts under the whole refused", {"form": "tree", "root": {"name": "Whole", "parts": [{"name": "P%d" % i} for i in range(6)]}}, "2 to 5")
    refused("5 parts under one part refused", {"form": "tree", "root": {"name": "Whole", "parts": [{"name": "A", "parts": [{"name": "a%d" % i} for i in range(5)]}, {"name": "B"}]}}, "at most 4")
    mx = {"form": "matrix", "rows": ["High", "Low"], "cols": ["Small", "Big"]}
    refused("6 columns refused", dict(mx, cols=["c%d" % i for i in range(6)]), "2 to 5")
    refused("three items in one cell refused", dict(mx, items=[{"id": "i%d" % i, "name": "Item %d" % i, "at": [1, 1]} for i in range(3)]), "at most 2")
    refused("an item outside the grid refused", dict(mx, items=[{"id": "a", "name": "A", "at": ["Huge", "High"]}]), '"at"')
    refused("a long cell refused", dict(mx, cells=[["Responsible and accountable", ""], ["", ""]]), "2 short words")
    tk = [{"id": "t%d" % i, "name": "Task %d" % i, "days": 2} for i in range(9)]
    refused("9 tasks refused", {"form": "gantt", "tasks": tk}, "2 to 8")
    refused("tasks in a circle refused", {"form": "gantt", "tasks": [dict(tk[0], after="t1"), dict(tk[1], after="t0")]}, "circle")
    refused("a task after one not drawn refused", {"form": "gantt", "tasks": [tk[0], dict(tk[1], after="zz")]}, '"zz"')
    refused("a plan longer than 42 days refused", {"form": "gantt", "tasks": [dict(tk[0], days=30), dict(tk[1], days=20, after="t0")]}, "at most 42")
    pts = [[0, 1], [1, 2], [2, 3]]
    refused("1 series in a chart refused (amounts)", {"form": "chart", "series": [{"id": "a", "name": "A", "pts": pts}]}, "amounts form")
    refused("5 series refused", {"form": "chart", "series": [{"id": "s%d" % i, "name": "S %d" % i, "pts": pts} for i in range(5)]}, "2 to 4")
    co = [{"at": [0.1 + 0.15 * i, 0.5], "name": "Part %d" % i} for i in range(7)]
    refused("7 callouts refused", {"form": "screen", "img": "assets/img/x.jpg", "callouts": co}, "1 to 6")
    refused("two callouts on one spot refused", {"form": "screen", "img": "assets/img/x.jpg", "callouts": [co[0], dict(co[1], at=[0.14, 0.52])]}, "one spot")
    refused("a screen with no picture refused", {"form": "screen", "callouts": co[:2]}, '"img"')
    # the map: a ship drawn once, each numbered spot a real photo with its box, or the photo still to take - never neither
    sp = [{"at": "bunker", "name": "Bunkering station", "img": "assets/img/b.jpg", "credit": "A, CC BY 4.0", "box": [0.1, 0.1, 0.5, 0.5]},
          {"at": "gvu", "name": "Gas valve unit", "take": "The enclosure door and its signs"}]
    mp = {"form": "map", "map": "lng_ferry", "say": "x.", "spots": sp, "steps": [{"line": 1}, {"line": 2, "mark": 1}, {"line": 3, "mark": 2}]}
    check("a map with a photo and a photo to take passes", not n2d_check.check(mp), n2d_check.check(mp))
    refused("an unknown map refused", dict(mp, map="tanker"), '"map": one of lng_ferry')
    refused("a spot with neither photo nor photo to take refused", dict(mp, spots=[sp[0], {"at": "gvu", "name": "Gas valve unit"}]), "one of them")
    refused("a spot with both refused", dict(mp, spots=[sp[0], dict(sp[1], img="assets/img/g.jpg", credit="B", box=[0, 0, 1, 1])]), "one of them")
    refused("a photo with no box on its part refused", dict(mp, spots=[dict(sp[0], box=None), sp[1]]), '"box"')
    refused("a photo with no credit refused", dict(mp, spots=[dict(sp[0], credit=""), sp[1]]), '"credit"')
    refused("two numbers on one part refused", dict(mp, spots=[sp[0], dict(sp[1], at="bunker")]), "one number a place")
    refused("a part the map lacks refused", dict(mp, spots=[sp[0], dict(sp[1], at="bridge")]), '"at" is a part of the map')
    refused("a photo to take in more than 14 words refused", dict(mp, spots=[sp[0], dict(sp[1], take=" ".join(["word"] * 15))]), "at most 14")
    refused("spots walked backwards refused", dict(mp, steps=[{"line": 1, "mark": 2}, {"line": 2, "mark": 1}]), "in number order")
    refused("a step tag refused (the spot's note says it)", dict(mp, steps=[{"line": 1}, {"line": 2, "mark": 1, "tag": "Here"}]), '"tag"')
    ms = {"form": "map", "map": "motor_ship", "say": "x.", "steps": [{"line": 1}], "spots": [
        {"at": a, "name": n, "take": "The room and its door"} for a, n in
        (("ecr", "Engine control room"), ("engine", "Main engine"), ("boiler", "Boiler space (ER4)"), ("purifier", "Purifier room (ER3)"),
         ("steering", "Steering gear room"), ("emergency", "Emergency generator room"))]}
    check("a motor ship's map with its six spaces passes", not n2d_check.check(ms), n2d_check.check(ms))
    refused("a part the motor ship lacks refused", dict(ms, spots=ms["spots"][:1] + [dict(ms["spots"][1], at="bunker")]), '"at" is a part of the map')
    check("the motor ship's map is drawn in n2d.js", "motor_ship:" in open(str(Path(__file__).resolve().parent.parent / "n2d.js"), encoding="utf-8").read())
    check("the map's photos and photos to take are listed for the build",
          n2d_check.map_photos(mp) == [("Bunkering station", "assets/img/b.jpg")]
          and n2d_check.map_to_take(mp) == [("Gas valve unit", "The enclosure door and its signs")])
    # the steps walk the figure in its reading order, and light the slide's lines in their order
    net = {"form": "path", "things": [{"id": "pc", "is": "pc", "name": "Office PC"}, {"id": "fw", "is": "firewall", "name": "Firewall"},
           {"id": "v", "is": "vsat", "name": "Link to shore"}], "links": ["pc>fw>v"]}
    jump = dict(net, steps=[{"line": 1, "mark": "fw"}, {"line": 2, "mark": "pc"}, {"line": 3, "go": "fw>v"}])
    refused("a step going back along the path (firewall, then the PC) refused", jump, 'goes back to "pc" after "fw"')
    ok = dict(net, steps=[{"line": 1, "mark": "fw"}, {"line": 2, "mark": "pc", "back": "Where it starts"}, {"line": 3, "go": "fw>v"}])
    check("... passes when the step says why in \"back\"", not n2d_check.check(dict(ok, say="x.")), n2d_check.check(dict(ok, say="x.")))
    fwd = dict(net, steps=[{"line": 1, "mark": "pc"}, {"line": 2, "go": "pc>fw"}, {"line": 3, "go": "fw>v"}])
    check("a walk from the start to the end passes", not n2d_check.check(dict(fwd, say="x.")), n2d_check.check(dict(fwd, say="x.")))
    refused('an empty "back" refused', dict(ok, steps=[{"line": 1, "mark": "fw"}, {"line": 2, "mark": "pc", "back": ""}]), '"back"')
    refused("lines lit out of order refused", dict(fwd, steps=[{"line": 1}, {"line": 3}, {"line": 2}]), "never back")
    refused("a first step not on line 1 refused", dict(fwd, steps=[{"line": 2}, {"line": 3}]), "first step lights line 1")
    check("two steps on one line pass", not n2d_check.check(dict(fwd, say="x.", steps=[{"line": 1}, {"line": 1, "go": "pc>fw"}, {"line": 2}])))
    zn = {"form": "zones", "zones": [{"id": "a", "name": "IT", "things": [{"is": "pc", "name": "PC"}]}, {"id": "b", "name": "OT", "things": [{"is": "engine", "name": "Engine"}]}]}
    refused("zones walked right to left refused", dict(zn, steps=[{"line": 1, "mark": "b"}, {"line": 2, "mark": "a"}]), "left to right")
    cy = {"form": "cycle", "stages": st[:4]}
    check("a cycle that comes round to its first stage passes", not n2d_check.check(dict(cy, say="x.", steps=[{"line": i + 1, "at": "s%d" % i} for i in range(4)] + [{"line": 4, "at": "s0"}])))
    refused("a cycle skipping back refused", dict(cy, steps=[{"line": 1, "at": "s2"}, {"line": 2, "at": "s1"}]), "round the loop")
    refused("a timeline shown backwards refused", {"form": "timeline", "events": ev[:3], "steps": [{"line": 1, "upto": 3}, {"line": 2, "upto": 1}]}, '"upto" 1 after 3')
    world = {"bridge": {"things": [{"id": "g", "is": "gyro", "name": "Gyro"}, {"id": "r", "is": "radar", "name": "Radar"}], "links": ["g>r"]}}
    w = {"form": "path", "world": "bridge", "say": "The gyro feeds the radar.", "steps": [{"line": 1, "fail": "g"}]}
    check("a world is joined in", not n2d_check.check(w, world), n2d_check.check(w, world))
    check("an unknown world refused", any("not in the module" in p for p in n2d_check.check(w, {})))
    opt = {"form": "options", "say": "x.", "options": [{"is": "satellite", "name": "GEO"}, {"is": "mast", "name": "Mobile"}],
           "qualities": [{"name": "Reach", "values": [3, 5]}], "steps": [{"line": 1}]}
    check("a rating past 3 refused", any("0 to 3" in p for p in n2d_check.check(opt)))
    # a put-in-order slide: its lines are shuffled on purpose, the steps reveal the right order (IT M06 s05, s11)
    order = {"form": "steps", "say": "Five milestones in order.",
             "steps": [{"line": 3, "is": "document", "do": "MUNIN concept"}, {"line": 5, "is": "ship", "do": "Sea Hunter"},
                       {"line": 2, "is": "ship", "do": "Genbu in service"}, {"line": 4, "is": "calendar", "do": "Mandatory code"}]}
    got = n2d_check.check(order, n_lines=5)
    check("shuffled lines undeclared are refused, and the refusal names the way out",
          got and all('"order": "shuffled"' in p for p in got), got)
    check("... the refusal says a step's line counts the slide's lines, never per block", all("never per block" in p for p in got), got)
    check('... "order": "shuffled" declared: it passes', not n2d_check.check(dict(order, order="shuffled"), n_lines=5),
          n2d_check.check(dict(order, order="shuffled"), n_lines=5))
    shown = dict(opt, qualities=[{"name": "Reach", "values": [3, 1]}, {"name": "Cost", "values": [1, 2]}],
                 steps=[{"line": 1, "show": 1}, {"line": 2, "show": 2}, {"line": 3, "show": 1}])
    check('... a "show" that goes back passes on a shuffled slide too', not n2d_check.check(dict(shown, order="shuffled")),
          n2d_check.check(dict(shown, order="shuffled")))
    check("... another order word is refused", any('"order": "shuffled" is the one' in p for p in n2d_check.check(dict(order, order="random"))))
    check("... the line still has to be one of the slide's", any("line 5 is not" in p for p in n2d_check.check(dict(order, order="shuffled"), n_lines=4)))
    lay = {"form": "layers", "say": "x.", "layers": [{"id": "a", "name": "Hardware", "note": "Server, disks and the network switch"},
                                                     {"id": "b", "name": "Program"}], "steps": [{"line": 1}]}
    check("a layer note over 4 words is refused, saying where the rest goes",
          any("note" in p and "slide's line" in p for p in n2d_check.check(lay)), n2d_check.check(lay))


ZONES = {"form": "zones", "say": "Two kinds of operating system.",
         "zones": [{"id": "gp", "name": "General-purpose OS", "things": [{"is": "laptop", "name": "Office laptop"}]},
                   {"id": "ded", "name": "Dedicated OS", "things": [{"is": "controller", "name": "Machine controller"}]}],
         "steps": [{"line": 1}, {"line": 2, "mark": "gp"}, {"line": 3, "mark": "ded"}]}
LINES = {1: "An operating system runs the computer.", 2: "General-purpose OS | Windows, macOS, Linux on an office computer",
         3: "Dedicated OS | built into one machine, such as a controller"}


def test_agree():
    print("the figure's steps against the slide as built")
    check("steps whose things the lines name pass", not n2d_check.agree(ZONES, LINES), n2d_check.agree(ZONES, LINES))
    # IT M01 s05: the fourth line (Updates) was lit with both zones marked - nothing in it names a zone
    s05 = dict(ZONES, steps=ZONES["steps"] + [{"line": 4, "mark": ["gp", "ded"]}])
    got = n2d_check.agree(s05, {**LINES, 4: "Updates | installation of security patches and other software updates"})
    check("a step marking a thing its line shares no word with is named, with the way out",
          len(got) == 1 and "step 4" in got[0] and '"gp"' in got[0] and "change the line" in got[0], got)
    check("... and the same step passes once the line names what it marks (stems: 'dedicated systems' for 'Dedicated OS')",
          not n2d_check.agree(s05, {**LINES, 4: "Updates | general-purpose and dedicated systems are updated differently"}))
    check("a tag counts as what the step marks: its words must meet the line",
          n2d_check.agree(dict(ZONES, steps=[{"line": 1}, {"line": 2, "tag": {"gp": "Users add programs"}}, {"line": 3}]),
                          {**LINES, 2: "Windows runs on every machine"}) != []
          and not n2d_check.agree(dict(ZONES, steps=[{"line": 1}, {"line": 2, "tag": {"gp": "Users add programs"}}, {"line": 3}]),
                                  {**LINES, 2: "Users can add more programs"}))
    # a template change moved the lines: the figure still names 5 lines, the slide has 3
    moved = dict(ZONES, steps=ZONES["steps"] + [{"line": 4}, {"line": 5}])
    got = n2d_check.agree(moved, LINES)
    check("a step whose line the built slide does not have is named (one finding for all of them)",
          len(got) == 1 and "step" in got[0] and "4 (line 4)" in got[0] and "5 (line 5)" in got[0] and "3 lines" in got[0], got)
    # IT M01 s11: the template draws its own three stops and no numbered lines; the figure has five steps
    s11 = dict(ZONES, steps=[{"line": k} for k in range(1, 6)])
    got = n2d_check.agree(s11, {}, 3)
    check("a slide with no numbered lines and a figure naming five is refused, and the stops and steps are said to differ",
          any("no numbered lines" in x for x in got) and any("3 stops" in x and "5 steps" in x for x in got), got)
    check("a template's stops equal to the steps pass", not n2d_check.agree(ZONES, LINES, 3))
    # IT M01 a03: lines 3 and 4 were never lit - Next stopped on them with the figure standing still
    got = n2d_check.agree(dict(ZONES, steps=[{"line": 1}, {"line": 2, "mark": "gp"}]), {**LINES, 4: "Compare."})
    check("a line no step lights is named (a stop where the figure stands still)",
          len(got) == 1 and "lines 3, 4 are lit by no step" in got[0], got)


def test_things():
    print("the things list")
    js = io.open(KIT / "n2d-things.js", encoding="utf-8").read()
    names = set(re.findall(r"^    ([a-z_]+): function", js[js.index("var T = {"):js.index("var ALIAS")], re.M)) - {"question"}
    alias = dict(re.findall(r"'([^']+)': '([a-z_]+)'", js[js.index("var ALIAS"):js.index("function find")]))
    alias.update(re.findall(r"\b([a-z]+): '([a-z_]+)'", js[js.index("var ALIAS"):js.index("function find")]))
    check("things.json names = the pictures n2d-things.js draws", names == set(n2d_check.THINGS["names"]),
          names ^ set(n2d_check.THINGS["names"]))
    check("things.json aliases = n2d-things.js aliases", alias == n2d_check.THINGS["alias"],
          set(alias.items()) ^ set(n2d_check.THINGS["alias"].items()))
    check("every alias names a picture", all(v in names for v in alias.values()))
    plant = ["shore tank", "shore pump", "loading arm", "manifold valve", "liquid header", "cargo tank", "cargo compressor",
             "bog compressor", "vapour header", "condenser", "expansion valve", "spray line"]
    known = lambda w: w in names or w in alias or w.split()[-1] in names or w.split()[-1] in alias
    check("a gas tanker's loading path and reliquefaction cycle name only things the library draws (a cargo compressor, "
          "a loading arm and a header drew a '?')", all(known(w) for w in plant), [w for w in plant if not known(w)])
    small = [m.group(0)[:60] for m in re.finditer(r"<text[^>]*font-size=\"(\d+(?:\.\d+)?)\"[^>]*>[^<]*", js) if float(m.group(1)) < 40]
    check("no picture carries small words: a readout or a port number is drawn, not written (a conning display's \"045°\" "
          "was 12 px on a slide - under the reading floor)", not small, small)


def test_plan():
    print("code chooses the figure")
    cases = [
        ({"title": "Engine-room data: from sensor to shore", "text": "Sensors send readings to controllers.\nThe alarm system gathers them."}, "path"),
        ({"title": "Keep the networks apart", "text": "Segregation stops an incident.\nOT is separate from IT."}, "zones"),
        ({"title": "IT, OT and IoT", "text": "IT refers to data.\nOT controls a process."}, "zones"),
        ({"title": "Worked example: a PC with no network", "text": "No network | Lights first\nRead the port | Dark\nTest the cable | Broken"}, "steps"),
        ({"title": "Ship-to-shore connections", "text": "GEO satellite: wide cover, longer delay.\nMobile network: quick near the coast, out of reach far away."}, "options"),
        ({"title": "Two faults", "text": "Fault A: one PC has no link light.\nFault B: the firewall uplink is dark."}, "path"),
        ({"title": "True or false: a VPN makes the link faster", "text": "A VPN encrypts."}, "none"),
        ({"title": "Explore: which machine runs which job?", "text": "Drag each job to its machine."}, "task"),
        ({"title": "The devices", "text": "Switch - joins devices.", "visual": "A real photograph of a rack."}, "photo"),
        ({"title": "Starting the pump", "text": "Start the pump against the shut discharge valve: pressure builds.\nOpen it: oil flows."}, "scene:pump_line"),
        ({"title": "Crossing", "text": "The other ship is on your starboard side: you give way."}, "scene:crossing"),
        ({"title": "A falling barometer", "text": "1013 hPa at 00:00, 1012 hPa at 03:00.\n1009 hPa at 06:00, 1003 hPa at 09:00."}, "amounts"),
        ({"title": "Everything rests on the layer below", "text": "The program runs on the operating system.\nThe operating system runs on the hardware."}, "layers"),
        ({"title": "The network stack", "text": "Cables carry signals.\nAddresses find the ship."}, "layers"),
        ({"title": "A ransomware morning", "text": "08:10 an attachment is opened.\n09:30 files are encrypted.\n10:05 the alarm is raised."}, "timeline"),
        ({"title": "Timeline of the incident", "text": "The e-mail came first.\nThe files changed later."}, "timeline"),
        ({"title": "Plan, do, check, act", "text": "Plan the change.\nDo it small.\nCheck it.\nAct on it, then round again."}, "cycle"),
        ({"title": "The patch cycle", "text": "Updates are tested, installed and checked every month."}, "cycle"),
        ({"title": "Work breakdown structure", "text": "The refit breaks into hull, engine and safety work."}, "tree"),
        ({"title": "Folders on the shared drive", "text": "Each department has a folder with its own subfolders."}, "tree"),
        ({"title": "Rating the risks", "text": "Each risk is rated by likelihood and impact."}, "matrix"),
        ({"title": "Who does what", "text": "A RACI chart names who is responsible and who is accountable."}, "matrix"),
        ({"title": "The refit schedule", "text": "Each task has a duration.\nThe critical path decides the end date."}, "gantt"),
        ({"title": "Earned value", "text": "Planned value, earned value and actual cost compared week by week."}, "chart"),
        ({"title": "The ECDIS screen", "text": "The chart, the own ship and the alarm panel.", "visual": "A screenshot of the ECDIS with its parts numbered."}, "screen"),
        ({"title": "Where the LNG fuel system sits", "text": "The tank connection space is at the end of the tank.\nThe gas valve unit is outside the engine room."}, "map"),
        ({"title": "Gas to the engine", "text": "LNG flows from the tank to the vaporiser.\nThe gas valve unit shuts it off."}, "scene:fuel_gas"),
    ]
    hull = {"id": "s05", "title": "The hull's double bottom", "text": "The inner bottom sits above the outer one.\nThe space between holds ballast water.",
            "visual_kind": "cutaway", "visual": "A cutaway of the double bottom. Water between the two skins."}
    cases += [(hull, "custom"), (dict(hull, visual_kind="none"), "none")]
    for s, want in cases:
        got = figure_plan.choose(s)["form"]
        check("%s -> %s" % (s["title"], want), got == want, got)
    c = figure_plan.choose(hull)
    check("a planned drawing no form fits is drawn as a custom figure, its brief naming the file, the reason and the steps",
          "custom_figure" in c["writes"] and '"mechanism"' in c["why"] and "cutaway" in c["why"] and figure_plan.starter(hull) is None, c)
    two = figure_plan.kit_candidates([hull, dict(hull, id="s09"), dict(hull, id="s11", visual_kind="none")])
    check("two slides needing the same kind of custom figure are flagged to become a new n2d form", two == {"cutaway": ["s05", "s09"]}, two)
    sys.path.insert(0, str(SKILLS / "course-factory" / "scripts"))
    import figure_why
    page = '<script type="application/json" data-custom-steps>%s</script><script>GB_HOOKS.s05 = {}</script>'
    back = figure_why.custom_problems(page % '[{"line": 3}, {"line": 2}]', "s05")
    check("a custom figure's steps light the slide's lines in order too (it may start on a later line)",
          any("never back" in p for p in back) and not figure_why.custom_problems(page % '[{"line": 2}, {"line": 3}]', "s05"), back)
    st = figure_plan.starter(cases[0][0])
    check("the starter: the form, one step a line, and what the writer writes in _todo",
          st["form"] == "path" and len(st["steps"]) == 2 and "things" in st["_todo"], st)
    check("a photo, a task or no figure has no starter", figure_plan.starter(cases[8][0]) is None and figure_plan.starter(cases[7][0]) is None)
    check("a starter is refused until it is written", n2d_check.check(dict(st, _todo=None)) != [])


# three specs at the sizes a deck's figure panel gives: whole-year ticks, 18 px labels, a stage name clear of its ring
REGRESSION = """async () => { const out = [];
  const mk = (spec, w, h) => { const host = document.createElement('div'); host.style.cssText = 'position:relative;width:' + w + 'px;height:' + h + 'px'; document.body.appendChild(host); return [N2D.mount(host, spec), host]; };
  const box = e => e.getBoundingClientRect();
  const amounts = { form: 'amounts', say: 'Years fall.', x: { name: 'Year' }, y: { name: 'Resistance', unit: 'MOhm' }, limit: { value: 5, name: 'Limit 5' },
    series: [{ name: 'Fan', pts: [[2023, 90], [2024, 75], [2025, 55], [2026, 25]] }], steps: [{ upto: 2023 }, { upto: 2026, span: [2025, 2026], tag: 'Low' }] };
  for (const [w, h] of [[640, 340], [900, 640]]) {
    const [f, host] = mk(amounts, w, h);
    for (let n = 0; n < f.count; n++) {
      f.go(n, true);
      const T = [...host.querySelectorAll('text')].filter(t => t.textContent.trim());
      T.forEach(t => { if (+t.getAttribute('font-size') < 18 && !t.closest('.tz')) out.push('amounts ' + w + ': "' + t.textContent + '" is ' + t.getAttribute('font-size') + ' px'); });
      const years = T.map(t => t.textContent.trim()).filter(s => /^20\\d\\d(\\.\\d+)?$/.test(s));
      years.forEach(s => { if (s.indexOf('.') >= 0) out.push('amounts ' + w + ': tick ' + s + ' is not a whole year'); });
      const lim = T.find(t => t.textContent === 'Limit 5'), lb = lim && box(lim);
      host.querySelectorAll('svg > g[clip-path] path').forEach(p => { for (let d = 0; d < p.getTotalLength(); d += 3) { const q = p.getPointAtLength(d), m = p.getScreenCTM();
        const x = q.x * m.a + m.e, y = q.y * m.d + m.f; if (lb && x > lb.left && x < lb.right && y > lb.top && y < lb.bottom) { out.push('amounts ' + w + ': the limit name is over the line'); break; } } });
      const circle = host.querySelector('svg > circle'), cb = circle && box(circle);
      T.forEach(t => { const b = box(t); if (cb && /^\\d+$/.test(t.textContent.trim()) && !/^20/.test(t.textContent) && b.right > cb.left - 4 && b.left < cb.right && b.bottom > cb.top && b.top < cb.bottom) out.push('amounts ' + w + ': "' + t.textContent + '" touches the point'); });
    }
    host.remove();
  }
  const options = { form: 'options', say: 'A low orbit answers faster.', options: [{ is: 'satellite', name: 'GEO', tone: 'blue' }, { is: 'mast', name: 'Mast', tone: 'violet' }],
    qualities: [{ name: 'Reach', values: [3, 1] }, { name: 'Delay', values: [3, 1], low: true }], steps: [{ show: 1 }, { show: 2 }] };
  for (const [w, h] of [[560, 320], [640, 340]]) {
    const [f, host] = mk(options, w, h);
    f.go(f.count - 1, true);
    [...host.querySelectorAll('text')].forEach(t => { if (t.textContent.trim() && !t.closest('.n2-pic') && +t.getAttribute('font-size') < 18) out.push('options ' + w + ': "' + t.textContent + '" is ' + t.getAttribute('font-size') + ' px'); });
    N2D.audit(f).forEach(x => out.push('options ' + w + ': ' + x));
    host.remove();
  }
  const chart = { form: 'chart', say: 'Tuning settles the loop.', x: { name: 'Time', unit: 's' }, y: { name: 'Process value', unit: '%' }, limit: { value: 60, name: 'Set point' },
    series: [{ id: 'bef', name: 'Before tuning', pts: [[0, 50], [10, 70], [20, 50], [30, 70], [40, 50], [50, 70], [60, 50]] }, { id: 'aft', name: 'After tuning', pts: [[0, 50], [10, 64], [20, 58], [30, 60.5], [40, 60], [50, 60], [60, 60]] }],
    steps: [{ line: 1, show: 1, upto: 30 }, { line: 2, show: 1 }, { line: 3, show: 2, upto: 30 }, { line: 4, show: 2 }] };
  { const [f, host] = mk(chart, 900, 560), seen = [];
    for (let n = 0; n < f.count; n++) {
      f.go(n, true); await new Promise(r => setTimeout(r, 1800));
      [...host.querySelectorAll('text')].forEach(t => { if (+t.getAttribute('font-size') < 18 && !t.closest('.tz')) out.push('chart: "' + t.textContent + '" is ' + t.getAttribute('font-size') + ' px'); });
      const sig = [...host.querySelectorAll('clipPath rect')].map(r => Math.round(+r.getAttribute('width'))).join(',') + '|' + [...host.querySelectorAll('svg > g.tc')].map(g => g.style.opacity).join(',');
      if (seen.includes(sig)) out.push('chart: stop ' + (n + 1) + ' looks the same as an earlier stop');
      seen.push(sig);
    }
    const lim = [...host.querySelectorAll('text')].find(t => t.textContent === 'Set point'), lb = lim && box(lim);
    host.querySelectorAll('svg > g.tc path').forEach(p => { for (let d = 0; d < p.getTotalLength(); d += 3) { const q = p.getPointAtLength(d), m = p.getScreenCTM();
      const x = q.x * m.a + m.e, y = q.y * m.d + m.f; if (lb && x > lb.left && x < lb.right && y > lb.top && y < lb.bottom) { out.push('chart: the limit name is over a line'); break; } } });
    host.remove(); }
  const gantt = { form: 'gantt', say: 'The plan on a calendar.', unit: 'week',
    tasks: [{ id: 'ins', name: 'Insulation tests', days: 2 }, { id: 'cb', name: 'Breaker protection test', days: 3 },
      { id: 'haz', name: 'Hazardous-area check', days: 1, after: 'ins' }, { id: 'rec', name: 'Records file updated', days: 1, after: ['cb', 'haz'] },
      { id: 'sv', name: 'Survey', milestone: true, after: 'rec' }],
    steps: [{ line: 1, upto: 2 }, { line: 2, upto: 4 }, { line: 3, upto: 5 }, { line: 4, critical: true }] };
  for (const [w, h] of [[640, 340], [1100, 420]]) {
    const [f, host] = mk(gantt, w, h);
    for (let n = 0; n < f.count; n++) {
      f.go(n, true); await new Promise(r => setTimeout(r, 800));
      [...host.querySelectorAll('text')].forEach(t => { if (t.textContent && +t.getAttribute('font-size') < 18 && !t.closest('.tz')) out.push('gantt ' + w + ': "' + t.textContent + '" is ' + t.getAttribute('font-size') + ' px'); });
      [...host.querySelectorAll('text')].filter(t => / wk$/.test(t.textContent)).forEach(t => { const b = box(t);
        host.querySelectorAll('path:not([data-may-overlap])').forEach(p => { const q = box(p);
          if (q.right > b.left - 8 && q.left < b.right + 8 && q.bottom > b.top - 8 && q.top < b.bottom + 8) out.push('gantt ' + w + ': a line runs through the zone of "' + t.textContent + '"'); }); });
    }
    host.remove(); }
  const tree = { form: 'tree', say: 'Four areas.', root: { name: 'Motor fault', is: 'engine', parts: [
    { id: 'su', name: 'Mains', is: 'socket', parts: [{ name: 'Voltages' }, { name: 'Unbalance' }] }, { id: 'st', name: 'Starter', is: 'controller', parts: [{ name: 'Contacts' }] }, { id: 'mo', name: 'Motor', is: 'tester', parts: [{ name: 'Winding' }] }] },
    steps: [{ line: 1, show: 2, mark: 'su' }, { line: 2, mark: 'st' }, { line: 3, show: 3, mark: 'mo' }] };
  { const [f, host] = mk(tree, 1000, 600);
    for (let n = 0; n < f.count; n++) {
      f.go(n, true); await new Promise(r => setTimeout(r, 800));
      host.querySelectorAll('rect.tc').forEach(r => { if (!(parseFloat(getComputedStyle(r).strokeWidth) > 0)) return; const rb = box(r);
        [...host.querySelectorAll('g.tr text')].forEach(t => { const b = box(t); if (b.width && b.left > rb.left - 2 && b.right < rb.right + 2 && b.top > rb.top - 2 && b.bottom < rb.bottom + 2 && Math.min(b.left - rb.left, rb.right - b.right, b.top - rb.top, rb.bottom - b.bottom) < 8) out.push('tree: "' + t.textContent + '" touches the ring that marks it'); }); });
    }
    host.remove(); }
  const stepsSpec = { form: 'steps', say: 'Five steps.', steps: [1, 2, 3, 4, 5].map(i => ({ is: 'valve', do: 'Open valve ' + i })) };
  for (const [w, h] of [[900, 640], [520, 440], [420, 400]]) {
    const [f, host] = mk(stepsSpec, w, h); f.go(0, true);
    [...host.querySelectorAll('text')].forEach(t => { if (/^Step /.test(t.textContent) && +t.getAttribute('font-size') < 18) out.push('steps ' + w + ': "' + t.textContent + '" is ' + t.getAttribute('font-size') + ' px'); });
    host.remove();
  }
  const cycle = { form: 'cycle', say: 'A loop.', stages: ['Plan', 'Evidence', 'Review', 'Act'].map((n, i) => ({ id: 's' + i, name: n, is: 'valve' })), steps: [{ at: 's0' }, { at: 's1' }] };
  for (const [w, h] of [[900, 640], [620, 420]]) {
    const [f, host] = mk(cycle, w, h); f.go(0, true);
    const rings = [...host.querySelectorAll('circle.tc')].map(c => box(c));
    const ink = [...host.querySelectorAll('text')].filter(t => ['Plan', 'Evidence', 'Review', 'Act'].indexOf(t.textContent.trim()) >= 0);
    ink.forEach(t => { const b = box(t), hh = (b.bottom - b.top) * 0.18;
      rings.forEach(r => { const r0 = (r.right - r.left) / 2 + 2, cx = (r.left + r.right) / 2, cy = (r.top + r.bottom) / 2;
        const nx = Math.max(b.left, Math.min(cx, b.right)), ny = Math.max(b.top + hh, Math.min(cy, b.bottom - hh));
        if (Math.hypot(nx - cx, ny - cy) < r0 + 2) out.push('cycle ' + w + ': "' + t.textContent + '" touches a ring'); }); });
    host.remove();
  }
  { const dark = document.createElement('div'); dark.style.cssText = 'background:#0a2463;padding:0'; document.body.appendChild(dark);
    const host = document.createElement('div'); host.style.cssText = 'position:relative;width:500px;height:300px'; dark.appendChild(host);
    N2D.mount(host, cycle);
    const first = host.querySelector('svg').firstChild;
    if (!(first && first.tagName === 'rect' && first.getAttribute('fill').toLowerCase() === '#ffffff')) out.push('a figure on a dark ground brings no light panel');
    const lit = document.createElement('div'); lit.style.cssText = 'background:#fff'; document.body.appendChild(lit);
    const h2 = document.createElement('div'); h2.style.cssText = 'position:relative;width:500px;height:300px'; lit.appendChild(h2); N2D.mount(h2, cycle);
    if (h2.querySelector('svg').firstChild.tagName === 'rect' && h2.querySelector('svg').firstChild.getAttribute('fill') === '#FFFFFF') out.push('a figure on a light ground got a panel it does not need');
    dark.remove(); lit.remove(); }
  { const fail = { form: 'path', say: 'A fault.', things: [{ id: 'a', is: 'controller', name: 'CPU' }, { id: 'b', is: 'controller', name: 'Card' }], links: ['a>b'], steps: [{ go: 'a>b' }, { fail: 'b' }] };
    const [f, host] = mk(fail, 500, 300); f.go(1, true);
    const gs = [...host.querySelectorAll('g.tc')];
    if (!gs.some(g => g.style.filter === 'grayscale(1)')) out.push('a failed thing is not greyed');
    if (gs.some(g => g.style.filter === 'grayscale(1)' && g.style.opacity !== '' && +g.style.opacity < 1)) out.push('a failed thing is faded instead of greyed at full strength');
    host.remove(); }
  const lumOf = h => { const n = parseInt(h.slice(1), 16); return [n >> 16, (n >> 8) & 255, n & 255].map(v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }).reduce((a, v, i) => a + v * [0.2126, 0.7152, 0.0722][i], 0); };
  { const [f, host] = mk(cycle, 620, 420); f.go(0, true);
    host.querySelectorAll('path.td').forEach(p => { const c = p.getAttribute('stroke'); if (/^#[0-9a-f]{6}$/i.test(c) && (lumOf('#66768F') + 0.05) / (lumOf(c) + 0.05) < 3) out.push('cycle: lit line ' + c + ' is under 3 : 1 on its track'); });
    host.remove(); }
  const loop = { form: 'path', say: 'A loop.', things: [['ps', 'socket', '24 V supply'], ['cb', 'cable', 'Field cable'], ['tr', 'sensor', 'Transmitter'], ['ic', 'controller', 'Input card'], ['hm', 'screen', 'HMI']].map(a => ({ id: a[0], is: a[1], name: a[2] })),
    links: ['ps>cb>tr>ic>hm'], steps: [{ go: 'ps>cb', tag: { cb: 'Measure 24 V' } }, { go: 'tr>ic>hm', tag: { ic: 'Simulate 4, 20 mA' } }] };
  const lim = { form: 'amounts', say: 'Years fall.', x: { name: 'Year' }, y: { name: 'Resistance', unit: 'MOhm' }, limit: { value: 5, name: 'Limit of 5 MOhm' },
    series: [{ name: 'Fan', pts: [[2023, 90], [2024, 75], [2025, 55], [2026, 25]] }], steps: [{ upto: 2023 }, { upto: 2026, span: [2025, 2026], tag: 'Still above' }] };
  for (const [name, spec, sizes] of [['path', loop, [[313, 226], [400, 291], [313, 291]]], ['amounts', lim, [[400, 291], [313, 291], [460, 300]]]]) {
    for (const [w, h] of sizes) {
      const [f, host] = mk(spec, w, h);
      for (let n = 0; n < f.count; n++) {
        f.go(n, true); await new Promise(r => setTimeout(r, 450));
        N2D.audit(f).forEach(x => out.push(name + ' ' + w + 'x' + h + ' step ' + (n + 1) + ': ' + x));
        [...host.querySelectorAll('text')].forEach(t => { if (t.textContent.trim() && !t.closest('.n2-pic') && +t.getAttribute('font-size') < 18) out.push(name + ' ' + w + 'x' + h + ': "' + t.textContent + '" is ' + t.getAttribute('font-size') + ' px'); });
      }
      host.remove();
    }
  }
  { const chain = { form: 'path', say: 'A chain.', things: [['a', 'sensor', 'Sensor'], ['b', 'controller', 'Controller'], ['c', 'valve', 'Valve']].map(a => ({ id: a[0], is: a[1], name: a[2] })),
      links: ['a>b>c'], steps: [{ go: 'a>b' }, { go: 'b>c' }] };
    const [f, host] = mk(chain, 480, 300);
    const rings = n => { f.go(n, true); return [...host.querySelectorAll('circle')].map(c => c.getAttribute('stroke-width')).join(','); };
    const r0 = rings(0), r1 = rings(1);
    if (r0 === r1) out.push('a path step that sends along a link shows nothing new: the thing it reaches is not ringed');
    host.remove(); }
  { const host = document.createElement('div'); host.style.cssText = 'position:relative;width:600px;height:300px'; document.body.appendChild(host);
    const sec = document.createElement('section'); sec.style.cssText = 'position:relative;width:600px;height:300px'; document.body.appendChild(sec); sec.appendChild(host); host.remove(); sec.appendChild(host);
    const cap = document.createElement('div'); cap.className = 'cap'; cap.style.cssText = 'position:absolute;left:0;top:60px;width:200px;height:180px;z-index:2'; sec.appendChild(cap);
    const tl = { form: 'timeline', unit: 'min', say: 'A gap.', events: [{ id: 'a', at: '0', is: 'detector', name: 'Alarm' }, { id: 'b', at: '10', is: 'cable', name: 'Fire' }], steps: [{ upto: 1 }, { upto: 2, gap: ['a', 'b'] }] };
    const f = N2D.mount(host, tl); f.go(1, true);
    const inner = host.querySelector('svg svg'), c = cap.getBoundingClientRect();
    if (!inner || inner.getBoundingClientRect().left < c.right) out.push('a figure under a caption card is not kept clear of it');
    sec.remove(); }
  return out; }"""

# fractional data on both chart forms: the y ticks are distinct, the reading keeps its decimals, the limit's name is off the points
# a screen form on a tall page (IGF M08 s01b, s01d): the numbers in the callout badges are 18 px or more and clear of their
# circle's edge, and the credit line stands clear of every rect (the picture's frame)
SCREEN_TALL = """async () => { const out = [];
  const img = 'data:image/svg+xml,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="700" height="1000"><rect width="700" height="1000" fill="#eee"/></svg>');
  const spec = { form: 'screen', say: 'A page.', img: img, credit: 'Source: the cargo safety data sheet, page 1 of 16',
    callouts: [{ at: [0.2, 0.1], name: 'Product name' }, { at: [0.5, 0.3], name: 'Hazard statements', note: 'Section 2' }, { at: [0.3, 0.55], name: 'First aid' },
      { at: [0.7, 0.8], name: 'Storage', note: 'Section 7' }],
    steps: [{ line: 1, show: 1 }, { line: 2, show: 2 }, { line: 3, show: 3 }, { line: 4, show: 4 }] };
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  for (const [w, h] of [[760, 620], [900, 540], [420, 700], [1000, 640]]) {
    for (const credit of [true, false]) {
      const host = document.createElement('div'); host.style.cssText = 'position:relative;width:' + w + 'px;height:' + h + 'px'; document.body.appendChild(host);
      const f = N2D.mount(host, credit ? spec : Object.assign({}, spec, { credit: undefined }));
      await sleep(500); f.go(f.count - 1, true); await sleep(500);
      const tag = 'screen ' + w + 'x' + h + (credit ? '' : ' no credit');
      [...host.querySelectorAll('text')].filter(t => /^[0-9]$/.test(t.textContent.trim())).forEach(t => {
        const px = +t.getAttribute('font-size'), c = t.parentNode.querySelector('circle'), r = t.getBoundingClientRect(), k = c.getBoundingClientRect();
        if (px < 18) out.push(tag + ': badge number ' + t.textContent + ' is ' + px + ' px');
        const cx = (k.left + k.right) / 2, cy = (k.top + k.bottom) / 2, rad = (k.right - k.left) / 2;
        const far = Math.max(...[[r.left, r.top + r.height * 0.2], [r.right, r.top + r.height * 0.2], [r.left, r.bottom - r.height * 0.2], [r.right, r.bottom - r.height * 0.2]].map(p => Math.hypot(p[0] - cx, p[1] - cy)));
        if (far > rad - 1) out.push(tag + ': badge number ' + t.textContent + ' touches its circle\\'s edge (' + far.toFixed(1) + ' of ' + rad.toFixed(1) + ')');
      });
      const cr = [...host.querySelectorAll('text')].find(t => t.textContent.indexOf('Source') === 0);
      if (credit && !cr) out.push(tag + ': no credit line');
      if (cr) {
        if (+cr.getAttribute('font-size') < 18) out.push(tag + ': the credit is ' + cr.getAttribute('font-size') + ' px');
        const r = cr.getBoundingClientRect();
        [...host.querySelectorAll('rect')].filter(x => !x.hasAttribute('data-kit-fills') && x.getAttribute('fill') !== '#FFFFFF' && getComputedStyle(x).opacity !== '0').forEach(x => {
          const k = x.getBoundingClientRect(), w2 = Math.min(r.right, k.right) - Math.max(r.left, k.left), h2 = Math.min(r.bottom, k.bottom) - Math.max(r.top, k.top);
          if (w2 > 0 && h2 > 0) out.push(tag + ': the credit line is printed over a rect (' + h2.toFixed(1) + ' px)');
        });
      }
      host.remove();
    }
  }
  return out; }"""

TICKS = """async () => { const out = [];
  const mk = (spec, w, h) => { const host = document.createElement('div'); host.style.cssText = 'position:relative;width:' + w + 'px;height:' + h + 'px'; document.body.appendChild(host); return [N2D.mount(host, spec), host]; };
  const yTicks = host => [...host.querySelectorAll('text[text-anchor="end"]')].map(t => t.textContent.trim()).filter(t => /^-?[0-9.]+$/.test(t));
  const specs = [
    ['amounts', { form: 'amounts', say: 'A trip.', x: { name: 'PSM' }, y: { name: 'Trip time', unit: 's' }, limit: { value: 0.3, name: 'Limit' },
      series: [{ name: 'Relay', pts: [[1, 1.2], [2, 0.6], [5, 0.3], [10, 0.15]] }], steps: [{ upto: 10 }] }],
    ['amounts', { form: 'amounts', say: 'A rise.', x: { name: 'Min' }, y: { name: 'Temp', unit: 'C' },
      series: [{ name: 'T', pts: [[0, 60.2], [5, 60.6], [10, 61.3]] }], steps: [{ upto: 10 }] }],
    ['chart', { form: 'chart', say: 'Two.', x: { name: 'Min' }, y: { name: 'Temp', unit: 'C' }, limit: { value: 60.8, name: 'Set point' },
      series: [{ id: 'a', name: 'PV', pts: [[0, 60.1], [5, 60.5], [10, 60.8]] }, { id: 'b', name: 'SP', pts: [[0, 60.8], [10, 60.8]] }], steps: [{ upto: 10 }] }]];
  for (const [kind, spec] of specs) {
    const [f, host] = mk(spec, 640, 340); f.go(f.count - 1, true); await new Promise(r => setTimeout(r, 120));
    const t = yTicks(host);
    if (new Set(t).size !== t.length) out.push(kind + ': y ticks repeat: ' + t.join(', '));
    const rd = [...host.querySelectorAll('text')].map(x => x.textContent.trim()).filter(x => /^[0-9.]+ (s|C)$/.test(x));
    if (rd.some(x => /^0 /.test(x))) out.push(kind + ': a reading shows 0: ' + rd.join(', '));
    if (kind === 'chart') {
      const lim = [...host.querySelectorAll('text')].find(x => x.textContent.trim() === 'Set point');
      const lr = lim && lim.getBoundingClientRect();
      host.querySelectorAll('circle').forEach(c => { const r = c.getBoundingClientRect(), cr = +c.getAttribute('r');
        if (lr && r.width < 20 && Math.min(r.right, lr.right) - Math.max(r.left, lr.left) > 1 && Math.min(r.bottom, lr.bottom) - Math.max(r.top, lr.top) > 1) out.push('the limit name lies on a point circle'); });
    }
    host.remove();
  }
  return out; }"""

# SCMA M12 s06: a control rung cut at Stop and at the overload - the "!" badges are shown by the thing at the cut only
RUNG = """async () => { const out = [];
  const host = document.createElement('div'); host.style.cssText = 'position:relative;width:900px;height:420px'; document.body.appendChild(host);
  const spec = { form: 'path', say: 'A rung opens.', things: [{ id: 'r', is: 'socket', name: 'Supply' }, { id: 'p', is: 'stop_button', name: 'Stop' },
    { id: 's', is: 'start_button', name: 'Start' }, { id: 'o', is: 'sensor', name: 'Overload' }, { id: 'c', is: 'controller', name: 'Coil' }],
    links: ['r>p>s>o>c'], steps: [{ line: 1, go: 'r>p>s>o>c' }, { line: 2, cut: 'p>s', tag: { p: 'Opens' } }] };
  const f = N2D.mount(host, spec); f.go(1, true); await new Promise(r => setTimeout(r, 300));
  const shown = [...host.querySelectorAll('g.tz')].filter(g => g.querySelector(':scope > circle') && g.querySelector(':scope > rect') && g.style.opacity === '1' && g.style.transform === 'scale(1)');
  if (shown.length !== 1) out.push('a cut at Stop shows ' + shown.length + ' "!" badges, not 1');
  host.remove();
  for (const k of ['battery', 'dial_gauge', 'terminal_box', 'type_plate', 'stop_button', 'start_button']) {
    if (!N2THINGS.has(k) || N2THINGS.draw(k, '#1F78C8').length < 80) out.push(k + ' is not drawn');
  }
  const bat = N2THINGS.draw('battery', '#1F78C8');
  if (!/M19 25 h12 M25 19 v12/.test(bat) || !/M69 25 h12/.test(bat) || (bat.match(/<rect/g) || []).length < 8) out.push('the battery lacks its + and - posts or its cells');
  if (N2THINGS.draw('stop_button', '#1F78C8') === N2THINGS.draw('start_button', '#1F78C8')) out.push('Stop and Start are drawn alike');
  return out; }"""

AUDIT ="""async () => { const out = []; const F = window.__demos.figs();
  for (let i = 0; i < F.length; i++) { const f = F[i];
    for (let n = 0; n < f.count; n++) { f.go(n, true); await new Promise(r => setTimeout(r, 40));
      N2D.audit(f).forEach(x => out.push(window.N2D_DEMOS[i].title + ' step ' + (n + 1) + ': ' + x)); } }
  return out; }"""

# every step settled with no motion, then Next: a ring set to 0 or a lit line sent back to its full length must already
# read so - a transition would still show the old value (a ring shrinking, a lit line sliding back along its path)
HIGHLIGHT_OFF = """() => { const out = []; const F = window.__demos.figs(), calm = document.createElement('style');
  calm.textContent = '.n2 *{transition:none!important}';
  for (let i = 0; i < F.length; i++) { const f = F[i];
    for (let n = 0; n < f.count - 1; n++) {
      document.head.appendChild(calm); f.go(n, true); f.host.getBoundingClientRect(); calm.remove(); f.host.getBoundingClientRect();
      f.go(n + 1);
      f.host.querySelectorAll('circle.tc[fill="none"], rect.tc[fill="none"]').forEach(r => {
        if (r.getAttribute('stroke-width') === '0' && parseFloat(getComputedStyle(r).strokeWidth) > 0.01)
          out.push(window.N2D_DEMOS[i].title + ' step ' + (n + 2) + ': a ring fades out'); });
      f.host.querySelectorAll('path.td').forEach(p => {
        const len = parseFloat(p.getAttribute('stroke-dasharray')), to = parseFloat(p.style.strokeDashoffset);
        if (to && Math.abs(to - len) < 0.5 && Math.abs(parseFloat(getComputedStyle(p).strokeDashoffset) - to) > 0.5)
          out.push(window.N2D_DEMOS[i].title + ' step ' + (n + 2) + ': a lit line slides back'); });
    } }
  return out; }"""

# the path form's two layout faults: a cut mark on a thing's name, and two arrowheads meeting at one point (links that
# join before a thing share one line and one arrowhead) - checked on every demo at every step, with no motion
MARKS = """() => { const out = []; const F = window.__demos.figs(), calm = document.createElement('style');
  calm.textContent = '.n2 *{transition:none!important}'; document.head.appendChild(calm);
  const seen = (e, host) => { let o = 1; for (let x = e; x && x !== host; x = x.parentNode) { const cs = getComputedStyle(x);
    if (cs.display === 'none') return 0; o *= +cs.opacity; if (/^matrix\\(0,/.test(cs.transform)) return 0; } return o; };
  for (let i = 0; i < F.length; i++) { const f = F[i];
    for (let n = 0; n < f.count; n++) { f.go(n, true); f.host.getBoundingClientRect();
      const words = [...f.host.querySelectorAll('text')].filter(t => t.textContent.trim() && !t.closest('.n2-pic') && seen(t, f.host) > 0.5)
        .map(t => { const r = t.getBoundingClientRect(), ih = r.height * 0.18; return {w: t.textContent.trim().slice(0, 24), x: r.left, y: r.top + ih, x2: r.right, y2: r.bottom - ih}; });
      f.host.querySelectorAll('.n2-cut').forEach(c => { if (seen(c, f.host) < 0.5) return; const r = c.getBoundingClientRect();
        words.forEach(w => { if (Math.min(r.right, w.x2) - Math.max(r.left, w.x) > 1 && Math.min(r.bottom, w.y2) - Math.max(r.top, w.y) > 1)
          out.push(window.N2D_DEMOS[i].title + ' step ' + (n + 1) + ': a cut mark on "' + w.w + '"'); }); });
      const tips = [...f.host.querySelectorAll('.n2-head')].filter(h => seen(h, f.host) > 0.5).map(h => h.getAttribute('data-tip').split(' ').map(Number));
      for (let a = 0; a < tips.length; a++) for (let b = a + 1; b < tips.length; b++)
        if (Math.hypot(tips[a][0] - tips[b][0], tips[a][1] - tips[b][1]) < 3) out.push(window.N2D_DEMOS[i].title + ' step ' + (n + 1) + ': two arrowheads at one point');
    } }
  calm.remove(); return out; }"""

# audit_contrast.js on each demo figure at its last step (a deck judges a stepping slide there), on the ground given
CONTRAST = """async (ground) => {
  const out = [], figs = window.__demos.figs(), cards = document.querySelectorAll('section.card');
  const calm = document.createElement('style'); calm.textContent = '.n2 *{transition:none!important}'; document.head.appendChild(calm);
  for (let i = 0; i < figs.length; i++) {
    const host = cards[i].querySelector('.host'); host.style.background = ground; host.scrollIntoView({block: 'center'});
    figs[i].go(figs[i].count - 1, true);
    await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
    AuditContrast.one(host).low.forEach(x => out.push(cards[i].querySelector('h2').textContent + ': ' + x.what + ' ' + x.sel +
      ' ' + x.colour + ' on ' + x.ground + ' ' + x.ratio + (x.txt ? ' "' + x.txt + '"' : '')));
  }
  calm.remove(); return out; }"""

DECK = """<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="%s">
<section class="slide" id="s01"><ul><li data-i="1">One</li><li data-i="2">Two</li></ul><div style="width:800px;height:500px" data-n2d="#n2-s01"></div>
<script type="application/json" id="n2-s01">%s</script></section>
<script src="%s"></script><script src="%s"></script>"""


NARROW = """<!DOCTYPE html><html><head><meta charset="utf-8"><link rel="stylesheet" href="%s">
<style>.host{position:relative;background:#F6F8FB;display:inline-block;margin:4px}</style></head><body><div id="h"></div>
<script src="%s"></script><script src="%s"></script><script>
var PATH = {form: "path", say: "Cargo flows from the shore tank to the cargo tank.",
  things: [{id: "st", is: "tank", name: "Shore tank"}, {id: "sp", is: "pump", name: "Shore pump"}, {id: "la", is: "loading arm", name: "Loading arm"},
           {id: "mv", is: "valve", name: "Manifold valve"}, {id: "lh", is: "pipe", name: "Liquid header"}, {id: "ct", is: "tank", name: "Cargo tank"}],
  steps: [{line: 1, go: "st>sp>la"}, {line: 2, go: "la>mv>lh"}, {line: 3, go: "lh>ct", tag: {ct: "Filling"}}]};
var STACK = {form: "path", say: "Four things with no link.", things: PATH.things.slice(0, 4), steps: [{line: 1, mark: "st"}]};
var CYCLE = {form: "cycle", say: "Boil-off vapour goes round.", centre: "Cargo",
  stages: [{id: "tank", is: "tank", name: "Cargo tank"}, {id: "comp", is: "compressor", name: "Cargo compressor"},
           {id: "cond", is: "condenser", name: "Condenser"}, {id: "valve", is: "valve", name: "Expansion valve"}],
  steps: [{line: 1, at: "tank"}, {line: 2, at: "comp"}, {line: 3, at: "cond"}, {line: 4, round: true}]};
var CHART = {form: "chart", say: "The vapour pressure of propane rises with temperature.", x: {name: "Cargo temperature", unit: "C"},
  y: {name: "Vapour pressure", unit: "bar abs"}, series: [{id: "c3", name: "Propane", short: "C3", pts: [[-42, 1.0], [-20, 2.4], [0, 4.7], [20, 8.4], [40, 13.7]]},
  {id: "c4", name: "Butane", short: "C4", pts: [[-0.5, 1.0], [20, 2.1], [40, 3.8]]}], steps: [{line: 1, show: 1}, {line: 2, show: 2}]};
window.SIZES = [[420, 700], [360, 640], [560, 420], [900, 540], [900, 560], [1600, 900]]; window.FIGS = [];
SIZES.forEach(function (z) { [PATH, STACK, CYCLE, CHART].forEach(function (sp) {
  var h = document.createElement('div'); h.className = 'host'; h.style.width = z[0] + 'px'; h.style.height = z[1] + 'px';
  document.getElementById('h').appendChild(h); var f = N2D.mount(h, JSON.parse(JSON.stringify(sp))); f.go(f.count - 1, true);
  FIGS.push({host: h, spec: sp, size: z}); }); });
</script></body></html>"""
NARROW_AUDIT = """() => { var out = []; FIGS.forEach(function (f) {
  var svg = f.host.querySelector('svg'), at = f.spec.form + ' ' + f.size.join('x') + ': ';
  if (!svg) { out.push(at + 'not drawn'); return; }
  var pics = [].slice.call(svg.querySelectorAll('circle')).filter(function (c) { return +c.getAttribute('r') > 15 && c.getAttribute('fill') !== 'none'; }).map(function (c) { return c.getBoundingClientRect(); });
  var hr = f.host.getBoundingClientRect();
  [].slice.call(svg.querySelectorAll('text')).filter(function (t) { return !t.closest('[data-may-overlap]') && t.textContent.trim().length > 1; }).forEach(function (t) {
    var b = t.getBoundingClientRect();
    pics.forEach(function (d) { if (Math.min(b.right, d.right) - Math.max(b.left, d.left) > 2 && Math.min(b.bottom, d.bottom) - Math.max(b.top, d.top) > 2) out.push(at + '"' + t.textContent + '" over a picture'); });
    if (b.left < hr.left - 1 || b.right > hr.right + 1 || b.top < hr.top - 1 || b.bottom > hr.bottom + 1) out.push(at + '"' + t.textContent + '" outside the box');
  });
  if (f.spec === PATH && svg.querySelectorAll('path.tc').length < 5) out.push(at + 'the links of its steps are not drawn');
  var T = [].slice.call(svg.querySelectorAll('text')).filter(function (t) { return !t.closest('[data-may-overlap]') && t.textContent.trim(); }).map(function (t) { return [t.textContent, t.getBoundingClientRect()]; });
  T.forEach(function (a, i) { T.slice(i + 1).forEach(function (b) { if (Math.min(a[1].right, b[1].right) - Math.max(a[1].left, b[1].left) > 2 && Math.min(a[1].bottom, b[1].bottom) - Math.max(a[1].top, b[1].top) > 2) out.push(at + '"' + a[0] + '" over "' + b[0] + '"'); }); });
}); return out; }"""


CONNECT = """<!DOCTYPE html><html><head><meta charset="utf-8"><link rel="stylesheet" href="%s">
<style>.host{position:relative;background:#F6F8FB;display:inline-block;margin:4px}</style></head><body><div id="h"></div>
<script src="%s"></script><script src="%s"></script><script>
function P(things, links) { return {form: "path", say: "A path.", things: things.map(function (t) { return {id: t[0], is: t[1], name: t[2]}; }), links: links, steps: [{line: 1}]}; }
window.SPECS = {
  "decision with a labelled link": P([["s", "document", "Data sheets, chart"], ["d", "decision", "Compatible?"], ["t", "tank", "Next cargo in"]], ["s>d", "d>t:Yes"]),
  "labelled link between two columns": P([["a", "tank", "Shore tank"], ["b", "pump", "Shore pump"]], ["a>b:Open"]),
  "elbow into a notice board": P([["d", "document", "Cargo information"], ["c", "person", "Cargo crew"], ["o", "manager", "Responsible officer"], ["b", "plan", "Notice board"]], ["d>c", "d>o>b"]),
  "refinery": P([["r", "cooler", "Refinery"], ["n", "pipe", "Natural gas stream"], ["l", "tank", "LPG"], ["c", "engine", "Cracker"], ["e", "tank", "Ethylene (LEG)"]], ["r>l", "n>l", "l>c>e"]),
  "two chains": P([["s1", "sensor", "Alarm sensor"], ["al", "screen", "High-level alarm"], ["s2", "sensor", "Second sensor"], ["v", "valve", "Filling valve"], ["tk", "tank", "Tank filling"]], ["s1>al", "s2>v>tk"]),
  "additive": P([["d", "document", "Shipper's permission"], ["p", "pump", "Additive added"], ["t", "tank", "Cargo tank"], ["c", "calendar", "Date additive added"]], ["d>p>t", "c>t"]),
  "emergency": P([["e", "detector", "Emergency: alarm raised"], ["d", "person", "Duty Officer informs"], ["m", "manager", "Cargo Officer, Master"]], ["e>d", "d>m"]),
  "manifold": P([["h", "pipe", "Shore hose"], ["v", "valve", "Manifold valve"], ["e", "valve", "ESD valve"], ["t", "tank", "Cargo tank"], ["g", "dial_gauge", "Level gauge"], ["b", "valve", "Unused connection"]], ["h>v>e>t", "t>g", "v>b"])
};
window.SIZES = [[360, 640], [420, 700], [560, 420], [900, 540], [1173, 500], [1600, 900]]; window.FIGS = [];
Object.keys(SPECS).forEach(function (k) { SIZES.forEach(function (z) {
  var h = document.createElement('div'); h.className = 'host'; h.style.width = z[0] + 'px'; h.style.height = z[1] + 'px';
  document.getElementById('h').appendChild(h); var f = N2D.mount(h, JSON.parse(JSON.stringify(SPECS[k]))); f.go(f.count - 1, true);
  FIGS.push({fig: f, name: k, size: z}); }); });
</script></body></html>"""
CONNECT_AUDIT = """() => { var out = [];
  function hit(a, b) { return Math.min(a.x1, b.x1) - Math.max(a.x0, b.x0) > 1 && Math.min(a.y1, b.y1) - Math.max(a.y0, b.y0) > 1; }
  FIGS.forEach(function (F) {
    var at = F.name + ' ' + F.size.join('x') + ': ', g = F.fig.geo();
    if (!g) { out.push(at + 'not drawn'); return; }
    g.links.forEach(function (l) {
      var p = l.pts, n = p.length, w = at + 'link ' + l.key;
      if (l.label) g.nodes.forEach(function (u) {
        if (hit(l.label, u.ring)) out.push(w + ': its label lies on the circle of ' + u.id);
        if (hit(l.label, u.name)) out.push(w + ': its label lies on the name of ' + u.id);
      });
      var ends = l.key.split('>');      /* a line crosses no circle and no name, but the circles it joins */
      for (var i = 1; i < n && F.size[0] >= 900; i++) {      /* in a box narrower than a deck's, a five-column figure has no room to route clear */
        var len = Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]), bad = null;
        for (var s = 0; s <= len && !bad; s += 2) {
          var x = p[i - 1][0] + (p[i][0] - p[i - 1][0]) * s / (len || 1), y = p[i - 1][1] + (p[i][1] - p[i - 1][1]) * s / (len || 1);
          g.nodes.forEach(function (u) {
            [[u.ring, ends.indexOf(u.id) < 0], [u.name, true]].forEach(function (z) {
              if (z[1] && x > z[0].x0 + 1.5 && x < z[0].x1 - 1.5 && y > z[0].y0 + 1.5 && y < z[0].y1 - 1.5) bad = (z[0] === u.ring ? 'the circle' : 'the name') + ' of ' + u.id;
            });
          });
        }
        if (bad) { out.push(w + ': a line runs through ' + bad); break; }
      }
      if (!l.head || n < 3) return;
      var last = Math.hypot(p[n - 1][0] - p[n - 2][0], p[n - 1][1] - p[n - 2][1]);
      if (Math.abs(p[n - 1][1] - p[n - 2][1]) < 0.5 && Math.abs(p[n - 2][0] - p[n - 3][0]) < 0.5) {      /* an elbow: its last leg is the horizontal one */
        if (p[n - 1][0] <= p[n - 2][0] || last < g.ah - 0.5) out.push(w + ': the final horizontal leg is ' + (p[n - 1][0] - p[n - 2][0]).toFixed(1) + ' px, an arrowhead is ' + g.ah.toFixed(1) + ' px');
      }
      var q = p[n - 1], a = Math.atan2(q[1] - p[n - 2][1], q[0] - p[n - 2][0]), hb = {x0: Math.min(q[0], q[0] + Math.cos(a) * g.ah) - g.ah * 0.75, x1: Math.max(q[0], q[0] + Math.cos(a) * g.ah) + g.ah * 0.75,
        y0: Math.min(q[1], q[1] + Math.sin(a) * g.ah) - g.ah * 0.75, y1: Math.max(q[1], q[1] + Math.sin(a) * g.ah) + g.ah * 0.75};
      g.nodes.forEach(function (u) { if (hit(hb, u.name)) out.push(w + ': its arrowhead touches the name of ' + u.id); });
    });
  }); return out; }"""


OPTSTEPS = """<!DOCTYPE html><html><head><meta charset="utf-8"><link rel="stylesheet" href="%s">
<style>.host{position:relative;background:#F6F8FB;display:inline-block;margin:4px}*{transition:none!important;animation:none!important}</style></head><body><div id="h"></div>
<script src="%s"></script><script src="%s"></script><script>
var OPT = {form: "options", say: "Three ways to carry gas.",
  options: [{name: "Fully pressurized", is: "tank"}, {name: "Semi-pressurized", is: "tank"}, {name: "Fully refrigerated", is: "tank"}],
  qualities: [{name: "Pressure", values: [3, 2, 1], words: ["High", "Moderate", "Atmospheric"]}, {name: "Cooling", values: [0, 1, 3], words: ["None", "Added", "Alone"]}],
  steps: [{line: 1, show: 1}, {line: 2, show: 2}]};
var OPT1 = Object.assign({}, OPT, {qualities: [OPT.qualities[1]], steps: [{line: 1, show: 1}]});
var STP = {form: "steps", say: "Entering the compressor room.",
  steps: [{do: "Weather deck (gas-dangerous)", is: "pipe"}, {do: "Airlock", is: "valve"}, {do: "Gas-safe space", is: "tank"}, {do: "Compressor room", is: "pump"}]};
var STP3 = {form: "steps", say: "Entering.", steps: [{do: "Airlock", is: "valve"}, {do: "Weather deck (gas-dangerous)", is: "pipe"}, {do: "Gas-safe space", is: "tank"}]};
var STP11 = {form: "steps", tone: "teal", say: "The four features of an airlock, one after the other.",
  steps: [{do: "Airlock", is: "fan"}, {do: "Two steel doors", is: "padlock", read: "1.5 to 2.5 m"}, {do: "Self-closing doors", is: "check"}, {do: "No hook", is: "padlock"}]};
window.SIZES = [[900, 540], [760, 620], [420, 700], [480, 620], [560, 620]]; window.FIGS = [];
window.FLAT = [[1173, 123], [1759, 241], [938, 95]];     // the strip a figure-stage slide gives a figure at 1280 x 800, 1920 x 1080, 1024 x 768
function put(sp, z) {
  var h = document.createElement('div'); h.className = 'host'; h.style.width = z[0] + 'px'; h.style.height = z[1] + 'px';
  document.getElementById('h').appendChild(h); var f = N2D.mount(h, JSON.parse(JSON.stringify(sp)));
  FIGS.push({host: h, fig: f, spec: sp, size: z}); }
SIZES.forEach(function (z) { [OPT, OPT1, STP, STP3].forEach(function (sp) { put(sp, z); }); });
FLAT.forEach(function (z) { put(STP11, z); });
</script></body></html>"""
OPTSTEPS_AUDIT = """async () => { var out = [];
  function ov(a, b) { return Math.min(a.right, b.right) - Math.max(a.left, b.left) > 2 && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 2; }
  function seen(e, svg) { var o = 1; for (var x = e; x && x !== svg.parentNode; x = x.parentNode) o *= +getComputedStyle(x).opacity; return o > 0.05; }
  for (var fi = 0; fi < FIGS.length; fi++) { var f = FIGS[fi], svg = f.host.querySelector('svg');
    for (var k = 0; k < f.fig.count; k++) {
      var at = f.spec.form + ' ' + f.spec.steps.length + 'st ' + f.size.join('x') + ' step ' + (k + 1) + ': ';
      f.fig.go(k, true);
      await new Promise(function (r) { setTimeout(r, 400); });
      var hr = f.host.getBoundingClientRect(), svgr = svg.getBoundingClientRect();
      var circ = [].slice.call(svg.querySelectorAll('circle')).filter(function (c) { return (+c.getAttribute('r') > 15 || c.getAttribute('class') === 'tc') && c.getAttribute('fill') !== 'none' && seen(c, svg); }).map(function (c) { return c.getBoundingClientRect(); });
      var T = [].slice.call(svg.querySelectorAll('text')).filter(function (t) { return !t.closest('[data-may-overlap]') && t.textContent.trim().length > 1 && seen(t, svg); });
      T.forEach(function (t) {
        var b = t.getBoundingClientRect(), px = parseFloat(t.getAttribute('font-size')) * svgr.width / (svg.viewBox.baseVal.width || svgr.width);
        if (px < 17.99) out.push(at + '"' + t.textContent + '" prints at ' + px.toFixed(1) + ' px');
        if (b.left < hr.left - 1 || b.right > hr.right + 1 || b.top < hr.top - 1 || b.bottom > hr.bottom + 1) out.push(at + '"' + t.textContent + '" outside the box');
        circ.forEach(function (d) { if (ov(b, d)) out.push(at + '"' + t.textContent + '" over a circle'); });
      });
      T.forEach(function (a, i) { T.slice(i + 1).forEach(function (c) { if (ov(a.getBoundingClientRect(), c.getBoundingClientRect())) out.push(at + '"' + a.textContent + '" over "' + c.textContent + '"'); }); });
    } }
  return out; }"""


PILLS = """<!DOCTYPE html><html><head><meta charset="utf-8"><link rel="stylesheet" href="%s">
<style>.host{position:relative;background:#F6F8FB;display:inline-block;margin:4px}</style></head><body><div id="h"></div>
<script src="%s"></script><script src="%s"></script><script>
var PT = {form: "chart", say: "In a pressurised tank the pressure follows the cargo temperature.", x: {name: "Cargo temperature", unit: "C"},
  y: {name: "Tank pressure", unit: "bar g"}, limit: {value: 17.6, name: "MARVS (example)"},
  series: [{id: "c3", name: "Propane", short: "C3", pts: [[-42, 0], [-30, 0.7], [-20, 1.4], [-10, 2.5], [0, 3.7], [10, 5.4], [20, 7.4], [30, 9.8], [40, 12.7]]},
           {id: "c4", name: "Butane", short: "C4", pts: [[-0.5, 0], [10, 0.5], [20, 1.1], [30, 1.8], [40, 2.8]]}]};
var CH1 = Object.assign({}, PT, {steps: [{line: 1, show: 1}, {line: 2, show: 1, upto: 20, tag: "7.4 bar g"}], anchor: [0, 20]});
var CH2 = Object.assign({}, PT, {steps: [{line: 1, show: 1}, {line: 2, show: 2}, {line: 3, show: 2, upto: 20, gap: ["c3", "c4", 20], tag: "7.4 bar g"}], anchor: [1, 20]});
var CH3 = Object.assign({}, PT, {steps: [{line: 1, show: 1}, {line: 2, show: 2}, {line: 3, show: 2, upto: 10, gap: ["c3", "c4", 10], tag: "Slow at first"}], anchor: [1, 10]});
var MX = {form: "matrix", say: "Likelihood times severity places each hazard.", x: "Severity", y: "Likelihood", heat: true,
  cols: ["Minor", "Serious", "Severe"], rows: ["Likely", "Possible", "Rare"],
  items: [{id: "vap", name: "Vapour release", at: ["Severe", "Possible"]}, {id: "slip", name: "Slip on deck", at: ["Serious", "Possible"]}],
  steps: [{line: 1}, {line: 2, show: "vap"}, {line: 3, show: "slip"}, {line: 4, move: {vap: ["Severe", "Rare"]}, tag: {vap: "Purged: less likely"}}]};
var MX2 = Object.assign({}, MX, {items: MX.items.concat([{id: "fire", name: "Fire", at: ["Severe", "Rare"]}]),
  steps: [{line: 1}, {line: 2, show: "vap"}, {line: 3, show: "slip"}, {line: 4, show: "fire", move: {vap: ["Severe", "Rare"]}, tag: {vap: "Purged: less likely"}}]});
var MX3 = {form: "matrix", say: "Who does what.", x: "Role", y: "Task", heat: false, cols: ["Master", "Mate", "Crew"], rows: ["Plan", "Do", "Check", "Report"],
  items: [{id: "a", name: "Permit", at: ["Master", "Plan"]}], steps: [{line: 1, show: "a", tag: {a: "Signed before work starts"}}]};
window.SIZES = [[900, 540], [1600, 900], [420, 700]]; window.FIGS = [];
SIZES.forEach(function (z) { [CH1, CH2, CH3, MX, MX2, MX3].forEach(function (sp) {
  var h = document.createElement('div'); h.className = 'host'; h.style.width = z[0] + 'px'; h.style.height = z[1] + 'px';
  document.getElementById('h').appendChild(h); var f = N2D.mount(h, JSON.parse(JSON.stringify(sp))); f.go(f.count - 1, false);
  FIGS.push({host: h, spec: sp, size: z}); }); });
</script></body></html>"""
PILLS_AUDIT = """() => { var out = [];
  function ov(a, b, m) { m = m || 0; return Math.min(a.right, b.right) - Math.max(a.left, b.left) > m && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > m; }
  function inside(a, b, m) { return a.left >= b.left - m && a.right <= b.right + m && a.top >= b.top - m && a.bottom <= b.bottom + m; }
  FIGS.forEach(function (f) {
    var svg = f.host.querySelector('svg'), at = f.spec.form + ' ' + (f.spec.steps.length) + 'st ' + f.size.join('x') + ': ';
    if (!svg) { out.push(at + 'not drawn'); return; }
    var lastTag = f.spec.steps[f.spec.steps.length - 1].tag, want = typeof lastTag === 'string' ? lastTag : Object.keys(lastTag).map(function (k) { return lastTag[k]; })[0];
    var pills = [].slice.call(svg.querySelectorAll('[data-may-overlap] > rect[data-no-contain]')).filter(function (r) {
      var o = 1; for (var x = r; x && x !== svg; x = x.parentNode) o *= +getComputedStyle(x).opacity; return o > 0.01 && r.getAttribute('fill') !== 'none'; }).map(function (r) {
      var t = r.parentNode.querySelector('text'); return {r: r.getBoundingClientRect(), w: t ? t.textContent : '?', tag: (t ? t.textContent : '').replace(/\\s/g, '') === want.replace(/\\s/g, '') }; });
    [].slice.call(svg.querySelectorAll('g[data-note]')).forEach(function (g) {
      var o = 1; for (var x = g; x && x !== svg; x = x.parentNode) o *= +getComputedStyle(x).opacity; var tx = g.querySelector('text');
      if (o > 0.01 && tx) pills.push({r: tx.getBoundingClientRect(), w: tx.textContent, tag: tx.textContent.replace(/\\s/g, '') === want.replace(/\\s/g, '')}); });
    var names = [].slice.call(svg.querySelectorAll('text')).filter(function (t) { return !t.closest('[data-may-overlap]') && t.textContent.trim(); }).map(function (t) { return [t.textContent, t.getBoundingClientRect()]; });
    pills.forEach(function (p, i) {
      pills.slice(i + 1).forEach(function (q) { if (ov(p.r, q.r, 1)) out.push(at + 'pill "' + p.w + '" over pill "' + q.w + '"'); });
      names.forEach(function (n) { if (ov(p.r, n[1], 1)) out.push(at + 'pill "' + p.w + '" over name "' + n[0] + '"'); });
    });
    var tags = pills.filter(function (p) { return p.tag; });
    if (!tags.length) { out.push(at + 'no tag pill found'); return; }
    var tag = tags[0];
    if (f.spec.form === 'chart') {
      var plotP = [].slice.call(svg.querySelectorAll('path')).filter(function (p) { return p.getAttribute('stroke-width') === '3' && /V/.test(p.getAttribute('d')) && /H/.test(p.getAttribute('d')); })[0];
      var plot = plotP.getBoundingClientRect();
      pills.forEach(function (p) { if (!inside(p.r, plot, 1)) out.push(at + 'pill "' + p.w + '" outside the plot'); });
      var lim = [].slice.call(svg.querySelectorAll('path')).filter(function (p) { return p.getAttribute('stroke-dasharray') === '10 8'; })[0].getBoundingClientRect();
      pills.forEach(function (p) { if (p.r.bottom > lim.top - 2 && p.r.top < lim.bottom + 2) out.push(at + 'pill "' + p.w + '" on the limit line'); });
      var groups = [].slice.call(svg.querySelectorAll('g[clip-path]')), circles = [].concat.apply([], groups.map(function (g) { return [].slice.call(g.querySelectorAll('circle')); }));
      circles.forEach(function (c) { var b = c.getBoundingClientRect(); pills.forEach(function (p) { if (ov(p.r, b, 0)) out.push(at + 'pill "' + p.w + '" on a point of a line'); }); });
      groups.forEach(function (g) { var pa = g.querySelector('path'), L = pa.getTotalLength(), m = pa.getScreenCTM();
        for (var k = 0; k <= 80; k++) { var q = pa.getPointAtLength(L * k / 80), x = q.x * m.a + m.e, y = q.y * m.d + m.f;
          pills.forEach(function (p) { if (x > p.r.left && x < p.r.right && y > p.r.top && y < p.r.bottom) out.push(at + 'pill "' + p.w + '" on a line'); }); } });
      var pt = groups[f.spec.anchor[0]].querySelectorAll('circle'), want = f.spec.series[f.spec.anchor[0]].pts.map(function (q) { return q[0]; }).indexOf(f.spec.anchor[1]);
      var pb = pt[want].getBoundingClientRect(), cx = pb.left + pb.width / 2, cy = pb.top + pb.height / 2;
      var dx = Math.max(tag.r.left - cx, 0, cx - tag.r.right), dy = Math.max(tag.r.top - cy, 0, cy - tag.r.bottom);
      if (Math.hypot(dx, dy) > 130) out.push(at + 'tag "' + tag.w + '" is ' + Math.round(Math.hypot(dx, dy)) + ' px from its point');
    } else {
      var cells = [].slice.call(svg.querySelectorAll('rect')).filter(function (r) { return !r.hasAttribute('data-no-contain') && r.getAttribute('fill') !== 'none' && r.getAttribute('rx'); });
      var grid = cells.slice().sort(function (a, b) { return a.getBoundingClientRect().width - b.getBoundingClientRect().width; });
      var cellW = grid[0].getBoundingClientRect().width, cs = cells.map(function (r) { return r.getBoundingClientRect(); }).filter(function (b) { return Math.abs(b.width - cellW) < 2; });
      var gb = {left: Math.min.apply(null, cs.map(function (b) { return b.left; })), right: Math.max.apply(null, cs.map(function (b) { return b.right; })), top: Math.min.apply(null, cs.map(function (b) { return b.top; })), bottom: Math.max.apply(null, cs.map(function (b) { return b.bottom; }))};
      var home = cs.filter(function (b) { return tag.r.left + tag.r.width / 2 >= b.left && tag.r.left + tag.r.width / 2 <= b.right && tag.r.top + tag.r.height / 2 >= b.top && tag.r.top + tag.r.height / 2 <= b.bottom; })[0];
      if (home) { if (!inside(tag.r, home, 1)) out.push(at + 'tag "' + tag.w + '" is wider or taller than its cell'); }
      else if (ov(tag.r, gb, 0) || !svg.querySelector('[data-leader]')) out.push(at + 'tag "' + tag.w + '" is outside its cell with no leader line');
      if (tag.r.height < 18 + 4) out.push(at + 'tag too small');
      [].slice.call(svg.querySelectorAll('text')).filter(function (t) { return t.closest('[data-may-overlap]') && t.textContent === tag.w; }).forEach(function (t) { if (+t.getAttribute('font-size') < 18) out.push(at + 'tag text under 18 px'); });
    }
  }); return out; }"""


def test_browser():
    print("in a browser")
    sys.path.insert(0, str(SKILLS / "course-module-ux" / "measure" / "scripts"))
    from test_audit_drawing import browser
    from playwright.sync_api import sync_playwright
    exe = browser()
    if not exe:
        check("a browser to test in", False, "no Chrome or Edge found")
        return
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=exe, headless=True, args=["--allow-file-access-from-files"])
        pg = b.new_page(viewport={"width": 1280, "height": 900})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto((KIT / "demos.html").as_uri())
        pg.wait_for_function("window.__demos && window.__demos.figs().length > 0")
        for tablet in (False, True):
            pg.evaluate("window.__demos.size(%s)" % ("true" if tablet else "false"))
            pg.wait_for_function("window.__demos.figs().length > 0")
            found = pg.evaluate(AUDIT)
            check("every demo figure clean at every step (%s box)" % ("tablet" if tablet else "projector"), not found, found[:8])
        check("no script errors on the demo page", not errs, errs[:3])
        for tablet in (False, True):
            pg.evaluate("window.__demos.size(%s)" % ("true" if tablet else "false"))
            pg.wait_for_function("window.__demos.figs().length > 0")
            marks = pg.evaluate(MARKS)
            check("no cut mark on a name, no two arrowheads at one point (%s box)" % ("tablet" if tablet else "projector"), not marks, marks[:6])
        pg.add_script_tag(path=str(SKILLS / "course-module-ux" / "measure" / "scripts" / "audit_contrast.js"))
        for tablet in (False, True):
            pg.evaluate("window.__demos.size(%s)" % ("true" if tablet else "false"))
            pg.wait_for_function("window.__demos.figs().length > 0")
            for ground in ("#F6F8FB", "#FFFFFF"):
                low = pg.evaluate(CONTRAST, ground)
                check("every form and scene, at its last step, passes the contrast audit on %s (%s box): marks and drawing "
                      "words 3 : 1" % ("the demo ground" if ground == "#F6F8FB" else "a deck's white figure panel, light or dark slide",
                                        "tablet" if tablet else "projector"), not low, low[:8])
        forms = set(pg.evaluate("N2D.forms"))
        shown = {d["spec"]["form"] for d in demos()}
        check("every form has a demo card", forms <= shown, forms - shown)
        found = pg.evaluate(REGRESSION)
        check("years on an amounts axis step in whole years, every figure label is 18 px or more, the ring of a cycle stage "
              "is clear of its name", not found, found[:6])
        found = pg.evaluate(SCREEN_TALL)
        check("a screen form on a tall page: the numbers in its badges are 18 px or more and clear of the circle's edge, and the "
              "credit line is clear of every rect (IGF M08 s01b)", not found, found[:6])
        found = pg.evaluate(TALL_CHAIN)
        check("a chain drawn top to bottom shows its arrows, not stubs between the circles", not found, found[:4])
        found = pg.evaluate(TICKS)
        check("a chart's y ticks carry the decimals their step needs (never '1, 1, 1, 0, 0'), a reading that is not zero is never "
              "shown as 0, and the limit's name is clear of the last point's circle", not found, found[:6])
        found = pg.evaluate(RUNG)
        check("a cut puts the '!' only on the thing at the cut (a rung opened at Stop is no fault at Supply), the new things "
              "draw (battery with its + and - posts), and Stop and Start are not drawn alike", not found, found[:6])
        lingering = pg.evaluate(HIGHLIGHT_OFF)
        check("a highlight a step turns off is gone at once (no ring shrinking, no lit line sliding back)", not lingering,
              lingering[:6])
        spec = json.dumps(next(d for d in demos() if d["title"].startswith("Engine data"))["spec"]).replace("</", "<\\/")
        tmp = KIT / "scripts" / "_deck_test.html"
        tmp.write_text(DECK % ((KIT / "n2d.css").as_uri(), spec, (KIT / "n2d-things.js").as_uri(), (KIT / "n2d.js").as_uri()), encoding="utf-8")
        try:
            pg.goto(tmp.as_uri())
            pg.wait_for_function("window.GB_HOOKS && GB_HOOKS.s01")
            pg.evaluate("GB_HOOKS.s01.enter()")
            first = pg.evaluate("document.querySelector('[data-i=\"1\"]').className")
            moved = pg.evaluate("GB_HOOKS.s01.step(1)")
            second = pg.evaluate("[document.querySelector('[data-i=\"1\"]').className, document.querySelector('[data-i=\"2\"]').className]")
            check("in a deck: arrival lights line 1, Next walks the figure", first == "cur" and moved, (first, moved))
            check("in a deck: the step's line is lit now, the one before stays lit", second[1] == "cur" and second[0] == "lit", second)
            pg.wait_for_timeout(1800)
            check("the figure is idle once it has settled", pg.evaluate("N2D.figures[0].idle()"))
            check("a slide with no parts keeps the hook as it was (no lines for the deck's counter)",
                  pg.evaluate("GB_HOOKS.s01.lines === undefined"))
            # a slide in parts: the deck's one counter (gb_deck.js lockFor) needs each step's line and a way to put the figure there
            tmp.write_text(DECK.replace('<ul>', '<div class="lt-part on"><ul>').replace('</ul>', '</ul></div><div class="lt-part"></div>')
                           % ((KIT / "n2d.css").as_uri(), spec, (KIT / "n2d-things.js").as_uri(), (KIT / "n2d.js").as_uri()), encoding="utf-8")
            pg.goto(tmp.as_uri())
            pg.wait_for_function("window.GB_HOOKS && GB_HOOKS.s01")
            pg.evaluate("GB_HOOKS.s01.enter()")
            got = pg.evaluate("[GB_HOOKS.s01.lines.length, N2D.figures[0].count, typeof GB_HOOKS.s01.go]")
            check("in a deck, a slide in parts gives the deck each step's line and a go (parts, lines and figure on one counter)",
                  got[0] == got[1] and got[2] == "function", got)
            pg.evaluate("GB_HOOKS.s01.go(3, true)")
            at = pg.evaluate("N2D.figures[0].n")
            check("... stop k puts the figure at step k - 1 (stop 0 is the arrival)", at == 2, at)
            pg.evaluate("GB_HOOKS.s01.go(0, true)")
            check("... and stop 0 puts it back at its first step", pg.evaluate("N2D.figures[0].n") == 0)
        finally:
            tmp.unlink()
        tmp = KIT / "scripts" / "_narrow_test.html"
        tmp.write_text(NARROW % ((KIT / "n2d.css").as_uri(), (KIT / "n2d-things.js").as_uri(), (KIT / "n2d.js").as_uri()), encoding="utf-8")
        try:
            pg.goto(tmp.as_uri())
            pg.wait_for_function("window.FIGS && FIGS.length === SIZES.length * 4")
            got = pg.evaluate(NARROW_AUDIT)
            check("a path and a cycle in narrow, square and wide boxes (420 x 700 to 1600 x 900), a path written without "
                  "\"links\" too: no name over any picture, every name inside the box, the path's links drawn from its steps "
                  "(Gas Basic: 'Shore tank' sat under the pump, 'Cargo compressor' ran off the box)", not got, got[:6])
            flag = pg.evaluate("N2D.check(Object.assign({}, FIGS[0].spec, {links: ['st>sp']}))")
            check("a step that sends along a link the path does not have is named", any("no such link" in x for x in flag), flag)
        finally:
            tmp.unlink()
        tmp = KIT / "scripts" / "_connect_test.html"
        tmp.write_text(CONNECT % ((KIT / "n2d.css").as_uri(), (KIT / "n2d-things.js").as_uri(), (KIT / "n2d.js").as_uri()), encoding="utf-8")
        try:
            pg.goto(tmp.as_uri())
            pg.wait_for_function("window.FIGS && FIGS.length === Object.keys(SPECS).length * SIZES.length")
            got = pg.evaluate(CONNECT_AUDIT)
            check("links: a label lies on no circle and no name (also in the narrowest column), an elbow ends in a horizontal leg at "
                  "least one arrowhead long, no arrowhead on a name (Gas Basic M06 s15 'Yes' read 'es', M07 s03 head pointed up)", not got, got[:8])
        finally:
            tmp.unlink()
        tmp = KIT / "scripts" / "_optsteps_test.html"
        tmp.write_text(OPTSTEPS % ((KIT / "n2d.css").as_uri(), (KIT / "n2d-things.js").as_uri(), (KIT / "n2d.js").as_uri()), encoding="utf-8")
        try:
            pg.goto(tmp.as_uri())
            pg.wait_for_function("window.FIGS && FIGS.length === SIZES.length * 4 + FLAT.length")
            got = pg.evaluate(OPTSTEPS_AUDIT)
            check("options (3 options, 1 or 2 qualities) and steps (3 or 4 steps, short and long names) at 900 x 540, 760 x 620, "
                  "420 x 700 and the flat boxes of a figure-stage slide (1173 x 123, 1759 x 241, 938 x 95), at every step: no word under 18 px, none over a circle or another word, all inside the box "
                  "(the 'Step 2 of 4' counter cut off, 'Airlock' over its circle, quality words at 17 px)", not got, got[:8])
            tmp.write_text(OPTSTEPS.replace("*{transition:none!important;animation:none!important}", "")
                           % ((KIT / "n2d.css").as_uri(), (KIT / "n2d-things.js").as_uri(), (KIT / "n2d.js").as_uri()), encoding="utf-8")
            pg.goto(tmp.as_uri())
            pg.wait_for_function("window.FIGS && FIGS.length === SIZES.length * 4 + FLAT.length")
            got = pg.evaluate(OPTSTEPS_AUDIT.replace("f.fig.go(k, true);", "f.fig.go(k);").replace("setTimeout(r, 400)", "setTimeout(r, 120)"))
            check("... and while the figure moves to each step (transitions on, measured 120 ms in): the words going out and coming "
                  "in never cross the picture or the box's edge (Gas Basic M01 s11 failed only mid-step)", not got, got[:8])
        finally:
            tmp.unlink()
        tmp = KIT / "scripts" / "_pills_test.html"
        tmp.write_text(PILLS % ((KIT / "n2d.css").as_uri(), (KIT / "n2d-things.js").as_uri(), (KIT / "n2d.js").as_uri()), encoding="utf-8")
        try:
            pg.goto(tmp.as_uri())
            pg.wait_for_function("window.FIGS && FIGS.length === SIZES.length * 6")
            pg.wait_for_function("[].slice.call(document.querySelectorAll('g.tz')).every(function (g) { return /scale\\(1\\)/.test(g.style.transform); })")
            pg.wait_for_timeout(100)
            pg.wait_for_function("document.getAnimations().length === 0")
            got = pg.evaluate(PILLS_AUDIT)
            check("a chart's tag stands near its point with its leader (within 130 px) and a matrix's tag fits its cell or stands outside the grid "
                  "with a leader; at 900 x 540, 1600 x 900 and 420 x 700 no pill lies on the limit line, a line or its points, "
                  "another pill or a name, and every chart pill is inside the plot", not got, got[:8])
        finally:
            tmp.unlink()
        # a zone's tag pill stands, whole and inside its zone, the moment a stop is reached - also with motion off (the walk's shots)
        tmp = KIT / "scripts" / "_ztags_test.html"
        tmp.write_text(ZTAGS % ((KIT / "n2d.css").as_uri(), (KIT / "n2d-things.js").as_uri(), (KIT / "n2d.js").as_uri()), encoding="utf-8")
        try:
            for motion in ("reduce", "no-preference"):
                ctx = b.new_context(viewport={"width": 1280, "height": 900}, reduced_motion=motion)
                zp = ctx.new_page()
                zp.goto(tmp.as_uri())
                zp.wait_for_function("window.ZF")
                bad = []
                for n in range(5):
                    zp.evaluate("ZF.go(%d)" % n)
                    if motion == "no-preference":
                        zp.wait_for_timeout(900)
                    got = zp.evaluate(ZTAG_AUDIT)
                    if got:
                        bad.append("stop %d: %s" % (n + 1, got))
                check("a zone's tag pill is shown, whole and inside its zone, at every stop (%s)" % motion, not bad, bad[:3])
                ctx.close()
        finally:
            tmp.unlink()
        tmp = KIT / "scripts" / "_layers_test.html"
        tmp.write_text(LAYERS_PAGE % ((KIT / "n2d.css").as_uri(), (KIT / "n2d-things.js").as_uri(), (KIT / "n2d.js").as_uri()), encoding="utf-8")
        try:
            pg.goto(tmp.as_uri())
            pg.wait_for_function("window.FIGS && FIGS.length === SIZES.length")
            got = pg.evaluate(LAYERS_AUDIT)
            check("layers: every layer, shown or waiting for a later step, keeps its band inside the figure's box (1280 x 800 "
                  "projector and tablet boxes, 3 and 4 layers; the top layer's band waited 13 px above the edge: Gas Basic M03 s06, M04 s21)",
                  not got, got[:6])
        finally:
            tmp.unlink()
        tmp = KIT / "scripts" / "_pump_test.html"
        tmp.write_text(PUMP_PAGE % ((KIT / "n2d.css").as_uri(), (KIT / "n2d-things.js").as_uri(), (KIT / "n2d.js").as_uri()), encoding="utf-8")
        try:
            pg.goto(tmp.as_uri())
            pg.wait_for_function("window.FIGS && FIGS.length === SIZES.length")
            got = pg.evaluate(PUMP_AUDIT)
            check("pump_line: the state words (Stopped, Running, Shut, Open) never overlap each other and stay inside the figure, "
                  "pump and valve, narrow boxes (Gas Basic M04 s26 at 1024 x 768)", not got, got[:6])
        finally:
            tmp.unlink()
        b.close()


PUMP_PAGE = """<!DOCTYPE html><html><head><meta charset="utf-8"><link rel="stylesheet" href="%s">
<style>.host{position:relative;background:#F6F8FB;display:inline-block;margin:4px}*{transition:none!important;animation:none!important}</style></head><body><div id="h"></div>
<script src="%s"></script><script src="%s"></script><script>
window.SIZES = [[1000, 620], [640, 520], [420, 380], [360, 420]]; window.FIGS = [];
SIZES.forEach(function (z) {
  var h = document.createElement('div'); h.className = 'host'; h.style.width = z[0] + 'px'; h.style.height = z[1] + 'px';
  document.getElementById('h').appendChild(h);
  var f = N2D.mount(h, {form: 'scene', scene: 'pump_line', say: 'A pump.', from: {name: 'Tank A', level: 0.7}, to: {name: 'Tank B', level: 0.2},
    parts: ['pump', 'valve'], steps: [{line: 1, pump: 'off', valve: 'shut'}, {line: 2, pump: 'on'}, {line: 3, valve: 'open'}]});
  FIGS.push({host: h, fig: f, size: z, count: f.count}); });
</script></body></html>"""
PUMP_AUDIT = """() => { var out = [], STATE = ['Stopped', 'Running', 'Shut', 'Open']; FIGS.forEach(function (f) {
  for (var k = 0; k < f.count; k++) {
    f.fig.go(k, true);
    var svg = f.host.querySelector('svg'), sr = svg.getBoundingClientRect();
    var ts = [].slice.call(svg.querySelectorAll('text')).filter(function (t) { return STATE.indexOf(t.textContent.trim()) >= 0 && t.getBoundingClientRect().width > 0; });
    ts.forEach(function (t) { var r = t.getBoundingClientRect(); if (r.bottom > sr.bottom + 1) out.push(f.size.join('x') + ' step ' + (k + 1) + ': "' + t.textContent + '" below the figure'); });
    for (var i = 0; i < ts.length; i++) for (var j = i + 1; j < ts.length; j++) {
      var a = ts[i].getBoundingClientRect(), b = ts[j].getBoundingClientRect();
      if (a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1)
        out.push(f.size.join('x') + ' step ' + (k + 1) + ': "' + ts[i].textContent + '" over "' + ts[j].textContent + '"');
    }
  } }); return out; }"""


LAYERS_PAGE = """<!DOCTYPE html><html><head><meta charset="utf-8"><link rel="stylesheet" href="%s">
<style>.host{position:relative;background:#F6F8FB;display:inline-block;margin:4px}*{transition:none!important;animation:none!important}</style></head><body><div id="h"></div>
<script src="%s"></script><script src="%s"></script><script>
function mk(n) { var names = ['Hardware', 'System', 'Program', 'Data'], L = [];
  for (var i = 0; i < n; i++) L.push({id: 'l' + i, name: names[i]});
  return {form: 'layers', say: 'Each layer rests on the one below.', layers: L,
          steps: [{line: 1, show: 1}, {line: 2, show: 2, tag: {l0: 'Base'}}, {line: 3, show: n}]}; }
window.SIZES = [[1100, 640], [900, 540], [700, 600], [1100, 640]]; window.FIGS = [];
SIZES.forEach(function (z, k) {
  var h = document.createElement('div'); h.className = 'host'; h.style.width = z[0] + 'px'; h.style.height = z[1] + 'px';
  document.getElementById('h').appendChild(h); var f = N2D.mount(h, mk(k === 3 ? 4 : 3)); FIGS.push({host: h, fig: f, size: z, count: f.count}); });
</script></body></html>"""
LAYERS_AUDIT = """() => { var out = []; FIGS.forEach(function (f) {
  for (var k = 0; k < f.count; k++) {
    f.fig.go(k, true);
    var svg = f.host.querySelector('svg'), sr = svg.getBoundingClientRect();
    [].slice.call(svg.querySelectorAll('g.tr')).forEach(function (g, i) {
      var r = g.getBoundingClientRect();
      if (r.top < sr.top - 1 || r.bottom > sr.bottom + 1 || r.left < sr.left - 1 || r.right > sr.right + 1)
        out.push(f.size.join('x') + ' step ' + (k + 1) + ' layer ' + (i + 1) + ': ' + Math.round(sr.top - r.top) + ' px above the box');
    });
  } }); return out; }"""


ZTAGS ="""<!DOCTYPE html><html><head><meta charset="utf-8"><link rel="stylesheet" href="%s">
<style>.host{position:relative;background:#F6F8FB;width:1000px;height:700px}</style></head><body><div class="host" id="h"></div>
<script src="%s"></script><script src="%s"></script><script>
var SP = {form: "zones", say: "An LNG ship carries methane; a chlorine ship carries a very toxic cargo.",
  zones: [{id: "lng", name: "LNG ship", tone: "blue", things: [{is: "tank", name: "Methane, -163 C"}, {is: "engine", name: "Boil-off as fuel"}]},
          {id: "cl", name: "Chlorine ship", tone: "orange", things: [{is: "type_plate", name: "Type 1G"}, {is: "tank", name: "Type C tanks"}, {is: "cooler", name: "Indirect cooling"}]}],
  steps: [{line: 1, mark: "lng", tag: {lng: "Methane, -163 C"}}, {line: 2, mark: "lng", tag: {lng: "Boil-off burnt as fuel"}},
          {line: 3, mark: "cl", tag: {cl: "Very toxic, type 1G"}}, {line: 4, mark: "cl", tag: {cl: "Type C, indirect cooling"}},
          {line: 5, mark: "cl", tag: {cl: "1200 m3 at most"}}]};
window.ZF = N2D.mount(document.getElementById('h'), SP);
</script></body></html>"""
ZTAG_AUDIT = """() => { var out = [], g = document.querySelectorAll('.n2-ztag');
  if (g.length !== 1) return ['expected one tag pill, found ' + g.length];
  var e = g[0], r = e.getBoundingClientRect();
  if (!/scale\\(1\\)/.test(e.style.transform) || e.style.opacity !== '1') out.push('pill not shown: ' + e.style.transform + ' ' + e.style.opacity);
  var host = document.getElementById('h').getBoundingClientRect();
  if (r.left < host.left || r.right > host.right || r.bottom > host.bottom) out.push('pill outside the figure');
  return out; }"""


# a chain in a tall narrow box runs top to bottom: an arrow longer than its own head shows between one thing and the next
TALL_CHAIN = """async () => { var h = document.createElement('div'); h.style.cssText = 'position:absolute;left:0;top:0;width:420px;height:640px'; document.body.appendChild(h);
  var f = N2D.mount(h, {form: 'path', say: 'Four things in a row.', things: [{id: 'a', is: 'tank', name: 'Supply tank'}, {id: 'b', is: 'pump', name: 'Pump'},
    {id: 'c', is: 'pipe', name: 'Hose'}, {id: 'd', is: 'ship', name: 'Ship'}], links: ['a>b>c>d'], steps: [{line: 1, go: 'a>b>c>d'}]});
  await new Promise(function (r) { setTimeout(r, 400); }); f.go(f.count - 1, true); await new Promise(function (r) { setTimeout(r, 900); });
  var box = [].map.call(h.querySelectorAll('.n2-head'), function (e) { return e.getBoundingClientRect(); });
  var discs = [].map.call(h.querySelectorAll('circle'), function (e) { var r = e.getBoundingClientRect(); return {y: r.top + r.height / 2, r: r.height / 2}; })
    .filter(function (d) { return d.r > 25; }).sort(function (p, q) { return p.y - q.y; });
  var out = [], ys = discs.filter(function (d, i) { return !i || d.y - discs[i - 1].y > 20; });
  if (ys.length !== 4 || !box.length) out.push('discs ' + ys.length + ', heads ' + box.length);
  for (var i = 1; i < ys.length; i++) { var gap = ys[i].y - ys[i - 1].y - ys[i].r - ys[i - 1].r; if (gap < box[0].height * 1.6) out.push('gap ' + gap.toFixed(1) + ' for a head of ' + box[0].height.toFixed(1)); }
  h.remove(); return out; }"""


# the picture stands alone: no tinted disc behind a thing, and a thing with no picture is its name set large
NO_DISC = """async () => { const out = [];
  const host = document.createElement('div'); host.style.cssText = 'position:relative;width:1000px;height:600px'; document.body.appendChild(host);
  const f = N2D.mount(host, { form: 'path', say: 'A reading travels.', things: [{ id: 'a', is: 'sensor', name: 'Sensor' }, { id: 'b', is: 'screen', name: 'Screen' },
    { id: 'c', name: 'Yard services' }], links: ['a>b>c'], steps: [{ line: 1, go: 'a>b>c' }] });
  f.go(0, true); await new Promise(r => setTimeout(r, 300));
  const pale = [...host.querySelectorAll('circle')].filter(c => parseFloat(c.getAttribute('r')) > 20 && /^rgb\\(2[0-9][0-9],/.test(c.getAttribute('fill') || ''));
  if (pale.length) out.push(pale.length + ' tinted discs behind the things');
  const word = [...host.querySelectorAll('text')].filter(t => /Yard/.test(t.textContent));
  if (word.length !== 1) out.push('a thing with no picture shows its name ' + word.length + ' times, not once');
  else if (+word[0].getAttribute('font-size') < 30) out.push('a thing with no picture: its name is only ' + word[0].getAttribute('font-size') + ' px');
  const pic = [...host.querySelectorAll('.n2-pic')].filter(p => !/^malware/.test(p.getAttribute('data-picture'))).length;
  if (pic !== 2) out.push('pictures ' + pic + ', not 2 (a thing with no picture draws none, not a "?")');
  host.remove();
  const h2 = document.createElement('div'); h2.style.cssText = 'position:relative;width:1000px;height:640px'; document.body.appendChild(h2);
  N2D.mount(h2, { form: 'tree', say: 'A scope splits.', root: { name: 'Dry dock', is: 'ship', parts: [{ name: 'Hull' }, { name: 'Engine', is: 'engine' }, { name: 'Safety' }] }, steps: [{ line: 1, show: 2 }] }).go(0, true);
  await new Promise(r => setTimeout(r, 300));
  if ([...h2.querySelectorAll('circle')].some(c => parseFloat(c.getAttribute('r')) > 20)) out.push('a tree draws a disc');
  const big = [...h2.querySelectorAll('text')].filter(t => /^(Hull|Safety)$/.test(t.textContent.trim()) && +t.getAttribute('font-size') >= 26);
  if (big.length !== 2) out.push('the tree parts with no picture are not set large: ' + big.length);
  h2.remove(); return out; }"""


# bars always from zero, and a step's words never lie on a bar, a number, a line or a point
BARS_AND_TAGS = """async () => { const out = [], sleep = ms => new Promise(r => setTimeout(r, ms));
  const mk = (w, h) => { const d = document.createElement('div'); d.style.cssText = 'position:relative;width:' + w + 'px;height:' + h + 'px;background:#fff'; document.body.appendChild(d); return d; };
  const hit = (a, b, m) => a.left < b.right + m && b.left < a.right + m && a.top < b.bottom + m && b.top < a.bottom + m;
  let host = mk(900, 560);
  const spec = { form: 'bars', say: 'Two days are booked twice over.', y: { name: 'Hours booked', unit: 'h' }, limit: { value: 8, name: 'Capacity' },
    bars: [{ id: 'a', name: 'Day 1', value: 8 }, { id: 'b', name: 'Day 2', value: 16 }, { id: 'c', name: 'Day 3', value: 16 }, { id: 'd', name: 'Day 4', value: 8 }],
    steps: [{ line: 1, show: 1 }, { line: 2, show: 4, mark: ['b', 'c'], tag: { b: 'Two tasks, one day' } }] };
  const f = N2D.mount(host, spec); f.go(1, true); await sleep(1300);
  const bars = [...host.querySelectorAll('rect[data-bar]')], hs = bars.map(r => r.getBoundingClientRect().height);
  if (bars.length !== 4 || Math.abs(hs[1] / hs[0] - 2) > 0.03) out.push('bar heights are not in proportion from zero: ' + hs.map(h => h.toFixed(1)));
  if (![...host.querySelectorAll('text')].some(t => t.textContent === '0')) out.push('the axis has no zero');
  const tag = [...host.querySelectorAll('text')].find(t => /Two tasks/.test(t.textContent));
  if (!tag) out.push('the tag is not drawn'); else {
    const r = tag.getBoundingClientRect();
    bars.forEach((b, i) => { if (hit(r, b.getBoundingClientRect(), 0)) out.push('the tag covers bar ' + (i + 1)); });
    [...host.querySelectorAll('text')].filter(t => /^(8|16)$/.test(t.textContent)).forEach(t => { if (hit(r, t.getBoundingClientRect(), 0)) out.push('the tag covers the number ' + t.textContent); });
  }
  host.remove();
  host = mk(900, 560);
  const g = N2D.mount(host, { form: 'amounts', say: 'Two days are booked twice over.', x: { name: 'Day' }, y: { name: 'Hours booked', unit: 'h' },
    series: [{ name: 'Booked', pts: [[1, 8], [2, 16], [3, 16], [4, 8]] }], limit: { value: 8, name: 'Capacity' }, steps: [{ line: 1, upto: 1 }, { line: 2, upto: 3, tag: 'Task 1 days' }] });
  g.go(1, true); await sleep(900);
  if (![...host.querySelectorAll('text')].some(t => /Axis starts at 8/.test(t.textContent))) out.push('a line that does not start at zero, with a limit drawn, does not say so');
  const tg = [...host.querySelectorAll('text')].find(t => /Task 1 days/.test(t.textContent));
  if (!tg) out.push('the amounts tag is not drawn'); else {
    const r = tg.getBoundingClientRect();
    [...host.querySelectorAll('path')].filter(p => parseFloat(p.getAttribute('stroke-width')) >= 4 && p.getAttribute('fill') === 'none').forEach(p => {
      const L = p.getTotalLength(), m = p.getScreenCTM();
      for (let k = 0; k <= L; k += 6) { const q = p.getPointAtLength(k), x = m.a * q.x + m.c * q.y + m.e, y = m.b * q.x + m.d * q.y + m.f;
        if (x > r.left && x < r.right && y > r.top && y < r.bottom) { out.push('the amounts tag lies on a line'); break; } }
    });
  }
  host.remove(); return out; }"""


# the second round: bars exact at rest, the limit never through a number, a tag clear of link lines and rings, one ink for names, a tree
# row on one baseline, one border on a lit zone, bands not cards, a sparse figure fills its panel, an excess shown in the bar's own colour
ROUND2 = """async () => { const out = [], sleep = ms => new Promise(r => setTimeout(r, ms));
  const mk = (w, h) => { const d = document.createElement('div'); d.style.cssText = 'position:absolute;left:0;top:0;width:' + w + 'px;height:' + h + 'px;background:#fff'; document.body.appendChild(d); return d; };
  const hit = (a, b, m) => a.left < b.right + m && b.left < a.right + m && a.top < b.bottom + m && b.top < a.bottom + m;
  const texts = h => [...h.querySelectorAll('text')];
  // 1 and 2 and 10: bars
  let h = mk(900, 560);
  const bs = { form: 'bars', say: 'x', y: { name: 'Cost', unit: 'k' }, series: [{ name: 'Planned' }, { name: 'Actual', tone: 'orange' }], limit: { value: 60, name: 'Budget' },
    bars: [{ name: 'A', value: [20, 24] }, { name: 'B', value: [55, 71] }, { name: 'C', value: [40, 38] }, { name: 'D', value: [8, 6] }], steps: [{ line: 1, show: 1 }, { line: 2, show: 4 }] };
  const f = N2D.mount(h, bs); f.go(1, true);
  const rects = () => [...h.querySelectorAll('rect[data-bar]')];
  const grid = () => { const ps = [...h.querySelectorAll('path')].filter(p => p.getAttribute('stroke') && /^M[\\d.]+ [\\d.]+ H[\\d.]+$/.test(p.getAttribute('d')) && p.getAttribute('stroke-width') === '2');
    const base = [...h.querySelectorAll('path')].find(p => p.getAttribute('stroke-width') === '4' && /^M[\\d.]+ [\\d.]+ H/.test(p.getAttribute('d')));
    return { ys: ps.map(p => p.getBoundingClientRect().top), zero: base.getBoundingClientRect().top + 2 }; };
  let g0 = grid(), vals = [20, 24, 55, 71, 40, 38, 8, 6], ticks = texts(h).filter(t => /^(0|20|40|60|80)$/.test(t.textContent.trim())).map(t => ({ v: +t.textContent, y: t.getBoundingClientRect().top + t.getBoundingClientRect().height * 0.62 }));
  const t80 = ticks.find(t => t.v === 80), t0 = ticks.find(t => t.v === 0), per = (t0.y - t80.y) / 80;
  const rs = rects(); if (rs.length !== 8) out.push('bars: ' + rs.length + ' bars, not 8');
  rs.forEach((r, i) => { const b = r.getBoundingClientRect(); if (Math.abs(b.height - vals[i] * per) > 1.5) out.push('bar ' + i + ' is ' + b.height.toFixed(1) + ' px tall at rest, its value ' + vals[i] + ' is ' + (vals[i] * per).toFixed(1)); });
  f.go(0, true); f.go(1, true); const r2 = rects()[2].getBoundingClientRect();      // no wait: a still lands at once
  if (Math.abs(r2.height - 55 * per) > 1.5) out.push('go(step, true) does not land at once: ' + r2.height.toFixed(1) + ' px, not ' + (55 * per).toFixed(1));
  const line = [...h.querySelectorAll('path')].find(p => p.getAttribute('stroke-dasharray') === '10 7').getBoundingClientRect();
  const xr = rects().map(r => r.getBoundingClientRect()), xmin = Math.min(...xr.map(b => b.left)), xmax = Math.max(...xr.map(b => b.right));
  texts(h).filter(t => /^(20|24|55|71|40|38|8|6)$/.test(t.textContent.trim())).forEach(t => { const b = t.getBoundingClientRect(), cx = (b.left + b.right) / 2; if (cx > xmin && cx < xmax && line.top > b.top + 2 && line.top < b.bottom - 2) out.push('the limit line runs through the number ' + t.textContent); });
  const orange = rects().filter((r, i) => i % 2 === 1).map(r => r.getAttribute('fill')), over = [...h.querySelectorAll('g.tb rect:not([data-bar])')];
  if (new Set(orange).size !== 1) out.push('the second series is not in one colour: ' + [...new Set(orange)]);
  if (!over.length || !over.every(o => /^url\\(#/.test(o.getAttribute('fill')))) out.push('an excess past the limit is not shown hatched in the bar');
  h.remove();
  // 3: the gantt tag is clear of the link lines
  h = mk(1100, 700);
  const gs = { form: 'gantt', say: 'x', start: '2027-03-01', tasks: [{ id: 'dock', name: 'Docking', days: 1 }, { id: 'in', name: 'Ship in dock', milestone: true, after: 'dock' }, { id: 'blast', name: 'Hull blasting', days: 3, after: 'in' },
    { id: 'paint', name: 'Hull painting', days: 5, after: 'blast' }, { id: 'valve', name: 'Sea valves', days: 5, after: 'in' }, { id: 'class', name: 'Class inspection', days: 1, after: ['paint', 'valve'] }, { id: 'undock', name: 'Undocking', days: 1, after: 'class' }, { id: 'ready', name: 'Ready for sea', milestone: true, after: 'undock' }],
    steps: [{ line: 1, upto: 8 }, { line: 2, critical: true }, { line: 3, tag: { valve: 'Forward and backward pass' } }] };
  const fg = N2D.mount(h, gs); fg.go(2, true); await sleep(900);
  const tg = texts(h).find(t => /Forward and backward/.test(t.textContent)), tb = tg.getBoundingClientRect();
  [...h.querySelectorAll('path')].filter(p => p.getAttribute('fill') === 'none' && p.getAttribute('stroke-linejoin') === 'round' && !p.closest('[data-note]')).forEach(p => {
    const L = p.getTotalLength(), m = p.getScreenCTM(); for (let k = 0; k <= L; k += 3) { const q = p.getPointAtLength(k), x = m.a * q.x + m.e, y = m.d * q.y + m.f; if (x > tb.left - 1 && x < tb.right + 1 && y > tb.top && y < tb.bottom) { out.push('the gantt tag lies on a link line'); k = L + 1; } } });
  h.remove();
  // 4 and 5: a path tag clear of the ring, heads clear of the ring, names in one ink, no pill
  h = mk(1200, 700);
  const ps = { form: 'path', say: 'x', things: [{ id: 'a', is: 'sensor', name: 'Sensor' }, { id: 'b', is: 'screen', name: 'Alarm' }, { id: 'c', is: 'controller', name: 'Control' }, { id: 'd', is: 'office', name: 'Office ashore' }],
    links: ['a>b>c>d'], steps: [{ line: 1, go: 'a>b>c>d', tag: { d: 'Reports to authorities' } }] };
  const fp = N2D.mount(h, ps); fp.go(0, true); await sleep(1200);
  const rings = [...h.querySelectorAll('circle.tc')].filter(c => c.getAttribute('fill') === 'none' && parseFloat(c.getAttribute('stroke-width')) > 0).map(c => { const b = c.getBoundingClientRect(); return { x: b.left + b.width / 2, y: b.top + b.height / 2, r: b.width / 2 }; });
  const nt = texts(h).find(t => /Reports/.test(t.textContent)), nb = nt.getBoundingClientRect();
  if (!rings.length) out.push('the arrival ring is not drawn');
  rings.forEach(r => { const dx = Math.max(nb.left - r.x, 0, r.x - nb.right), dy = Math.max(nb.top - r.y, 0, r.y - nb.bottom); if (Math.hypot(dx, dy) < r.r + 3) out.push('the path tag touches the ring'); });
  [...h.querySelectorAll('.n2-head')].forEach(hd => { const [tx, ty] = hd.getAttribute('data-tip').split(' ').map(Number), m = hd.getScreenCTM(), x = m.a * tx + m.c * ty + m.e, y = m.b * tx + m.d * ty + m.f;
    rings.forEach(r => { if (Math.hypot(x - r.x, y - r.y) < r.r + 2) out.push('an arrowhead touches a ring'); }); });
  const inks = new Set(texts(h).filter(t => !t.closest('[data-note]') && +t.getAttribute('font-size') >= 18).map(t => t.getAttribute('fill')));
  if (inks.size !== 1) out.push('names are in ' + inks.size + ' inks: ' + [...inks]);
  if ([...h.querySelectorAll('[data-may-overlap] > rect[data-no-contain]')].some(r => r.getAttribute('fill') !== 'none' && /^#?(e9a51e|E9A51E)/.test(r.getAttribute('fill')))) out.push('a tag is an amber pill');
  h.remove();
  // 6: a tree row on one baseline
  h = mk(1200, 700);
  N2D.mount(h, { form: 'tree', say: 'x', root: { name: 'Dry dock', is: 'ship', parts: [{ name: 'Hull' }, { name: 'Engine', is: 'engine' }, { name: 'Safety systems' }, { name: 'Papers', is: 'document' }] }, steps: [{ line: 1, show: 2 }] }).go(0, true); await sleep(500);
  const ys = texts(h).filter(t => /^(Hull|Engine|Safety systems|Papers)$/.test(t.textContent.trim().replace(/\\s+/g, ' ')) || /^(Safetysystems|Hull|Engine|Papers)$/.test(t.textContent.replace(/\\s/g, ''))).map(t => parseFloat(t.querySelector('tspan').getAttribute('y') || t.getAttribute('y')));
  if (ys.length !== 4 || Math.max(...ys) - Math.min(...ys) > 1) out.push('the names of one tree row are not on one baseline: ' + ys.map(y => y.toFixed(1)));
  h.remove();
  // 7: a lit zone has one border and its name is a heading
  h = mk(1000, 600);
  N2D.mount(h, { form: 'zones', say: 'x', zones: [{ id: 'a', name: 'Ashore', tone: 'blue', things: [{ is: 'office', name: 'Office' }] }, { id: 'b', name: 'On board', tone: 'teal', things: [{ is: 'ship', name: 'Ship' }] }], steps: [{ line: 1, mark: 'b' }] }).go(0, true); await sleep(700);
  const bordered = [...h.querySelectorAll('rect')].filter(r => r.getAttribute('fill') === 'none' && parseFloat(r.getAttribute('stroke-width')) > 0 || (r.getAttribute('stroke') && r.getAttribute('stroke') !== 'none' && parseFloat(r.getAttribute('stroke-width')) > 0));
  const lit = bordered.filter(r => { const b = r.getBoundingClientRect(); return bordered.some(o => o !== r && o.getBoundingClientRect().left < b.left - 1.5 && o.getBoundingClientRect().right > b.right + 1.5 && Math.abs(o.getBoundingClientRect().top - b.top) < 12 + 6 && o.getBoundingClientRect().top < b.top - 1.5); });
  if (lit.length) out.push('a lit zone shows a second border inside the first');
  if ([...h.querySelectorAll('rect[data-no-contain]')].some(r => r.getAttribute('rx') && r.getAttribute('fill') !== 'none' && r.getAttribute('fill') !== '#FFFFFF' && r.getBoundingClientRect().height < 60)) out.push('a zone name is a pill');
  h.remove();
  // 9: layers are bands, not outlined cards
  h = mk(1000, 600);
  N2D.mount(h, { form: 'layers', say: 'x', layers: [{ id: 'a', name: 'Hardware', note: 'disks' }, { id: 'b', name: 'System' }, { id: 'c', name: 'Program' }], steps: [{ line: 1, show: 3 }] }).go(0, true); await sleep(500);
  const bands = [...h.querySelectorAll('rect.tc')].filter(r => r.getAttribute('fill') && r.getAttribute('fill') !== 'none' && parseFloat(r.getBoundingClientRect().height) > 60);
  if (bands.length < 3 || bands.some(r => r.getAttribute('stroke') || r.getAttribute('rx'))) out.push('layers are outlined or rounded cards');
  h.remove();
  // 8: a sparse figure fills its panel
  const fill = async (spec, w, hh) => { const d = mk(w, hh), ff = N2D.mount(d, JSON.parse(JSON.stringify(spec))); ff.go(ff.count - 1, true); await sleep(900);
    const hr = d.getBoundingClientRect(); let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
    d.querySelectorAll('svg *').forEach(e => { if (e.closest('defs') || e.hasAttribute('data-kit-fills') || ['svg', 'g', 'tspan'].includes(e.tagName)) return; if (+getComputedStyle(e).opacity === 0) return;
      const b = e.getBoundingClientRect(); if (!b.width && !b.height) return; if (b.width > hr.width * 0.97 && b.height > hr.height * 0.97) return; x0 = Math.min(x0, b.left); y0 = Math.min(y0, b.top); x1 = Math.max(x1, b.right); y1 = Math.max(y1, b.bottom); });
    d.remove(); return Math.max((x1 - x0) / hr.width, (y1 - y0) / hr.height); };
  const cyc = { form: 'cycle', say: 'x', stages: [{ id: 'a', is: 'calendar', name: 'Preset time' }, { id: 'b', is: 'valve', name: 'Displacement water' }, { id: 'c', is: 'tank', name: 'Sludge discharge' }], centre: 'Every cycle', steps: [{ line: 1, at: 'a' }] };
  const tl = { form: 'timeline', say: 'x', events: [{ id: 'a', at: -162, name: 'Methane' }, { id: 'b', at: -103.8, name: 'Ethylene' }, { id: 'c', at: -33.4, name: 'Ammonia' }, { id: 'd', at: -13.8, name: 'Vinyl chloride' }, { id: 'e', at: -0.5, name: 'Butane' }], steps: [{ line: 1, upto: 5 }] };
  for (const [w, hh] of [[1200, 700], [900, 660]]) {
    for (const [nm, sp] of [['cycle', cyc], ['timeline', tl]]) { const r = await fill(sp, w, hh); if (r < 0.75) out.push(nm + ' fills ' + Math.round(r * 100) + ' % of a ' + w + ' x ' + hh + ' panel, under 75 %'); }
  }
  return out; }"""


# a point on the axis: its dot never covers an x number under the axis, at any size, in amounts and in chart
ON_AXIS = """async () => { const out = [], sleep = ms => new Promise(r => setTimeout(r, ms));
  const specs = [{ form: 'amounts', say: 'x', x: { name: 'Day' }, y: { name: 'Hours booked', unit: 'h' }, series: [{ name: 'Booked', pts: [[1, 8], [2, 16], [3, 16], [4, 8]] }], limit: { value: 8, name: 'Capacity' },
      steps: [{ line: 1, upto: 1 }, { line: 2, upto: 3, tag: 'Task 1 days' }, { line: 3, upto: 4, tag: 'Task 2 days' }] },
    { form: 'chart', say: 'x', x: { name: 'Day' }, y: { name: 'Hours', unit: 'h' }, series: [{ id: 'a', name: 'Planned', pts: [[1, 8], [2, 12], [3, 16], [4, 8]] }, { id: 'b', name: 'Actual', pts: [[1, 8], [2, 14], [3, 15], [4, 9]] }],
      limit: { value: 12, name: 'Cap' }, steps: [{ line: 1, show: 2, upto: 1 }, { line: 2, show: 2, upto: 4 }] }];
  for (const sp of specs) for (const [w, h] of [[527, 726], [900, 560], [1200, 700], [420, 700]]) {
    const d = document.createElement('div'); d.style.cssText = 'position:absolute;left:0;top:0;width:' + w + 'px;height:' + h + 'px;background:#fff'; document.body.appendChild(d);
    const f = N2D.mount(d, JSON.parse(JSON.stringify(sp))); f.go(0, true); await sleep(300); f.go(f.count - 1, true); await sleep(1300);
    const dots = [...d.querySelectorAll('circle')].map(c => c.getBoundingClientRect()).filter(b => b.width > 6 && b.width < 40);
    [...d.querySelectorAll('text')].filter(t => /^\\d+$/.test(t.textContent.trim())).forEach(t => { const b = t.getBoundingClientRect();
      dots.forEach(c => { if (b.left < c.right && c.left < b.right && b.top < c.bottom && c.top < b.bottom) out.push(sp.form + ' ' + w + 'x' + h + ': a dot covers the number ' + t.textContent); }); });
    d.remove(); }
  return out; }"""


# round three, from real decks: every form tried at the panels the deck layouts give (527 x 726, 900 x 660, 1200 x 700 and a short wide one)
PANELS = [[527, 726], [900, 660], [1200, 700], [1173, 465], [420, 700]]
ROUND3_FORMS = ['timeline', 'timeline4', 'path', 'path5', 'chart', 'screen', 'bars', 'gantt', 'cycle', 'tree']
ROUND3 = """async ([only, panels]) => { const out = [], sleep = ms => new Promise(r => setTimeout(r, ms));
  const IMG = "data:image/svg+xml;utf8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='400' height='300'%3E%3Crect width='400' height='300' fill='%23ccd'/%3E%3C/svg%3E";
  const specs = {
    timeline: { form: 'timeline', say: 'x', unit: 'h', events: [{ id: 'a', at: '0', is: 'document', name: 'First part' }, { id: 'b', at: '6', is: 'check', name: 'Six hours: check again' }, { id: 'c', at: '12', is: 'check', name: 'Joint second check' }],
      steps: [{ line: 1, upto: 2, gap: ['a', 'b'] }, { line: 2, upto: 3, gap: ['b', 'c'] }, { line: 3, upto: 3, mark: 'a', back: 'The first check' }] },
    timeline4: { form: 'timeline', say: 'x', events: [{ id: 'a', at: 'Day 1', name: 'Thruster isolated' }, { id: 'b', at: 'Day 2', name: 'Proved dead, earthed' }, { id: 'c', at: 'Day 3', name: 'Wrong thruster' }, { id: 'd', at: 'Day 4', name: 'Touches live terminals' }], steps: [{ line: 1, upto: 4 }] },
    path: { form: 'path', say: 'x', things: [{ id: 'a', is: 'tank', name: 'Fuel tank' }, { id: 'b', is: 'document', name: 'Checklist' }, { id: 'c', is: 'valve', name: 'Line' }, { id: 'd', is: 'dial_gauge', name: 'Pressure' }, { id: 'e', is: 'document', name: 'Report' }],
      links: ['a>b>c>d'], steps: [{ line: 1, mark: 'a' }, { line: 2, go: 'a>b', tag: { b: 'Checks first' } }, { line: 3, go: 'b>c>d' }] },
    path5: { form: 'path', say: 'x', things: [{ id: 'a', is: 'valve', name: 'Overboard closed' }, { id: 'b', is: 'tank', name: 'Oil sample' }, { id: 'c', is: 'dial_gauge', name: 'Fifteen ppm alarm' }, { id: 'd', is: 'stop_button', name: 'Stopping device' }, { id: 'e', is: 'document', name: 'Test record' }],
      links: ['a>b>c>d>e'], steps: [{ line: 1, mark: 'a' }, { line: 2, go: 'a>b', tag: { b: 'Fourteen two' } }, { line: 3, go: 'b>c>d>e' }] },
    chart: { form: 'chart', say: 'x', x: { name: 'Days at idle', unit: 'days' }, y: { name: 'Tank pressure', unit: '% of set pressure' }, limit: { value: 100, name: 'Relief valve setting' },
      series: [{ id: 'nc', name: 'No control method', pts: [[0, 60], [4, 76], [8, 90], [12, 100], [15, 100]] }, { id: 'wc', name: 'With control method', pts: [[0, 60], [15, 60]] }], steps: [{ line: 1, show: 1, upto: 15 }, { line: 2, show: 2, upto: 15 }] },
    screen: { form: 'screen', say: 'x', img: IMG, credit: 'Public domain', callouts: [{ at: [0.58, 0.12], name: 'Busbar', note: 'Load sets it', box: [0.53, 0, 0.65, 0.45] }, { at: [0.29, 0.5], name: 'Transformer', note: 'Feeds the meter', box: [0.18, 0.2, 0.44, 0.62] }, { at: [0.43, 0.3], name: 'Leads', note: 'Loop you work on', box: [0.4, 0.2, 0.47, 0.38] }],
      steps: [{ line: 1, show: 1 }, { line: 2, show: 2 }, { line: 3, show: 3 }] },
    bars: { form: 'bars', say: 'x', y: { name: 'Hours booked', unit: 'h' }, limit: { value: 8, name: 'Capacity' }, bars: [{ id: 'a', name: 'Day 1', value: 8 }, { id: 'b', name: 'Day 2', value: 16 }, { id: 'c', name: 'Day 3', value: 16 }, { id: 'd', name: 'Day 4', value: 8 }],
      steps: [{ line: 1, show: 1 }, { line: 2, show: 3, tag: { b: 'Task 1 days' } }, { line: 3, show: 4, tag: { c: 'Task 2 days' } }] },
    gantt: { form: 'gantt', say: 'x', start: '2027-03-01', tasks: [{ id: 'dock', name: 'Docking', days: 1 }, { id: 'in', name: 'Ship in dock', milestone: true, after: 'dock' }, { id: 'blast', name: 'Hull blasting', days: 3, after: 'in' },
      { id: 'paint', name: 'Hull painting', days: 5, after: 'blast' }, { id: 'valve', name: 'Sea valves', days: 5, after: 'in' }, { id: 'class', name: 'Class inspection', days: 1, after: ['paint', 'valve'] }, { id: 'undock', name: 'Undocking', days: 1, after: 'class' }, { id: 'ready', name: 'Ready for sea', milestone: true, after: 'undock' }],
      steps: [{ line: 1, upto: 2 }, { line: 2, upto: 4 }, { line: 3, upto: 6 }, { line: 4, upto: 7 }, { line: 5, upto: 8 }] },
    cycle: { form: 'cycle', say: 'x', centre: 'Refrigerant', stages: [{ id: 'a', is: 'pump', name: 'Compressor' }, { id: 'b', is: 'cooler', name: 'Condenser' }, { id: 'c', is: 'valve', name: 'Expansion valve' }, { id: 'd', is: 'cooler', name: 'Evaporator' }],
      steps: [{ line: 1, at: 'a', tag: { a: 'Oil cut-out' } }, { line: 2, at: 'b', tag: { b: 'High pressure cut-out' } }, { line: 3, at: 'c', tag: { c: 'Follows its bulb' } }, { line: 4, at: 'd', tag: { d: 'Low pressure cut-out' } }, { line: 5, at: 'a', tag: { a: 'Runs to the trip' } }] },
    tree: { form: 'tree', say: 'x', root: { name: 'Dry dock', is: 'ship', parts: [{ name: 'Hull' }, { name: 'Engine', is: 'engine' }, { name: 'Safety systems' }, { name: 'Papers', is: 'document' }] }, steps: [{ line: 1, show: 2 }] } };
  const seen = (t, d) => { let o = 1; for (let x = t; x && x !== d; x = x.parentNode) o *= +getComputedStyle(x).opacity; return o > 0.05; };
  for (const [nm, sp] of Object.entries(specs)) if (nm === only) for (const [w, h] of panels) {
    const d = document.createElement('div'); d.style.cssText = 'position:absolute;left:0;top:0;width:' + w + 'px;height:' + h + 'px;background:#fff'; document.body.appendChild(d);
    const f = N2D.mount(d, JSON.parse(JSON.stringify(sp))); const at = nm + ' ' + w + 'x' + h + ': ';
    for (let n = 0; n < f.count; n++) { f.go(n, true); await sleep(nm === 'screen' ? 400 : 900);
      const hr = d.getBoundingClientRect(), T = [...d.querySelectorAll('text')].filter(t => t.textContent.trim() && seen(t, d)), st = ' step ' + (n + 1);
      T.forEach(t => { const b = t.getBoundingClientRect(), nme = t.textContent.trim().slice(0, 16);
        if (b.left < hr.left - 0.4 || b.right > hr.right + 0.4 || b.top < hr.top - 0.4 || b.bottom > hr.bottom + 0.4) out.push(at + '"' + nme + '" is cut off by the edge' + st);
        if (nm !== 'screen') T.forEach(u => { if (u !== t && !t.contains(u) && !u.contains(t)) { const c = u.getBoundingClientRect(); if (b.left < c.right - 4 && c.left < b.right - 4 && b.top < c.bottom - 4 && c.top < b.bottom - 4 && t.textContent < u.textContent) out.push(at + '"' + nme + '" over "' + u.textContent.trim().slice(0, 16) + '"' + st); } });
        // a name crossed by a link or an arrowhead (path and chart: the links; bars and gantt: the limit line, the dependency lines)
        if (nm === 'path' || nm === 'path5') {
          [...d.querySelectorAll('g.tc > path.tc')].filter(p => p.getAttribute('fill') === 'none' && +getComputedStyle(p).opacity > 0.05 && seen(p, d)).forEach(p => { const L = p.getTotalLength(), m = p.getScreenCTM();
            for (let k = 0; k <= L; k += 3) { const q = p.getPointAtLength(k), x = m.a * q.x + m.c * q.y + m.e, y = m.b * q.x + m.d * q.y + m.f; if (x > b.left && x < b.right && y > b.top && y < b.bottom && t.closest('g.tz')) { out.push(at + 'the name "' + nme + '" is crossed by a link' + st); break; } } });
        }
        if (nm === 'bars' && /^(8|16)$/.test(t.textContent.trim())) { const lp = [...d.querySelectorAll('path')].find(p => p.getAttribute('stroke-dasharray') === '10 7'); if (lp) { const lb = lp.getBoundingClientRect(); if (b.top < lb.bottom + 1 && b.bottom > lb.top - 1 && b.right > lb.left && b.left < lb.right) out.push(at + 'the value ' + t.textContent + ' is printed over the limit line' + st); } }
      });
      if (nm === 'cycle') T.filter(t => t.closest('[data-note]')).forEach(t => { const b = t.getBoundingClientRect(), bi = { l: b.left + b.width * 0.08, r: b.right - b.width * 0.08, t: b.top + b.height * 0.25, b: b.bottom - b.height * 0.25 };
        [...d.querySelectorAll('path')].filter(p => p.getAttribute('fill') === 'none' && parseFloat(p.getAttribute('stroke-width')) >= 2.5 && !p.closest('[data-note]')).forEach(p => { const L = p.getTotalLength(), m = p.getScreenCTM();
          for (let k = 0; k <= L; k += 4) { const q = p.getPointAtLength(k), x = m.a * q.x + m.c * q.y + m.e, y = m.b * q.x + m.d * q.y + m.f; if (x > bi.l && x < bi.r && y > bi.t && y < bi.b) { out.push(at + 'the tag "' + t.textContent.trim().slice(0, 16) + '" lies on a line' + st); break; } } }); });
      if (nm === 'gantt' || nm === 'bars') N2D.audit(f).forEach(m => { if (/over words|cut at/.test(m)) out.push(at + m + st); });
      if (nm === 'gantt') [...d.querySelectorAll('text')].filter(t => /^\\d+ [dw]$/.test(t.textContent.trim()) && seen(t, d)).forEach(t => { const b = t.getBoundingClientRect(), r = t.parentNode.querySelector('rect.tc').getBoundingClientRect();
        if (b.left < r.right && b.right > r.left && (b.top < r.top + 1 || b.bottom > r.bottom - 1 || b.left < r.left + 5 || b.right > r.right - 5)) out.push(at + 'the duration "' + t.textContent + '" touches the edge of its bar' + st); });
      if (nm === 'screen') [...d.querySelectorAll('g.tz')].forEach(g => { const c = g.querySelector(':scope > circle'), t = g.querySelector(':scope > text'); if (!c || !t || !seen(t, d)) return; const cb = c.getBoundingClientRect(), tb = t.getBoundingClientRect(), r = cb.width / 2, cx = cb.left + r, cy = cb.top + r;
        const far = Math.max(...[[tb.left, tb.top], [tb.right, tb.top], [tb.left, tb.bottom], [tb.right, tb.bottom]].map(([x, y]) => Math.hypot(x - cx, y - cy))); if (far > r - 1) out.push(at + 'the number "' + t.textContent + '" touches the edge of its circle' + st); });
    }
    if (nm === 'tree') { const sz = [...new Set([...d.querySelectorAll('text')].filter(t => /^(Hull|Engine|Safetysystems|Safety systems|Papers)$/.test(t.textContent.replace(/\\s+/g, ' ').trim()) || /^(Hull|Engine|Safetysystems|Papers)$/.test(t.textContent.replace(/\\s/g, ''))).map(t => t.getAttribute('font-size')))]; if (sz.length !== 1) out.push(at + 'the names of a tree row are in ' + sz.length + ' sizes: ' + sz); }
    d.remove(); }
  return [...new Set(out)]; }"""


def test_round():
    print("the picture alone, bars, tags, flow, new things")
    P = n2d_check.nearest("Alarm panel")
    check("a word with no picture names the nearest thing in the library", P == "controller", P)
    refused = n2d_check.check({"form": "steps", "say": "x", "steps": [{"line": 1, "is": "alarm panel", "do": "Look"}, {"line": 2, "is": "pc", "do": "Act"}]})
    check("... and the refusal says so", any("nearest" in r for r in refused), refused)
    N = n2d_check.notes({"form": "tree", "say": "x", "root": {"name": "Dock", "parts": [{"name": "Hull"}, {"name": "Valves", "is": "valve"}]}})
    check("a part with no picture is a note, not a refusal", any("Hull" in n for n in N)
          and not n2d_check.check({"form": "tree", "say": "x", "root": {"name": "Dock", "parts": [{"name": "Hull"}, {"name": "Valves", "is": "valve"}]},
                                   "steps": [{"line": 1, "show": 2}]}), N)
    N = n2d_check.notes({"form": "steps", "say": "x", "steps": [{"line": 1, "is": "document", "do": "Sign"}, {"line": 2, "is": "document", "do": "File"}]})
    check("one picture for two different ideas in one figure is a note", any("document" in n for n in N), N)
    base = {"form": "bars", "say": "x", "y": {"name": "H", "unit": "h"}, "bars": [{"name": "A", "value": 8}, {"name": "B", "value": 16}],
            "steps": [{"line": 1, "show": 2}]}
    check("a bar chart passes", not n2d_check.check(base), n2d_check.check(base))
    for what, bad in (("13 bars", dict(base, bars=[{"name": "B%d" % i, "value": 1} for i in range(13)])),
                      ("a negative value", dict(base, bars=[{"name": "A", "value": -1}, {"name": "B", "value": 2}])),
                      ("a mark that names no bar", dict(base, steps=[{"line": 1, "mark": "z"}])),
                      ("two series with one number", dict(base, series=[{"name": "P"}, {"name": "Q"}]))):
        check("a bar chart refuses " + what, bool(n2d_check.check(bad)), n2d_check.check(bad))
    pick = figure_plan.choose({"title": "Resource planning", "text": "The fitter is booked 8 h on day 1\n16 h on day 2 and 16 h on day 3 against a capacity of 8 h\n6 h each on day 4",
                               "visual": "a chart of hours booked per day"})
    check("figure_plan picks bars for hours per day", pick["form"] == "bars", pick)
    sys.path.insert(0, str(SKILLS / "course-module-ux" / "measure" / "scripts"))
    from test_audit_drawing import browser
    from playwright.sync_api import sync_playwright
    exe = browser()
    if not exe:
        check("a browser to test in", False, "no Chrome or Edge found")
        return
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=exe, headless=True, args=["--allow-file-access-from-files"])
        pg = b.new_page(viewport={"width": 1280, "height": 900})
        pg.goto((KIT / "demos.html").as_uri())
        pg.wait_for_function("window.__demos && window.__demos.figs().length > 0")
        found = pg.evaluate(NO_DISC)
        check("no tinted disc behind a thing; a thing with no picture is its name set large, not an empty disc or a '?'", not found, found)
        found = pg.evaluate("""() => { const ks = ['resistor', 'circuit_board', 'motor', 'generator', 'transformer', 'switchgear', 'lamp', 'chart', 'money', 'team',
            'meeting', 'clock', 'email', 'folder', 'contract', 'hull', 'lifeboat', 'fire', 'lifebuoy', 'wrench'], out = [];
          ks.forEach(k => { if (N2THINGS.find(k) !== k || N2THINGS.draw(k, '#1F78C8').length < 150) out.push(k + ' is not drawn'); });
          if (new Set(ks.map(k => N2THINGS.draw(k, '#1F78C8'))).size !== ks.length) out.push('two of the new things are drawn alike');
          if (N2THINGS.find('chart') !== 'chart' || N2THINGS.find('nautical chart') !== 'ecdis') out.push('chart is the bar chart picture, nautical chart is the ecdis');
          return out; }""")
        check("the 20 new things (electronics, office and project, ship) are drawn, each differently", not found, found)
        found = pg.evaluate("""async () => { const out = [], h = document.createElement('div'); h.style.cssText = 'position:relative;width:900px;height:560px'; document.body.appendChild(h);
          const f = N2D.mount(h, JSON.parse(JSON.stringify(window.N2D_DEMOS[0].spec))); f.go(f.count - 1, true);
          await new Promise(r => setTimeout(r, 400));
          const run = document.getAnimations().filter(a => a.playState === 'running' && a.effect.getComputedTiming().iterations === Infinity && /dashoffset/i.test(JSON.stringify(a.effect.getKeyframes())));
          if (!run.length) out.push('no running flow to measure');
          run.forEach(a => { const e = a.effect.getComputedTiming().easing, n = (/steps\\((\\d+)/.exec(e) || [])[1], per = 1000 / (a.effect.getComputedTiming().duration / +n);
            if (!n || per < 14 || per > 22) out.push('flow dashes move ' + (n ? per.toFixed(1) : 'smoothly') + ' positions a second, not 14 to 22'); });
          h.remove(); return out; }""")
        check("the flow dashes step 14 to 22 times a second, so a frame is painted only when they move", not found, found)
        found = pg.evaluate(ON_AXIS)
        check("a point on the axis never has its dot over an x number (527 x 726 and three other sizes, amounts and chart)", not found, found[:6])
        found = []
        for nm in ROUND3_FORMS:
            found += pg.evaluate(ROUND3, [nm, PANELS + ([[800, 430], [1000, 560], [760, 420], [1024, 520], [940, 480]] if nm in ('gantt', 'bars') else [])])
        check("every form at 527 x 726, 900 x 660, 1200 x 700 and short or narrow panels: no word cut by the edge, no two words over each other, no name crossed by "
              "a link, no value on the limit line, a duration inside its bar with clearance, a number inside its circle, one size for a tree row", not found, found[:8])
        found = pg.evaluate(ROUND2)
        check("bars exact at rest and at once, the limit never through a number, an excess hatched in the series colour, a tag clear of link "
              "lines and rings, names in one ink, a tree row on one baseline, one border on a lit zone, layers as bands, sparse figures filling the panel", not found, found)
        found = pg.evaluate(BARS_AND_TAGS)
        check("bars stand on zero in proportion; a step's tag stands clear of every bar, number and line, and a line that does not "
              "start at zero with a limit drawn says so", not found, found)
        b.close()


def main():
    if "--round" in sys.argv:
        test_round()
        print("\n%s" % ("ALL PASS" if not FAILS else "FAILED: %d - %s" % (len(FAILS), "; ".join(FAILS))))
        return 1 if FAILS else 0
    test_checks()
    test_agree()
    test_things()
    test_plan()
    if "--quick" not in sys.argv:
        test_browser()
        test_round()
    print("\n%s" % ("ALL PASS" if not FAILS else "FAILED: %d - %s" % (len(FAILS), "; ".join(FAILS))))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
