# -*- coding: utf-8 -*-
"""test_play_formats - the played questions' answers: each example is read whole, each broken one is told in words.

    python test_play_formats.py"""
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import content_script as cs  # noqa: E402
import play_formats as pf  # noqa: E402

N = [0, 0]


def check(what, ok, more=""):
    N[0 if ok else 1] += 1
    print("  %s  %s%s" % ("ok  " if ok else "FAIL", what, "" if ok else "  %s" % (more,)))


def q(m, **k):
    return dict(pf.EXAMPLES[m], id="q01", kind="self-check", mechanic=m, **k)


def swapped(m, a, b):
    x = q(m)
    assert a in x["answer"], (m, a)
    x["answer"] = x["answer"].replace(a, b)
    return pf.parse(m, x)[0]


check("an example of every played kind", set(pf.EXAMPLES) == set(pf.TYPES), set(pf.TYPES) - set(pf.EXAMPLES))
for m in pf.TYPES:
    probs, data, _, _, items = pf.parse(m, q(m))
    check("%s: its example is complete" % m, not probs and data and items, probs)
    check("%s: the script accepts it" % m, not cs.read_answer(q(m))[0], cs.read_answer(q(m))[0])
    check("%s: the answer key says something" % m, bool(pf.key_lines(m, q(m))))
    probs = pf.parse(m, dict(q(m), answer="nothing of the kind"))[0]
    check("%s: a wrong answer box is told, never a crash" % m, probs and all("q01" in p for p in probs), probs)
    check("%s: what is shown before the answer has its words, and needs no whole answer box" % m, bool(pf.shown(m, q(m))) and pf.shown(m, dict(q(m), answer="")) is not None)
    check("%s: an empty one too" % m, bool(pf.parse(m, dict(q(m), answer=""))[0]))
check("fill_form: a reading outside its own range is told", bool(swapped("fill_form", "| 20.9", "| twenty")))
check("clear_inbox: a message with no verdict is told", bool(swapped("clear_inbox", "false =>", "maybe =>")))
check("find_the_limit: a scale without a step is told", bool(swapped("find_the_limit", ", step 0.5", "")))
check("dock_plan: a job that waits for one that is not there is told", bool(swapped("dock_plan", "Dock and wash | 2", "Something else | 2")))
for t, old in (("Drag the labels onto the drawing of a pipe.", 1), ("Flick each card: true or false.", 1), ("Fill the table: tap a value, then the cell where it belongs.", 1),
               ("The anchor starts to drag in the gale. Decide what you do.", 0), ("Show each part of the line.", 0)):
    check("old gesture %s: %s" % ("told" if old else "not told", t[:34]), bool(pf.OLD_GESTURE.search(t)) == bool(old))
lost = cs.read_answer({"id": "q01", "kind": "self-check", "mechanic": "calculate", "question": "?",
                       "answer": "0.84 % vol ± 0.02\n! meter reads 40 % LEL\nPropane LEL | 2.1"})[0]
check("calculate: a data line written without # is named, never dropped in silence", any("Propane LEL | 2.1" in p for p in lost), lost)
check("a final assessment never asks a played kind", all(cs.read_answer(dict(q(m), kind="final"))[0] for m in pf.TYPES))
# before the answer: what the page shows, and none of what it holds back
for m, there, held in (("operate_system", ("Shore ESD valve", "red from 10"), ("nowhere to go", "stopped")),
                       ("read_meter", ("Beside the drip tray", "3 and 9 % LEL", "Stop work and ventilate"), ("source of gas", "to 10")),
                       ("find_the_limit", ("0 to 14 % propane", "it burns", "Lower limit"), ("9.5", "Too lean", "= 2")),
                       ("predict_curve", ("Given: 1 at -42", "-20, 0, 20, 40"), ("13.7", "8.4", "4.7")),
                       ("fill_form", ("20.8-21.0 %", "18.9 to 20.2", "May entry go ahead?"), ()),
                       ("radio_call", ("I am not under command", "All ships, this is Harbour VTS."), ("did not answer", "five minutes", "*")),
                       ("tank_test", ("20.8 to 21 %",), ("unsafe", "bottom.", "19.2")),
                       ("radar_traffic", ("KURSA",), ()),
                       ("clear_inbox", ("micros0ft-verify", "Pay the attached invoice"), ("A zero instead", "A private address")),
                       ("dock_plan", ("Due on day 10", "Sea valves: 3 days, after Dock and wash, needs the crane, first planned from day 6"), ("One plan",)),
                       ("open_phase", ("400 V", "gloves"), ())):
    text = "\n".join(pf.shown(m, q(m)))
    check("%s: shown before the answer, nothing held back in it" % m, all(x in text for x in there) and not any(x in text for x in held), text)
d = pf.parse("dock_plan", q("dock_plan"))[1]
check("dock_plan: a plan that fits is known before the course is built", bool(d.get("best")))
print("\n%d passed, %d failed" % tuple(N))
sys.exit(1 if N[1] else 0)
