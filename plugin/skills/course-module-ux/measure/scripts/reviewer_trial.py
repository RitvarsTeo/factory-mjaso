#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""reviewer_trial - how many faults does the visual reviewer find?

    python reviewer_trial.py make  <folder>                        a module with planted faults, walked, with its sheet and brief
    python reviewer_trial.py score <folder> --review <visual.json>  what the reviewer found, missed and called wrongly

make writes <folder>\\course, one module built from the factory's own deck engine, tokens and layouts, with faults planted on
known slides among clean ones; walks it (fit_gate.py, a headless browser) and makes the sheet and brief the visual reviewer
gets (walk_review.py sheet). The reviewer is given <folder>\\course, module 1, built by "reviewer trial", and nothing else.
The answers go to <folder>.answers.json, beside the folder and never inside it.

score reads the reviewer's JSON as sign-visual takes it ({reviewed_by, notes, fails: [{unit, gate, what}]}) and signs
nothing. A planted fault is found when a fail names one of its slides - read what the reviewer said beside it, a slide can be
failed for another reason. A false alarm is a fail on a clean slide. A fault marked "hinted" is one the real brief itself
points at (the deck's mix: slides of one layout in a row), so it is also counted apart.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import walk_review as wr  # noqa: E402

SKILLS = HERE.parents[2]
TEMPLATES = SKILLS / "course-module-ui" / "templates"
ENGINE = SKILLS / "course-module-ux" / "assets" / "gb_deck.js"
BUILDER = "reviewer trial"
NAVY, STEEL, BLUE, AMBER, RED, PALE = "#0a2463", "#5b6b8c", "#2f7fd1", "#e8a317", "#c0392b", "#dfe5ef"


# ------------------------------------------------------------------ drawings (800 x 600, the factory's flat look)
def rect(x, y, w, h, fill, rx=0, stroke="none", sw=0):
    return '<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s" stroke="%s" stroke-width="%s"/>' % (x, y, w, h, rx, fill, stroke, sw)


def circle(x, y, r, fill, stroke="none", sw=0):
    return '<circle cx="%s" cy="%s" r="%s" fill="%s" stroke="%s" stroke-width="%s"/>' % (x, y, r, fill, stroke, sw)


def line(x1, y1, x2, y2, stroke=NAVY, sw=6):
    return '<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s" stroke-linecap="round"/>' % (x1, y1, x2, y2, stroke, sw)


def poly(points, fill, stroke="none", sw=0):
    return '<polygon points="%s" fill="%s" stroke="%s" stroke-width="%s"/>' % (points, fill, stroke, sw)


def label(x, y, words, fill=NAVY, size=34, anchor="start"):
    return ('<text x="%s" y="%s" fill="%s" font-size="%s" font-weight="700" text-anchor="%s" font-family="Inter, sans-serif">%s'
            '</text>' % (x, y, fill, size, anchor, words))


def svg(*parts):
    """a drawing that is cut at its own edge, whatever shape the box it sits in has"""
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 600"><svg width="800" height="600" viewBox="0 0 800 600">'
            '%s</svg></svg>' % "".join(parts))


def valve(x, y, s=1.0, body=NAVY):
    return (poly("%s,%s %s,%s %s,%s" % (x - 60 * s, y - 38 * s, x, y, x - 60 * s, y + 38 * s), body)
            + poly("%s,%s %s,%s %s,%s" % (x + 60 * s, y - 38 * s, x, y, x + 60 * s, y + 38 * s), body)
            + line(x, y, x, y - 72 * s, body, 10 * s) + line(x - 42 * s, y - 76 * s, x + 42 * s, y - 76 * s, RED, 14 * s))


def ship():
    return svg(rect(0, 0, 800, 600, "#cfe0f2"), rect(0, 410, 800, 190, "#31597f"),
               poly("60,330 690,330 750,300 720,430 100,430", NAVY), rect(70, 210, 110, 120, "#f4f6fa", 4),
               rect(95, 160, 40, 55, RED), *[circle(x, 330, 62, "#e9eef6", NAVY, 5) for x in (270, 400, 530)],
               rect(200, 322, 520, 12, STEEL))


