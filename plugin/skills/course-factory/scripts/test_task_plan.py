"""Tests for task_plan.py - the questions of a module planned before its script is written, and the order that keeps
neighbouring questions of one family apart. Run: python test_task_plan.py"""
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import task_plan as tp  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print("  %s  %s%s" % ("ok  " if ok else "FAIL", name, "" if ok else "  -> %s" % (detail,)))
    if not ok:
        FAILS.append(name)


def apart(fams, order):
    seq = [fams[i] for i in order]
    return sorted(order) == list(range(len(fams))) and all(a != b for a, b in zip(seq, seq[1:]))


def main():
    print("-- the order that keeps neighbours of one family apart")
    f = ["choose", "choose", "arrange", "arrange", "arrange", "decide"]
    o = tp.spread(f)
    check("choose choose arrange arrange arrange decide has an order with no two neighbours alike", o and apart(f, o), o)
    check("an order already apart stays as it is", tp.spread(["a", "b", "a", "c"]) == [0, 1, 2, 3])
    check("four of five of one family has no such order", tp.spread(["a", "a", "a", "a", "b"]) is None)
    check("three of five does: a b a b a", apart(["a", "a", "a", "b", "b"], tp.spread(["a", "a", "a", "b", "b"])))
    parts = [0, 0, 0, 1, 1, 1]
    f2 = ["choose", "arrange", "choose", "build", "decide", "build"]
    o2 = tp.spread(f2, parts)
    check("a self-check's Part A stays before Part B", o2 and apart(f2, o2) and [parts[i] for i in o2] == sorted(parts), o2)
    check("... and when only crossing the parts would keep them apart, there is no order",
          tp.spread(["a", "a", "b"], [0, 0, 1]) is None)

    print("\n-- the plan of a module's questions")
    rows = [{"sid": "1.%d" % i, "task_type": "decision", "level": lv} for i, lv in enumerate((2, 3, 4, 3, 5), 1)]
    p = tp.plan(rows)
    sc = [x["self_check"] for x in p["sub_ilos"]]
    mc = [x["module_check"] for x in p["sub_ilos"]]
    check("every Sub-ILO gets a self-check and a module-check kind", all(sc) and all(mc), p["sub_ilos"])
    check("... of two families", all(tp.family(a) != tp.family(b) for a, b in zip(sc, mc)))
    check("... each reaching the Sub-ILO's level", all(tp.LEVELS[m]["ceiling"] >= r["level"] for r, m in zip(rows, sc)))
    check("a self-check question from Apply up is rich, never choose or arrange",
          all(tp.family(m) not in ("choose", "arrange") for r, m in zip(rows, sc) if r["level"] >= 3), sc)
    used = Counter(tp.family(m) for m in sc + mc)
    check("the module uses five families or more", len(used) >= 5, used)
    check("no mechanic is planned three times", max(Counter(sc + mc).values()) <= 2, Counter(sc + mc))
    check("one challenge question where a Sub-ILO asks Apply or higher",
          any(tp.MEDIA[m].get("part") == "challenge" for m in sc + mc), sc + mc)
    fams = [tp.family(s["mechanic"]) for s in p["module_check"]]
    check("the module check's slots: no two neighbours of one family", all(a != b for a, b in zip(fams, fams[1:])), fams)
    check("a decision Sub-ILO is never asked on equipment",
          not set(sc + mc) & set(tp.TP["equipment_mechanics"]), sc + mc)
    hands = tp.plan([{"sid": "2.1", "task_type": "fixed_sequence", "level": 3}])
    check("a hands-on Sub-ILO is asked by operating first", tp.family(hands["sub_ilos"][0]["self_check"]) == "operate", hands)
    two = tp.plan([{"sid": "3.1", "task_type": "decision", "level": 2}, {"sid": "3.2", "task_type": "decision", "level": 3}])
    check("a module of two Sub-ILOs still gets a module check of five", len(two["module_check"]) == 5, two["module_check"])
    fams2 = [tp.family(s["mechanic"]) for s in two["module_check"]]
    check("... kept apart by family", all(a != b for a, b in zip(fams2, fams2[1:])), fams2)

    print("\n-- the play mechanics: engine, level and family for each; pools; the course-made kinds")
    NEW = ["operate_system", "read_meter", "find_the_limit", "predict_curve", "fill_form", "radio_call",
           "tank_test", "radar_traffic", "clear_inbox", "dock_plan", "open_phase"]
    check("every mechanic has an engine, a level and a family", all(tp.MEDIA[m].get("engine") and m in tp.LEVELS and tp.MEDIA[m].get("family")
                                                                  for m in tp.MEDIA), [m for m in tp.MEDIA if m not in tp.LEVELS])
    check("the eleven new mechanics are in the registry, in English only",
          all(m in tp.MEDIA and set(k for k in tp.MEDIA[m] if k in ("lv", "ru")) == set() and tp.MEDIA[m]["en"] for m in NEW))
    kinds = {k: v for k, v in tp._MEDIA_FILE["answer_kinds"].items() if not k.startswith("_")}
    kind_of = {m: k for k, v in kinds.items() for m in v["mechanics"]}
    check("every mechanic is in one way of answering, and its engine is listed in that way and no other",
          set(kind_of) == set(tp.MEDIA) and all(tp.engine(m) in kinds[kind_of[m]]["engines"] for m in tp.MEDIA)
          and all(sum(e in v["engines"] for v in kinds.values()) == 1 for e in {tp.engine(m) for m in tp.MEDIA}))
    check("levels: predict_curve 2-4, read_meter 3, radio_call 3-5, dock_plan 4-5, open_phase 4",
          (tp.LEVELS["predict_curve"]["typical"], tp.LEVELS["predict_curve"]["ceiling"]) == (2, 4)
          and tp.LEVELS["read_meter"]["typical"] == 3 and tp.LEVELS["radio_call"]["ceiling"] == 5
          and tp.LEVELS["dock_plan"]["ceiling"] == 5 and tp.LEVELS["open_phase"]["typical"] == 4)
    pool = lambda tt: set(tp._pool(tt))
    check("a course-made mechanic is never in a pool; operate_system and read_meter only where hands do the work",
          not any(tp.is_course_made(m) for m in pool("decision") | pool("fixed_sequence"))
          and {"operate_system", "read_meter"} <= pool("fixed_sequence") and not {"operate_system", "read_meter"} & pool("decision")
          and "radio_call" in pool("team_behaviour"))
    tp.set_frame("tablet")
    old = pool("fixed_sequence")
    tp.set_frame("play")
    check("outside the play frame no new mechanic is offered", not old & set(NEW) and {"scenario", "panel_operate"} <= old, old & set(NEW))
    check("course_made: a gas course has tank_test, a VTS course radar_traffic, an IT course clear_inbox, a project course "
          "dock_plan, an electrical course open_phase, a general one none",
          tp.course_made("Gas Basic: LNG and LPG") == ["tank_test"] and tp.course_made("VTS Operator") == ["radar_traffic"]
          and tp.course_made("Information Technology for Seafarers") == ["clear_inbox"]
          and tp.course_made("Project management") == ["dock_plan"] and tp.course_made("Electro-technical Officer") == ["open_phase"]
          and tp.course_made("Basic Safety Training") == [] and tp.course_made("Meteorology") == [],
          [tp.course_made(x) for x in ("Gas Basic: LNG and LPG", "Basic Safety Training")])
    check("... and a module's own words pick among them", tp.course_made("VTS gas", "tank atmosphere") == ["tank_test"]
          and tp.course_made("VTS gas", "radar traffic") == ["radar_traffic"] and tp.course_made("VTS gas", "history") == [])
    sets = [[["1.1", "single_choice"], ["1.2", "multi_select"], ["1.3", "compare"], ["1.4", "critique"]],
            [["1.1", "categorise"], ["1.2", "match"], ["1.3", "single_choice"]]]
    check("the fixture breaks the limits", len(tp.engine_findings([[m for _, m in st] for st in sets])) >= 3)
    opts = lambda si, i: ["scenario", "operate_system", "order", "hotspot", "read_meter", "fill_form", "radio_call", "calculate"]
    tp.balance(sets, opts)
    found = tp.engine_findings([[m for _, m in st] for st in sets])
    check("balance puts it right: no engine twice in a row, none over a third, ask at most a quarter", not found, (found, sets))
    check("a module of three questions may use each engine once", not tp.engine_findings([["ask", "stream", "incident"]]))

    print("\n%d failed" % len(FAILS) if FAILS else "\nall passed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
