# -*- coding: utf-8 -*-
"""test_photo_shelf - photographs are found and looked at before the script is written, and the skeleton uses only those.

    python test_photo_shelf.py
"""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import photo_search as ps  # noqa: E402
import photo_shelf as sh  # noqa: E402

bad = 0


def check(name, ok, got=""):
    global bad
    bad += 0 if ok else 1
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "\n       got: %s" % str(got)[:900]))


def main():
    from PIL import Image
    tmp = tempfile.mkdtemp(prefix="cf_shelf_test_")
    try:
        course, lib = os.path.join(tmp, "course"), os.path.join(tmp, "Gas Library", "assets")
        os.makedirs(os.path.join(lib, "photos"))
        os.makedirs(os.path.join(course, "modules", "module02", "assets", "img"))
        recs = []
        for k, (name, says, more) in enumerate((
                ("vent", "A vent mast with its outlet above the tank deck of a gas ship", {}),
                ("vent2", "A second vent mast, painted white, on a gas ship", {}),
                ("pump", "A cargo pump on the tank deck of a gas ship", {}),
                ("ai", "A vent mast on a ship", {"ai_generated": True}),
                ("wrong", "A vent mast on a ship", {"subject_verdict": {"verdict": "wrong"}}))):
            Image.new("RGB", (40, 30), (k * 40, 90, 90)).save(os.path.join(lib, "photos", name + ".jpg"))
            recs.append(dict({"id": name, "file": "assets/photos/%s.jpg" % name, "kind": "photo", "description": says, "sha256": "h" + name}, **more))
        index = os.path.join(lib, "ASSETS.json")
        json.dump({"assets": recs}, open(index, "w", encoding="utf-8"))
        json.dump({"m02_vent2.jpg": {"sha256": "hvent2"}},
                  open(os.path.join(course, "modules", "module02", "assets", "img", "_photo_meta.json"), "w", encoding="utf-8"))
        sh.points = lambda c, m: ([("1.1", 0, "vent mast outlet height"), ("1.1", 1, "crew duties under the code")], {"1.1": "vent mast"})
        asked = []

        def web(q, n, out, budget):
            asked.append(q)
            return {"candidates": [{"n": 1, "title": "File:Crew.jpg", "page_url": "https://x/crew", "size": "2000x1500", "licence": "CC BY",
                                    "description": "A crew at a muster station"}]}
        shelf, busy = sh.make(course, 1, indexes=[index])
        ids = [p["id"] for p in shelf["photos"]]
        check("a point gets the photographs of its thing; not a generated one, a wrong one, or one another module shows", ids == ["vent"], ids)
        check("nothing is kept until somebody has looked, and there is a sheet to look at",
              sh.kept(course, 1) == {} and os.path.isfile(shelf["sheets"][0]), shelf["sheets"])
        try:
            sh.keep(course, 1, 1, "")
            check("a photograph cannot be kept without saying what it shows", False)
        except SystemExit:
            check("a photograph cannot be kept without saying what it shows", True)
        sh.keep(course, 1, 1, "Vent mast above the tank deck")
        check("a kept photograph stands at its point, with the words of the one who looked",
              [p["shows"] for p in sh.kept(course, 1)[("1.1", 0)]] == ["Vent mast above the tank deck"], sh.kept(course, 1))
        shelf, busy = sh.make(course, 1, web=True, indexes=[index], search=web, about=["cargo pump"])
        check("the web is asked only for the points the libraries are thin on", len(asked) == 3 and not busy, asked)
        check("--about adds the real things the module speaks of", [p.get("id") for p in shelf["photos"] if ["about", 0] in p["points"]][:1] == ["pump"],
              shelf["photos"])
        check("made again, what was kept stays kept", len(sh.kept(course, 1).get(("1.1", 0)) or []) == 1, sh.kept(course, 1))

        def busy_web(*a, **k):
            raise ps.CommonsBusy("busy")
        shelf, busy = sh.make(course, 1, web=True, indexes=[index], search=busy_web)
        check("Commons too busy is said, never read as no photographs", busy, busy)
        check("a module with no shelf says None, not an empty shelf", sh.kept(course, 3) is None)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("\n%s" % ("all passed" if not bad else "%d FAILED" % bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