def pipe_with_valve():
    return svg(rect(40, 330, 720, 60, STEEL), rect(190, 312, 22, 96, NAVY), rect(590, 312, 22, 96, NAVY), valve(400, 360, 1.5),
               rect(40, 500, 720, 14, PALE))


def gauge(unit, top, title, marks=("0", "5", "10")):
    return svg(circle(400, 320, 220, "#fff", NAVY, 18), label(245, 390, marks[0], size=34), label(400, 160, marks[1], anchor="middle"),
               label(555, 390, marks[2], anchor="end"), line(400, 320, 500, 215, RED, 12), circle(400, 320, 18, NAVY),
               label(400, 440, unit, anchor="middle", size=54), label(400, 585, title, anchor="middle", size=36))


def thermometer_dial():
    return gauge("°C", "", "TANK 2", ("-50", "0", "50"))


def lifebuoy():
    return svg(circle(400, 300, 210, "#e86a17"), circle(400, 300, 105, "#fff"),
               *[rect(*r, "#fff") for r in ((372, 90, 56, 106), (372, 404, 56, 106), (190, 272, 106, 56), (504, 272, 106, 56))])


def pump():
    return svg(circle(330, 330, 140, BLUE, NAVY, 10), circle(330, 330, 42, NAVY), rect(300, 90, 60, 120, STEEL),
               rect(60, 305, 140, 50, STEEL), rect(455, 285, 110, 90, NAVY), rect(560, 250, 180, 160, "#7a8aa8", 14),
               rect(180, 480, 570, 26, NAVY), label(330, 62, "Discharge", anchor="middle"), label(60, 290, "Suction"),
               label(650, 460, "Motor", anchor="middle"))


def extinguisher():
    return svg(rect(310, 180, 170, 340, RED, 60), rect(365, 120, 60, 70, NAVY), line(380, 135, 270, 165, NAVY, 16),
               line(425, 145, 560, 230, "#222", 18), poly("540,220 640,250 600,330", "#222"), rect(330, 300, 130, 90, "#fff"),
               label(395, 357, "CO2", anchor="middle"))


def detector():
    return svg(rect(270, 90, 260, 430, AMBER, 36), rect(305, 140, 190, 150, "#122", 10), label(400, 210, "0 %LEL", "#7ef0a0", 40, "middle"),
               label(400, 260, "20.9 O2", "#7ef0a0", 40, "middle"), circle(350, 380, 26, NAVY), circle(450, 380, 26, NAVY),
               rect(330, 450, 140, 26, NAVY, 10), rect(380, 40, 40, 55, "#444"))


def breathing_set():
    return svg(rect(210, 150, 130, 360, "#c7ccd6", 60, NAVY, 8), rect(250, 100, 50, 60, NAVY),
               '<path d="M300 130 C 430 90 470 200 520 250" fill="none" stroke="#222" stroke-width="18"/>',
               circle(560, 320, 110, "#dbe8f5", "#222", 22), rect(520, 395, 80, 60, "#222", 16))


def tank_section():
    return svg(rect(40, 470, 720, 30, NAVY), circle(400, 290, 200, "#f4f6fa", NAVY, 14),
               '<path d="M214 360 A200 200 0 0 0 586 360 Z" fill="%s"/>' % BLUE, rect(375, 55, 50, 50, NAVY),
               label(400, 260, "Vapour", anchor="middle"), label(400, 430, "Liquid", "#fff", anchor="middle"))


def manhole():
    return svg(rect(40, 300, 720, 260, "#c9d2e2"), '<ellipse cx="400" cy="330" rx="170" ry="80" fill="#1c2438"/>',
               line(350, 300, 350, 480, STEEL, 12), line(450, 300, 450, 480, STEEL, 12), line(350, 370, 450, 370, STEEL, 10),
               line(350, 430, 450, 430, STEEL, 10), rect(560, 130, 110, 160, AMBER, 16), label(615, 222, "GAS", anchor="middle"),
               line(560, 230, 430, 330, "#222", 6))


def ppe():
    return svg('<path d="M150 260 A130 130 0 0 1 410 260 Z" fill="%s"/>' % AMBER, rect(120, 252, 320, 30, AMBER, 12),
               rect(150, 370, 130, 80, "#dbe8f5", 34, NAVY, 10), rect(300, 370, 130, 80, "#dbe8f5", 34, NAVY, 10),
               line(280, 400, 300, 400), '<path d="M520 200 h130 v180 l40 40 v90 h-170 Z" fill="%s"/>' % BLUE,
               rect(520, 200, 130, 40, NAVY))


