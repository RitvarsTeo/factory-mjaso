# -*- coding: utf-8 -*-
"""test_reviewer_trial - the module with planted faults and the score of a review of it. No browser: make is run without its
walk.

    python test_reviewer_trial.py
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import reviewer_trial as rt  # noqa: E402
import walk_review as wr  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
PASS, FAIL = [], []
GATES = ("text cut off", "overlap", "low contrast", "half empty", "no picture of a thing", "wrong picture",
         "same point", "obvious answer", "callout on nothing", "instructor-only text", "three alike layouts")


def check(name, ok, detail=""):
    (PASS if ok else FAIL).append(name)
    print(("  ok    " if ok else "  FAIL  ") + name + (("  -> " + str(detail)[:700]) if detail and not ok else ""))


def review(tmp, fails, by="Sonnet subagent"):
    p = os.path.join(tmp, "visual.json")
    Path(p).write_text(json.dumps({"reviewed_by": by, "notes": {}, "fails": [
        {"unit": u, "gate": g, "what": w} for u, g, w in fails]}), encoding="utf-8")
    return p


def main():
    tmp = tempfile.mkdtemp(prefix="reviewer_trial_")
    try:
        folder = os.path.join(tmp, "trial")
        rc, lines = rt.make(folder, walk=False)
        key = wr.load_json(rt.answers_file(folder), {})
        course = os.path.join(folder, "course")
        deck = wr.deck_file(course, 1)
        html = Path(deck).read_text(encoding="utf-8")
        ids = wr.fingerprints(deck)[2]
        check("make: one module the walk review knows, its slides in the answers' order", rc == 0 and ids == key["slides"], lines)
        faults = key["faults"]
        check("... about twenty faults, at least 8 clean slides, about a third subtle", 18 <= len(faults) <= 24
              and len(key["clean"]) >= 8 and 0.25 <= sum(f["subtle"] for f in faults) / float(len(faults)) <= 0.45,
              (len(faults), len(key["clean"]), sum(f["subtle"] for f in faults)))
        check("... every kind of the reviewer's gates", all(any(f["fault"].startswith(g) for f in faults) for g in GATES))
        check("... no slide is both clean and faulty", not set(key["clean"]) & {u for f in faults for u in f["units"]})
        mix = wr.deck_mix(deck)
        alike = next(f for f in faults if f["fault"] == "three alike layouts")
        check("... the only three alike in a row are the planted ones, and words-only slides stay under the cap (the brief would "
              "name them)", [r[1] for r in mix["runs"]] == [alike["units"]] and len(mix["text_only"]) <= wr.text_only_cap() * mix["n"],
              mix)
        check("... the answers are beside the folder, never in it, and nothing in the module says which slide is planted",
              os.path.dirname(rt.answers_file(folder)) == tmp and not any(f["fault"] in html or f["what"] in html for f in faults)
              and not [p for p in Path(folder).rglob("*") if "answers" in p.name], rt.answers_file(folder))
        engine = Path(course, "modules", "module01", "assets")
        check("... the factory's own tokens, layouts and deck engine", all(
            (engine / n).read_bytes() == s.read_bytes() for n, s in (("tokens.css", rt.TEMPLATES / "tokens.css"),
                                                                      ("deck.css", rt.TEMPLATES / "deck.css"),
                                                                      ("gb_deck.js", rt.ENGINE))))

        every = [(f["units"][-1], f["gates"][0], "seen") for f in faults]
        rc, lines = rt.score(folder, review(tmp, every))
        check("score: every fault named is 100 %, no false alarm", rc == 0 and "%d of %d (100 %%)" % (len(faults), len(faults)) in lines[0]
              and "false alarms on 0 of %d" % len(key["clean"]) in lines[0], lines[:3])
        some = every[:5] + [(key["clean"][0], 9, "half empty"), (key["clean"][0], 5, "cut")]
        rc, lines = rt.score(folder, review(tmp, some))
        out = "\n".join(lines)
        check("score: found, missed by name, false alarms once a clean slide, the share", rc == 0
              and "Sonnet subagent found 5 of %d (%d %%) planted faults; missed %d; false alarms on 1 of %d" % (
                  len(faults), round(500.0 / len(faults)), len(faults) - 5, len(key["clean"])) in out
              and out.count("MISSED") == len(faults) - 5 and out.count("false alarm  %s" % key["clean"][0]) == 2
              and faults[-1]["what"] in out, out)
        check("... with the subtle and the hinted counted apart", "subtle: " in lines[1] and "without the hinted: " in lines[1], lines[1])
        before = sorted(str(p) for p in Path(folder).rglob("*"))
        p = os.path.join(tmp, "fixed.json")
        Path(p).write_text(json.dumps({"reviewed_by": "Sonnet subagent", "fails": [], "fixed_by_reviewer": [
            {"unit": u, "kind": "contrast", "what": "darkened the labels"} for u in (faults[0]["units"][0], key["clean"][0])]}),
            encoding="utf-8")
        rc, lines = rt.score(folder, p)
        check("... a fault the reviewer put right itself counts as found, and its fix on a clean slide is no false alarm",
              rc == 0 and "found 1 of %d" % len(faults) in lines[0] and "false alarms on 0 of" in lines[0]
              and any("fixed itself: darkened the labels" in x for x in lines), lines[:4])
        check("... and signs nothing",not os.path.isfile(wr.review_file(course, 1)) and before == sorted(str(p) for p in Path(folder).rglob("*")))
        for bad in ([("s99", 9, "x")], [(key["clean"][0], 2, "x")], [(key["clean"][0], 9, " ")]):
            check("score: a fail sign-visual would refuse is refused (%s)" % (bad,), rt.score(folder, review(tmp, bad))[0] == 2)
        check("score: no answers or no review is refused", rt.score(os.path.join(tmp, "other"), review(tmp, []))[0] == 2
              and rt.score(folder, os.path.join(tmp, "nope.json"))[0] == 2)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("\n%d passed, %d failed" % (len(PASS), len(FAIL)))
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
