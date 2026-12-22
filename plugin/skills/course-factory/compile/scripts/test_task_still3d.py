# -*- coding: utf-8 -*-
"""test_task_still3d - a task screen whose figure is a 3D-kit scene (.kit3d.json) shows a still PNG of it.

    python test_task_still3d.py

  * the figure compiles to an <img> of a PNG the build drew, not a refusal;
  * the picture carries no viewer button (the page it is drawn from hides them with &still=1);
  * a second build finds the picture by the hash of the scene and draws nothing.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import kit3d_still as ks  # noqa: E402
import task_pages as tp  # noqa: E402
import test_compile_module as tcm  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " - %s" % (detail,)))
    if not ok:
        FAILS.append(name)


ex = os.path.join(ks.KIT, "examples")
spec_file = os.path.join(ex, sorted(f for f in os.listdir(ex) if f.endswith(".kit3d.json"))[0])
tmp = tempfile.mkdtemp(prefix="t3still-")
try:
    shutil.copy(spec_file, os.path.join(tmp, "s01.kit3d.json"))
    probs = []
    q = {"id": "q01", "mechanic": "show", "visual": "the scene"}
    fig = tp.figure_for(q, {"figure": "s01.kit3d.json", "alt": "the scene"}, tmp, None, probs, "q01", show_only=True)
    check("a task screen with a kit3d figure compiles", fig is not None and not probs, probs)
    html = fig.html(False) if fig else ""
    check("it shows an <img> of a PNG", '<img' in html and ".png" in html and "kit3d" not in html.replace("still3d", ""), html)
    png = os.path.join(tmp, "assets", "img", "still3d")
    files = os.listdir(png) if os.path.isdir(png) else []
    p = os.path.join(png, files[0]) if files else ""
    head = open(p, "rb").read(8) if p else b""
    check("the file is a PNG", head == b"\x89PNG\r\n\x1a\n", head)
    t0 = os.path.getmtime(p) if p else 0
    fig2 = tp.figure_for(q, {"figure": "s01.kit3d.json", "alt": "the scene"}, tmp, None, [], "q01", show_only=True)
    check("a rebuild keeps the picture (cached by the scene's hash)", fig2 is not None and os.path.getmtime(p) == t0 and len(os.listdir(png)) == 1)

    # no viewer button is visible on the page the still is drawn from
    spec = open(spec_file, encoding="utf-8").read()
    import base64, urllib.parse, http.server, threading
    h = lambda *a, **k: http.server.SimpleHTTPRequestHandler(*a, directory=ks.SKILLS, **k)  # noqa: E731
    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), lambda *a, **k: Q(*a, directory=ks.SKILLS, **k))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    qs = urllib.parse.urlencode({"spec": "data:application/json;base64," + base64.b64encode(spec.encode()).decode(), "w": 1280, "h": 720, "still": 1})
    url = "http://127.0.0.1:%d/course-visuals/kit3d/studio3d.html?%s" % (srv.server_address[1], qs)
    plan = os.path.join(tmp, "plan.json")
    json.dump([{"url": url, "wait": "window.k3ready", "settle": 600,       # a row of the list of names is no viewer button
                "probe": "JSON.stringify([].filter.call(document.querySelectorAll('button:not(.k3-row)'), function(b){return b.offsetParent !== null}).length)"},
               {"url": url + "&nolabels=1", "wait": "window.k3ready", "settle": 600,
                "probe": "JSON.stringify([document.querySelectorAll('.k3-row').length > 0, document.getElementById('box').innerText.trim()])"}], open(plan, "w"))
    r = subprocess.run(["node", ks.SHOT, plan], capture_output=True, text=True, timeout=300)
    srv.shutdown()
    out, tap = (json.loads(x) for x in r.stdout.strip().splitlines()[-2:]) if r.stdout.strip() else ({}, {})
    check("no visible button in the still's page", out.get("probe") == "0", r.stdout + r.stderr)
    check("a tap still says no part's name, not in the list either", tap.get("probe") == '[true,""]', r.stdout + r.stderr)
finally:
    shutil.rmtree(tmp, ignore_errors=True)


def three_d_course(tmp, specs):
    """a module whose questions q01.. stand on the given 3D scenes: (script, build sheet, module folder, figures folder)"""
    qs = [{"id": "q%02d" % n, "kind": "self-check", "set": "SC1", "mechanic": "single_choice", "question": "Which is it?",
           "options": ["One", "Two"], "correct": "A", "feedback": "It is one.", "visual": "a scene"} for n in range(1, len(specs) + 1)]
    script = tcm.script(screens=[{"id": "t01", "kind": "task-slide", "opens": "SC1", "title": "Self-check 1", "text": "Now.",
                                  "minutes": 4}] + qs)
    c, md = tcm.new_course(tmp, script, build=False)
    figdir = os.path.join(c, "working_claude", "figures", "M01")
    for n, spec in enumerate(specs, 1):
        open(os.path.join(figdir, "q%02d.kit3d.json" % n), "w", encoding="utf-8").write(spec)
    build = {"screens": {q["id"]: {"figure": "%s.kit3d.json" % q["id"], "alt": "a scene"} for q in qs}}
    return script, build, md, figdir


def scene(n):
    return json.dumps({"parts": [{"id": "t", "type": "box"}], "label": "scene %d" % n})


print("\n-- a module's missing stills: each once, a few at a time, whole files only")
drawn, busy, lock, real = [], [0, 0], threading.Lock(), (ks.subprocess.run, ks.os.replace)


def fake_renderer(cmd, **kw):
    """shot3d.mjs without a browser: writes the picture the plan asks for, a moment later"""
    if ks.SHOT not in cmd:
        return real[0](cmd, **kw)
    step = json.load(open(cmd[2], encoding="utf-8"))[0]
    with lock:
        busy[0] += 1
        busy[1] = max(busy)
        drawn.append(step["url"])
    time.sleep(0.4)
    open(step["out"], "wb").write(tcm.png(64, 36))
    with lock:
        busy[0] -= 1
    probe = json.dumps({"size": [1280, 720], "boxes": [["t", [10, 10, 200, 200]]]})
    return types.SimpleNamespace(returncode=0, stdout=json.dumps({"probe": probe}), stderr="")


tmp = tempfile.mkdtemp(prefix="t3many-")
try:
    ks.subprocess.run = fake_renderer
    put = []
    ks.os.replace = lambda src, dst: (put.append((src, dst)), real[1](src, dst))[1]
    rel, why = ks.still_png(scene(0), os.path.join(tmp, "one"), tap=True)
    ks.os.replace = real[1]
    check("a tap still's files are put in place in one step each, the tap boxes first",
          not why and [os.path.splitext(d)[1] for _, d in put] == [".json", ".png"]
          and all(os.path.dirname(s) == os.path.dirname(d) and s != d for s, d in put), (why, put))
    check("... and no temporary file is left", not [f for _, _, fs in os.walk(os.path.join(tmp, "one")) for f in fs if f.endswith(".tmp")])
    del drawn[:]
    specs = [scene(n) for n in (1, 2, 3, 4, 5, 1, 2)]                # two questions repeat a scene
    script, build, md, figdir = three_d_course(os.path.join(tmp, "many"), specs)
    said = set(tp.cm._SAID)
    check("the missing stills are the module's scenes, each once", len(ks.missing(script, build, md, figdir)) == 5 and not drawn,
          (ks.missing(script, build, md, figdir), drawn))
    check("... counting them says nothing and draws nothing", tp.cm._SAID == said and not os.path.isdir(os.path.join(md, "assets", "img", "still3d")))
    busy[1] = 0
    pages, probs, _ = tp.compile_tasks(script, build, md, figdir, "test", True)
    check("the task pages draw each once, three at a time", len(drawn) == 5 and busy[1] == 3, (len(drawn), busy[1]))
    check("... and nothing is missing after", ks.missing(script, build, md, figdir) == [])
finally:
    ks.subprocess.run, ks.os.replace = real
    shutil.rmtree(tmp, ignore_errors=True)

tmp = tempfile.mkdtemp(prefix="t3same-")
try:
    # two scenes at rest: a scene with anything moving is caught at whatever moment the browser got to, drawn alone too
    specs = [open(os.path.join(ex, "kit_airlock.kit3d.json"), encoding="utf-8").read().strip(), scene(1)]
    script, build, md, figdir = three_d_course(tmp, specs)
    ks.prerender(script, build, md, figdir)
    same = []
    for n, spec in enumerate(specs):
        rel, why = ks.still_png(spec, os.path.join(tmp, "alone%d" % n))
        together = os.path.join(md, rel)
        same.append(not why and os.path.isfile(together)
                    and open(together, "rb").read() == open(os.path.join(tmp, "alone%d" % n, rel), "rb").read())
    check("drawn together, a still is byte for byte the one drawn alone", same == [True, True], same)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print("\n%d failed" % len(FAILS) if FAILS else "\nall passed")
sys.exit(1 if FAILS else 0)