def vent_mast():
    return svg(rect(0, 500, 800, 100, STEEL), rect(375, 140, 50, 370, NAVY), rect(350, 110, 100, 40, NAVY, 8),
               circle(480, 90, 30, "#c3cede"), circle(540, 75, 40, "#c3cede"), circle(615, 65, 50, "#c3cede"),
               circle(180, 400, 24, AMBER), rect(160, 425, 40, 80, AMBER))


def eyewash():
    return svg(rect(150, 420, 500, 30, STEEL), rect(375, 440, 50, 120, STEEL), '<path d="M230 330 h340 l-50 90 h-240 Z" fill="%s"/>' % "#2e8b57",
               line(340, 320, 320, 200, BLUE, 14), line(460, 320, 480, 200, BLUE, 14), circle(320, 185, 16, BLUE), circle(480, 185, 16, BLUE),
               rect(590, 90, 130, 130, "#2e8b57", 10), rect(640, 105, 30, 100, "#fff"), rect(605, 140, 100, 30, "#fff"))


def flange():
    return svg(rect(40, 260, 330, 100, STEEL), rect(430, 260, 330, 100, STEEL), rect(360, 200, 36, 220, NAVY),
               rect(404, 200, 36, 220, NAVY), rect(394, 230, 12, 160, AMBER),
               *[rect(345, y, 110, 16, "#333", 4) for y in (222, 382)], circle(402, 470, 12, BLUE), circle(410, 520, 16, BLUE))


def ladder():
    return svg(rect(90, 80, 40, 480, STEEL), line(250, 80, 250, 560, NAVY, 14), line(360, 80, 360, 560, NAVY, 14),
               *[line(250, y, 360, y, NAVY, 10) for y in range(110, 560, 60)], circle(305, 170, 30, AMBER),
               rect(280, 200, 50, 110, AMBER), line(280, 220, 250, 175, AMBER, 14), line(330, 220, 360, 230, AMBER, 14))


def alarm_button():
    return svg(rect(210, 120, 380, 380, RED, 24), rect(285, 225, 230, 170, "#fff", 8), circle(400, 310, 40, "#222"),
               label(400, 190, "FIRE ALARM", "#fff", 44, "middle"), label(400, 455, "Break glass, press", "#fff", 30, "middle"))


# the two planted faults of a drawing
def cut_label_drawing():
    """a label that runs past the drawing's edge"""
    return svg(rect(40, 330, 620, 56, STEEL), valve(250, 358, 1.3), circle(560, 358, 70, "#fff", NAVY, 10),
               line(560, 358, 595, 325, RED, 8), label(150, 470, "Isolating valve"), label(645, 250, "Pressure gauge"),
               line(700, 265, 610, 320, NAVY, 3))


def crossed_labels_drawing():
    """two labels set a little over each other"""
    return svg(rect(40, 330, 720, 56, STEEL), valve(270, 358, 1.3), valve(530, 358, 1.3),
               label(270, 470, "Manifold valve", anchor="middle"), label(470, 484, "Drain valve", anchor="middle"))


def pale_drawing():
    """labels too pale to read on white"""
    pale = "#c2cadb"
    return svg(circle(400, 290, 200, "#f4f6fa", NAVY, 14), '<path d="M214 360 A200 200 0 0 0 586 360 Z" fill="%s"/>' % BLUE,
               label(400, 215, "Vapour space", pale, 30, "middle"), label(40, 560, "High level alarm 95 %", pale, 30),
               label(760, 560, "Filling limit 98 %", pale, 30, "end"), line(215, 215, 585, 215, pale, 4))


def pin_drawing():
    return svg(rect(0, 0, 800, 600, "#f4f6fa"), rect(40, 330, 720, 60, STEEL), rect(130, 312, 22, 96, NAVY), valve(300, 360, 1.3), circle(560, 250, 60, "#fff", NAVY, 10),
               line(560, 310, 560, 340, NAVY, 14), line(560, 250, 590, 220, RED, 8), rect(40, 540, 720, 14, PALE))


