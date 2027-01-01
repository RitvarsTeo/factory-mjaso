"""Tests for course_gate.py's reading of the Stage 2 outcome review: the TLA the expert signed for each Sub-ILO.
Run: python test_course_gate.py"""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import content_script as cs  # noqa: E402
import course_gate  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print("  %s  %s%s" % ("ok  " if ok else "FAIL", name, "" if ok else "  -> %s" % (detail,)))
    if not ok:
        FAILS.append(name)


def main():
    tmp = tempfile.mkdtemp(prefix="course_gate_")
    try:
        c = os.path.join(tmp, "course")
        os.makedirs(os.path.join(c, "working_claude"))
        p = os.path.join(c, "working_claude", "pedagogy_review.json")
        rows = {"2.1": {"proposed": {"level": 3, "tla": "desktop-sim", "how": "Run the booster pump in series with the heater."}},
                "2.2": {"proposed": {"level": 2, "tla": "Confusable-set sort", "how": "Sort the cargoes."}},
                "2.3": {"proposed": {"level": 4, "tla": "a TLA nobody knows", "how": "-"}},
                "2.4": {"proposed": {"level": 4}}}
        print("-- the TLA the expert signed at Stage 2")
        check("no review: nothing signed, the factory picks as before", course_gate.signed_tlas(c, 2) == {})
        cs.save(p, {"modules": {"2": {"rows": rows}}})
        check("a review the expert has not signed (no \"ready\") gives nothing",
              course_gate.signed_tlas(c, 2) == {} and course_gate.signed_review(c) is None)
        cs.save(p, {"ready": {"by": "Anna Liepa"}, "modules": {"2": {"rows": rows}}})
        check("... nor one whose \"ready\" has no date", course_gate.signed_tlas(c, 2) == {})
        cs.save(p, {"ready": {"by": "Anna Liepa", "on": "2026-11-04"}, "modules": {"2": {"rows": rows}}})
        got = course_gate.signed_tlas(c, 2)
        check("signed: each row's TLA by its key or its full name, with its brief, level, placement and task type",
              got.get("2.1") == {"tla": "desktop-sim", "name": "Desktop simulation task", "level": 3, "place": "equipment",
                                 "how": "Run the booster pump in series with the heater.", "task_type": "fixed_sequence"}
              and got.get("2.2", {}).get("tla") == "confusable-sort" and got["2.2"]["place"] == "tablet", got)
        check("a row with no TLA, or one that is not the pool's, is left out", set(got) == {"2.1", "2.2"}, sorted(got))
        check("another module's rows are its own", course_gate.signed_tlas(c, 3) == {})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("\n%s" % ("all passed" if not FAILS else "%d failed: %s" % (len(FAILS), ", ".join(FAILS))))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
