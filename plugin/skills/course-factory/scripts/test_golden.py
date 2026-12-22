# -*- coding: utf-8 -*-
"""test_golden - the golden modules: copied whole, built in a fresh copy, and any look that changed is named.

    python test_golden.py          (no browser: a stand-in for build_module.py)
"""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import content_script as cs  # noqa: E402
import golden as g  # noqa: E402

bad = 0
FAKE = '''import json, os, sys
from PIL import Image, ImageDraw
course = sys.argv[1]; here = os.path.dirname(os.path.abspath(__file__))
how = json.load(open(os.path.join(here, "how.json")))
if "--wait" not in sys.argv and how.get("slow"):
    print("STILL BUILDING M01"); sys.exit(0)
w = os.path.join(course, "working_claude", "_build", "walk", "M01"); os.makedirs(os.path.join(w, "sheets"))
for n in ("s01_k1", "s02_k1", "sheets/MODULE"):
    im = Image.new("RGB", (200, 150), (255, 255, 255)); d = ImageDraw.Draw(im)
    x = 10 + (how.get("shift", 0) if n == "s02_k1" else 0)
    d.rectangle((x, 20, x + 80, 60), fill=(10, 30, 90)); im.save(os.path.join(w, n + ".png"))
print(how["says"]); sys.exit(0 if "CLEAN" in how["says"] else 1)
'''


def check(name, ok, got=""):
    global bad
    bad += 0 if ok else 1
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "\n       got: %s" % str(got)[:900]))


def call(*a):
    b = io.StringIO()
    with contextlib.redirect_stdout(b), contextlib.redirect_stderr(b):
        code = g.main(list(a))
    return code, b.getvalue()


def main():
    tmp = tempfile.mkdtemp(prefix="cf_golden_test_")
    try:
        course, home = os.path.join(tmp, "course"), os.path.join(tmp, "home")
        wc = os.path.join(course, "working_claude")
        for d in ("script", "fact_check", "_build/walk", "retrieval"):
            os.makedirs(os.path.join(wc, d))
        os.makedirs(os.path.join(course, "modules", "module01"))
        script = {"module": 1, "title": "T", "screens": [{"id": "s01", "kind": "slide", "title": "A", "text": "b", "layout": "steps"}]}
        cs.save(os.path.join(wc, "script", "M01.json"), script)
        for p in ("script/M02.json", "fact_check/M01.json", "fact_check/M02.json", "ilo_map.json", "FACTORY_PIN.json", "retrieval/x.json"):
            io.open(os.path.join(wc, p), "w").write("{}")
        io.open(os.path.join(course, "modules", "module01", "a.txt"), "w").write("x")
        code, out = call("add", course, "--module", "1", "--name", "pumps", "--home", home)
        check("a script nobody approved is no golden module", code == 2 and "not approved" in out, out)
        cs.save(os.path.join(wc, "script", "M01.json"), dict(script, status="approved", approved_hash=cs.content_hash(script)))
        code, out = call("add", course, "--module", "1", "--name", "pumps", "--home", home)
        have = {os.path.relpath(os.path.join(r, f), os.path.join(home, "inputs", "pumps")).replace("\\", "/")
                for r, _, fs in os.walk(os.path.join(home, "inputs", "pumps")) for f in fs}
        check("added with what its build reads: not another module's files, the pin or old builds", code == 0 and have == {
            "working_claude/script/M01.json", "working_claude/fact_check/M01.json", "working_claude/ilo_map.json", "modules/module01/a.txt"}, have)

        g.BUILD = os.path.join(tmp, "fake_build.py")
        io.open(g.BUILD, "w").write(FAKE)
        how = lambda **k: json.dump(k, open(os.path.join(tmp, "how.json"), "w"))
        how(says="MODULE CLEAN M01", slow=True)
        code, out = call("run", "--home", home)
        check("a first clean build is not a pass: nobody has said how it should look", code == 1 and "nobody has accepted" in out
              and "MODULE CLEAN" in out, out)
        code, out = call("accept", "--by", "Anna", "--home", home)
        check("accepted by a named person", code == 0 and "2 pictures" in out, out)
        code, out = call("run", "--home", home)
        check("the same build again passes", code == 0 and out.startswith("PASS"), out)
        how(says="MODULE CLEAN M01", shift=3)
        code, out = call("run", "--home", home)
        check("a slide moved by 3 px is named, the one that did not move is not", code == 1 and "1 picture(s) look different: s02_k1.png" in out, out)
        look = out.split("look: ")[-1].strip()
        check("... with one picture of old beside new", os.path.isfile(look), look)
        how(says="FAIL M01 - words spill")
        code, out = call("run", "--home", home)
        check("a build that fails fails, with its own words", code == 1 and "words spill" in out, out)
        code, out = call("accept", "--by", "Anna", "--home", home)
        check("... and cannot be accepted", code == 1 and "not clean" in out, out)
        how(says="MODULE CLEAN M01")
        all_ = g.cards(home)
        all_["pumps"]["seconds"] = -1000
        g.save(os.path.join(home, "golden.json"), all_)
        code, out = call("run", "--home", home)
        check("a build far slower than the accepted one fails", code == 1 and "slower than its limit" in out, out)
        code, out = call("status", "--home", home)
        check("status names the layouts nobody covers", code == 0 and "layouts nobody covers" in out and "compare" in out and " steps" not in
              out.split("layouts nobody covers")[1].splitlines()[0], out)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("\n%s" % ("all passed" if not bad else "%d FAILED" % bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