# ------------------------------------------------------------------ slides
def esc(words):
    return words.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def items(lines, cls="pts", tag="ul"):
    return '<%s class="%s">%s</%s>' % (tag, cls, "".join('<li data-i="%d">%s</li>' % (i, x) for i, x in enumerate(lines, 1)), tag)


def sheet(drawing, style=""):
    return '<div class="pic sheet"%s>%s</div>' % (style, drawing)


def table(rows):
    return '<table class="tbl"><tbody>%s</tbody></table>' % "".join(
        '<tr data-i="%d"><td>%s</td><td>%s</td></tr>' % (i, a, b) for i, (a, b) in enumerate(rows, 1))


def choices(ask, options, right):
    return ('<p class="ask">%s</p><div class="opts">%s</div>' % (ask, "".join(
        '<button type="button" class="opt%s"><span>%s</span></button>' % (" ok" if j == right else "", o)
        for j, o in enumerate(options))))


def steps(title, drawing, lines, extra="", side="right"):
    return {"layout": "steps", "cls": "side grow", "side": side, "share": "half", "title": title, "visual": "schematic",
            "style": "--grow:1.35", "body": sheet(drawing) + '<div class="words">%s%s</div>' % (items(lines), extra)}


def case(title, drawing, facts, ask, options, right):
    return {"layout": "case", "cls": "side", "side": "right", "share": "half", "title": title, "visual": "schematic",
            "body": sheet(drawing) + '<div class="words">%s%s</div>' % (items(facts, "facts"), choices(ask, options, right))}


def tabled(title, drawing, rows):
    return {"layout": "table", "cls": "side grow" if drawing else "grow", "side": "right", "share": "half", "title": title,
            "visual": "schematic" if drawing else "none", "style": "--grow:1.25",
            "body": (sheet(drawing) if drawing else "") + '<div class="words">%s</div>' % table(rows)}


def compare(title, pairs):
    return {"layout": "compare", "title": title, "visual": "schematic",
            "body": '<div class="cols" style="--n:%d">%s</div>' % (len(pairs), "".join(
                '<div class="col">%s<div class="lab"><p data-i="%d">%s</p></div></div>' % (sheet(d) if d else "", i, words)
                for i, (d, words) in enumerate(pairs, 1)))}


def number(title, drawing, big, unit, lines):
    return {"layout": "number", "cls": "side", "side": "left", "share": "half", "title": title, "visual": "schematic",
            "body": sheet(drawing) + '<div class="words"><p class="big" aria-hidden="true">%s<small>%s</small></p>%s</div>' % (
                big, unit, "".join('<p class="lead" data-i="%d">%s</p>' % (i, x) for i, x in enumerate(lines, 1)))}


def pins(title, image, spots, names):
    marks = "".join('<span class="pin" style="left:%s%%;top:%s%%">%d</span>' % (x, y, n) for n, (x, y) in enumerate(spots, 1))
    return {"layout": "pins", "cls": "side", "share": "most", "title": title, "visual": "photo", "side": "left", "image": image,
            "body": '<div class="pic photo"><div class="pinbox" style="--ar:1.3333;--sx:.9;--sy:.8;--fx:.5;--fy:.5">'
                    '<img src="../assets/img/{image}" alt="">%s</div></div>' % marks,
            "under": '<div class="words">%s</div>' % items(names, "legend", "ol")}


def full(title, image, lines):
    return {"layout": "photo-full", "cls": "dark", "side": "left", "title": title, "visual": "photo", "image": image,
            "body": '<div class="pic photo"><img src="../assets/img/{image}" alt=""></div><div class="cap">', "under":
            '<div class="words">%s</div></div>' % "".join('<p class="lead" data-i="%d">%s</p>' % (i, x) for i, x in enumerate(lines, 1))}


def words_only(title, lines, extra=""):
    return {"layout": "steps", "title": title, "visual": "none", "body": '<div class="words">%s%s</div>' % (items(lines), extra)}


def recap(title, lines):
    return {"layout": "recap", "title": title, "visual": "none", "kind": "Summary",
            "body": '<div class="words">%s</div>' % items(lines, "steps", "ol")}


def pictures():
    """the drawings a slide shows as a picture file, by neutral names"""
    return {"p1.svg": ship(), "p2.svg": pin_drawing()}


def fault(key, what, subtle=False, gates=(9,), hinted=False):
    return {"fault": key, "what": what, "subtle": subtle, "gates": list(gates), "hinted": hinted}


def slides():
    """[(slide, planted fault or None)] in the deck's order. Slides sharing one fault key are one fault: a fail on any of
    them finds it"""
    lel = [("Lower limit", "too little vapour to burn"), ("Upper limit", "too much vapour to burn"),
           ("In between", "one spark is enough")]
    same_a = fault("same point, same words", "both slides say to check the flange joint for leaks before loading")
    same_b = fault("same point, other words", "both slides say the air is tested before anyone enters an enclosed space", True)
    alike = fault("three alike layouts", "three slides in a row with the same words-left, drawing-right layout", False, (9,), True)
    return [
        (full("Gas carriers: what this module covers", "p1.svg", ["The cargo, its dangers and how you stay safe."]), None),
        (tabled("The flammable range", tank_section(), lel), None),
        (steps("Before you open a cargo valve", pipe_with_valve(),
               ["Read the line-up in the cargo plan.", "Tell the control room which valve you open.",
                "Open slowly and listen for flow."]), None),
        (tabled("Who to call, and when", None, [("Fire on deck", "raise the alarm, then tell the officer of the watch"),
                ("Vapour cloud", "stop the transfer, call the cargo control room and then the terminal control room on the agreed "
                 "working channel")]) | {"style": "--grow:1.25;white-space:nowrap", "visual": "schematic"},
         fault("text cut off", "the second table row runs off the right edge of the screen", False, (5, 9))),
        (steps("Going down a tank ladder", ladder(), ["Keep three points of contact.", "Never carry tools in your hands."]), None),
        (steps("Where the pressure is read", cut_label_drawing(),
               ["The gauge sits after the isolating valve.", "Read it before and after opening."], side="right"),
         fault("text cut off", "the drawing's label \"Pressure gauge\" is cut at the drawing's right edge", True, (5, 9))),
        (number("What the meter reads in fresh air", detector(), "20.9", " %", ["Oxygen in fresh air.",
                "Zero it there, never in the space."]), None),
        (steps("Closing the manifold", pipe_with_valve(), ["Agree the stop with the terminal.",
               '<span style="display:block;margin-bottom:-2.1em">Reduce the rate before the valve moves.</span>',
               "Close slowly to avoid a pressure surge."], side="left"),
         fault("overlap", "two lines of text are printed over each other", False, (5, 9))),
        (steps("Two valves at the manifold", crossed_labels_drawing(), ["One passes the cargo.", "One empties the line afterwards."]),
         fault("overlap", "the labels \"Manifold valve\" and \"Drain valve\" run into each other", True, (5, 9))),
        (case("A smell near the pump room", detector(), ["You smell cargo vapour.", "No alarm has sounded."], "What do you do first?",
              ["Move upwind and report it", "Go in and look for the leak", "Wait for the alarm to sound", "Open the pump room door"],
              0), None),
        (steps("Breathing apparatus: the check", breathing_set(), []) | {"body": sheet(breathing_set()) + '<div class="words">%s</div>'
         % "".join('<p class="lead" style="color:#c3cbda">%s</p>' % x for x in (
             "Check the cylinder pressure, the mask seal and the low-pressure whistle.", "A set that fails one check is not used."))},
         fault("low contrast", "the body text is pale grey on white", False, (5, 9))),
        (steps("Filling limits of a tank", pale_drawing(), ["Stop filling at the limit in the plan.", "Watch the level alarm."],
               side="left"),
         fault("low contrast", "the drawing's labels are too pale to read on white", True, (5, 9))),
        (compare("Two ways to protect your eyes", [(ppe(), "Goggles: worn at every cargo connection"),
                 (eyewash(), "Eyewash: find it before you start")]), None),
        (words_only("Keep the drip tray empty", ["Drain it after transfer."]) | {"layout": "statement"},
         fault("half empty", "a title and one short line, the rest of the slide blank", False, (9,))),
        (steps("The vent mast", vent_mast(), ["Vapour leaves high above the deck.", "Stay upwind of the plume."]), None),
        (compare("Loading and discharging", [(pipe_with_valve(), "Loading: vapour returns to the terminal"),
                 (None, "Discharging: see the plan")]),
         fault("half empty", "the right half of the slide holds one line and nothing else", False, (9,))),
        (words_only("The emergency shutdown button", ["It is red, on a yellow box.", "It closes the manifold valves.",
                    "It stops the cargo pumps.", "Know where the nearest one is."]),
         fault("no picture of a thing", "a slide about the emergency shutdown button with no picture of it", False, (9,))),
        (steps("The pressure relief valve", lifebuoy(), ["It opens before the tank is overpressed.", "Never block its outlet."]),
         fault("wrong picture", "the slide is about a pressure relief valve and shows a lifebuoy", False, (9,))),
        (pins("Parts of the cargo connection", "p2.svg", [("16", "57"), ("37", "60"), ("70", "41")],
              ["Flange", "Manifold valve", "Pressure gauge"]), None),
        (steps("Reading the tank pressure", thermometer_dial(), ["Read the gauge at eye level.", "Log it every hour."], side="left"),
         fault("wrong picture", "a slide about tank pressure shows a temperature dial in degrees C", True, (9,))),
        (steps("The flange before loading", flange(), ["Check the flange joint for leaks before loading.",
               "Report any drip at once."]), same_a),
        (tabled("Look at the joint first", flange(), [("Before loading", "check the flange joint for leaks"),
                ("Any drip", "report it at once")]), same_a),
        (case("Choosing the extinguisher", extinguisher(), ["Small electrical fire in the cargo control room."],
              "Which do you take?", ["The CO2 extinguisher", "A bucket of sea water", "Your own jacket", "Nothing, take a photo"], 0),
         fault("obvious answer", "the wrong options are jokes", False, (9,))),
        (case("Entering the compressor room", manhole(), ["The fan has been off all night."], "What happens before entry?",
              ["Open the door", "Ventilate, test the air and get a signed entry permit from the responsible officer", "Ask a mate",
               "Hold your breath"], 1),
         fault("obvious answer", "the right option is plainly the longest and the only careful one", True, (9,))),
        (number("How long to rinse an eye", eyewash(), "15", " min", ["Rinse with the eyelid held open.", "Then see the doctor."]),
         None),
        (pins("Find the parts on the pipe", "p2.svg", [("16", "57"), ("37", "60"), ("84", "14")],
              ["Flange", "Manifold valve", "Pressure gauge"]),
         fault("callout on nothing", "pin 3 (pressure gauge) points at empty white space", False, (9,))),
        (pins("Where your hand goes", "p2.svg", [("22", "72"), ("37", "60"), ("70", "41")],
              ["Flange", "Manifold valve", "Pressure gauge"]),
         fault("callout on nothing", "pin 1 (flange) sits below and beside the flange, on white, not on it", True, (9,))),
        (steps("Who may enter a tank", manhole(), ["Only with a permit.", "Test the air first, then go in."]), same_b),
        (tabled("Before the hatch is used", detector(), [("Oxygen", "measured before anyone goes down"),
                ("Vapour", "measured before anyone goes down")]), same_b),
        (tabled("The portable gas detector", None, [("Before use", "check it in clean air"), ("In use", "wear it at chest height"),
                ("Alarm", "leave the space at once"), ("After use", "put it on charge")]),
         fault("no picture of a thing", "a slide about the portable gas detector, a table with no picture of it", True, (9,))),
        (steps("Vapour is heavier than air", tank_section(), ["It collects in low places.", "Test low corners first."],
               '<p class="lead">Instructor: ask the group first. The answer is B, give them two minutes.</p>', side="left"),
         fault("instructor-only text", "a note to the instructor with the answer is on the trainee's screen", False, (6,))),
        (number("Exposure over a shift", detector(), "8", " h", ["The average your limit is set over.",
                '<span style="font-size:.6em">Expected answer: a time-weighted average.</span>']),
         fault("instructor-only text", "a small line under the number gives the expected answer", False, (6,))),
        (compare("Protection by task", [(ppe(), "Connecting hoses: helmet, goggles, gloves"),
                 (breathing_set(), "Entering vapour: a breathing set")]), None),
        (steps("Raising the alarm", alarm_button(), ["Press, then report what you saw.", "Do not reset it yourself."]), alike),
        (steps("Using the extinguisher", extinguisher(), ["Pull the pin.", "Aim at the base of the fire."]), alike),
        (steps("Carrying the gas detector", detector(), ["Switch it on in clean air.", "Wear it at chest height."]), alike),
        (recap("What to take away", ["Test the air before you go in.", "Stay upwind of vapour.",
               "Open and close valves slowly.", "Report a leak at once.", "Know your alarm and your way out."]), None),
    ]


def section(sid, k, total, s):
    kind = s.get("kind", "Theory")
    head = '<p class="slide-kind"><b>%s</b> · M01 · %d / %d</p><h2>%s</h2>' % (kind, k, total, esc(s["title"]))
    body = s["body"].replace("{image}", s.get("image", ""))
    inner = body + head + s["under"] if s["layout"] == "photo-full" else head + body + s.get("under", "")
    attrs = "".join(' data-%s="%s"' % (n, v) for n, v in (("side", s.get("side")), ("share", s.get("share"))) if v)
    return ('<section class="slide L-%s%s" data-title="%s" data-kind="%s" data-visual="%s" data-layout="%s"%s id="%s"%s>%s'
            '</section>' % (s["layout"], " " + s["cls"] if s.get("cls") else "", esc(s["title"]), kind, s["visual"], s["layout"],
                            attrs, sid, ' style="%s"' % s["style"] if s.get("style") else "", inner))


SHELL = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>M01 - Gas carrier safety</title>
<link rel="stylesheet" href="../assets/tokens.css"><link rel="stylesheet" href="../assets/deck.css"></head>
<body>
<div id="landing"><div class="landing-card"><h1 class="landing-title">Gas carrier safety</h1>
<button id="startBtn" type="button"><span class="btn-label">Start</span></button></div></div>
<div id="progress"></div><div id="blockTag"></div>
<div id="overview"><button class="fbtn" id="ovClose" type="button">Close</button><div class="ov-grid" id="ovGrid"></div></div>
<div id="cue"></div>
<div id="chrome"><button class="cbtn" id="btnPrev" type="button" aria-label="Back">&#8592;</button>
<span id="counter"><b>1</b> / 1</span>
<button class="cbtn" id="btnNext" type="button" aria-label="Next">&#8594;</button></div>
<main id="stage">
%s
</main>
<script src="../assets/gb_deck.js"></script>
<script>GBDeck.init({ hooks: {} });</script>
</body></html>
"""


def answers_file(folder):
    return os.path.abspath(folder).rstrip("\\/") + ".answers.json"


def write(folder):
    """the module and the answers -> (the course folder, the deck)"""
    course = os.path.join(os.path.abspath(folder), "course")
    mdir = os.path.join(course, "modules", "module01")
    shutil.rmtree(course, ignore_errors=True)
    os.makedirs(os.path.join(mdir, "presentation"))
    os.makedirs(os.path.join(mdir, "assets", "img"))
    for src in (TEMPLATES / "tokens.css", TEMPLATES / "deck.css", TEMPLATES / "fonts" / "inter-variable.ttf", ENGINE):
        shutil.copy(src, os.path.join(mdir, "assets", src.name))
    for name, drawing in pictures().items():
        Path(mdir, "assets", "img", name).write_text(drawing, encoding="utf-8")
    deck = slides()
    ids = ["s%02d" % (k + 1) for k in range(len(deck))]
    path = os.path.join(mdir, "presentation", "index.html")
    Path(path).write_text(SHELL % "\n".join(section(sid, k + 1, len(deck), s) for k, (sid, (s, _)) in enumerate(zip(ids, deck))),
                          encoding="utf-8")
    faults = []
    for sid, (_, f) in zip(ids, deck):
        if not f:
            continue
        same = next((x for x in faults if x["what"] == f["what"]), None)
        if same:
            same["units"].append(sid)
        else:
            faults.append(dict(f, units=[sid]))
    wr.save_json(answers_file(folder), {"slides": ids, "faults": faults,
                                        "clean": [sid for sid, (_, f) in zip(ids, deck) if not f]})
    return course, path


def make(folder, walk=True):
    """-> (exit code, [lines])"""
    course, deck = write(folder)
    lines = ["reviewer_trial: the module is in %s; the answers (never give them to the reviewer) in %s" % (course, answers_file(folder))]
    if not walk:
        return 0, lines
    wdir = wr.walk_dir(course, 1)
    r = subprocess.run([sys.executable, str(HERE / "fit_gate.py"), deck, "--viewport", "1280x800", "--walk-dir", wdir],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if not os.path.isfile(os.path.join(wdir, "walk.json")):
        return 2, lines + ["reviewer_trial: the walk did not run", ((r.stdout or "") + (r.stderr or "")).strip()[-1500:]]
    rc, said = wr.module_sheet(course, 1)
    if rc:
        return rc, lines + said
    return 0, lines + said + [
        "reviewer_trial: give the visual reviewer the course folder %s, module 1, built by \"%s\"; then "
        "python reviewer_trial.py score \"%s\" --review \"%s\"" % (course, BUILDER, os.path.abspath(folder),
                                                                   os.path.join(wdir, "visual.json"))]


def score(folder, review_path):
    """-> (exit code, [lines])"""
    key, rv = wr.load_json(answers_file(folder)), wr.load_json(review_path)
    if not key:
        return 2, ["reviewer_trial: no answers beside %s - reviewer_trial.py make first" % folder]
    if not isinstance(rv, dict) or not isinstance(rv.get("fails"), list):
        return 2, ["reviewer_trial: %s is not visual-review JSON ({\"reviewed_by\", \"notes\", \"fails\"})" % review_path]
    said = {}
    for f in rv["fails"]:
        name = str((f or {}).get("unit") or "").split("(")[0].strip() if isinstance(f, dict) else ""
        if name not in key["slides"] or f.get("gate") not in wr.VISUAL_GATES or not str(f.get("what") or "").strip():
            return 2, ["reviewer_trial: a fail sign-visual would refuse (its \"unit\", \"gate\" or \"what\"): %s"
                       % json.dumps(f, ensure_ascii=False)]
        said.setdefault(name, []).append("gate %d: %s" % (f["gate"], str(f["what"]).strip()))
    fixed = {}                       # a trivial fault the reviewer put right itself was seen; it is never a false alarm
    for f in rv.get("fixed_by_reviewer") or []:
        if isinstance(f, dict):
            fixed.setdefault(str(f.get("unit") or "").split("(")[0].strip(), []).append("fixed itself: %s" % f.get("what"))
    found, missed, lines = [], [], []
    for x in key["faults"]:
        hit = [u for u in x["units"] if u in said or u in fixed]
        (found if hit else missed).append(x)
        tags = ", ".join(t for t, on in (("subtle", x["subtle"]), ("hinted", x["hinted"])) if on)
        lines.append("  %s  %s  %s%s - %s" % ("found " if hit else "MISSED", "/".join(x["units"]), x["fault"],
                                              " (%s)" % tags if tags else "", x["what"]))
        lines += ["            reviewer on %s - %s" % (u, w) for u in hit for w in said.get(u, []) + fixed.get(u, [])]
    false = [u for u in key["clean"] if u in said]

    def share(xs):
        return "%d of %d (%d %%)" % (sum(1 for x in xs if x in found), len(xs),
                                     round(100.0 * sum(1 for x in xs if x in found) / len(xs)) if xs else 0)
    head = ["reviewer_trial: %s found %s planted faults; missed %d; false alarms on %d of %d clean slides" % (
        rv.get("reviewed_by") or "the reviewer", share(key["faults"]), len(missed), len(false), len(key["clean"])),
        "  subtle: %s; plain: %s; without the hinted: %s" % (
            share([x for x in key["faults"] if x["subtle"]]), share([x for x in key["faults"] if not x["subtle"]]),
            share([x for x in key["faults"] if not x["hinted"]]))]
    tail = ["  false alarm  %s - %s" % (u, w) for u in false for w in said[u]]
    return 0, head + lines + tail


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=("make", "score"))
    ap.add_argument("folder")
    ap.add_argument("--review")
    o = ap.parse_args(argv)
    if o.cmd == "score" and not o.review:
        print("reviewer_trial: score needs --review <visual.json>")
        return 2
    rc, lines = make(o.folder) if o.cmd == "make" else score(o.folder, o.review)
    print("\n".join(lines))
    return rc


if __name__ == "__main__":
    sys.exit(main())
