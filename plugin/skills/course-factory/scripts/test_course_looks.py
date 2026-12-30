"""python test_course_looks.py - one photograph in more than two modules is named, by the photo plan's own rule for one source"""
import json
import os
import sys
import tempfile

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import course_looks as cl  # noqa: E402

BAD = []


def check(name, ok, got=""):
    print("%s %s%s" % ("ok  " if ok else "FAIL", name, "" if ok else "  -> %s" % (got,)))
    if not ok:
        BAD.append(name)


def picture(path, seed):
    im = Image.new("RGB", (900, 600), (90, 100, 110))
    d = ImageDraw.Draw(im)
    for k in range(40):
        x, y = (k * 97 * seed) % 800, (k * 61 * (seed + 3)) % 500
        d.rectangle((x, y, x + 60 + seed * 7, y + 40 + k), fill=((k * 31 * seed) % 255, (k * 53) % 255, (seed * 77 + k * 9) % 255))
    im.save(path)


with tempfile.TemporaryDirectory() as top:
    def put(mod, name, seed, rec):
        img = os.path.join(top, mod, "assets", "img")
        os.makedirs(img, exist_ok=True)
        picture(os.path.join(img, name), seed)
        with open(os.path.join(img, "_photo_meta.json"), "w", encoding="utf-8") as f:
            json.dump({name: rec}, f)
    put("module01", "a.png", 1, {"url_or_origin": "https://upload.wikimedia.org/wikipedia/commons/1/1a/Pump_a.jpg"})
    put("module02", "b.png", 2, {"url_or_origin": "https://commons.wikimedia.org/wiki/File:Pump_a.jpg"})
    mods = ["module01", "module02"]
    check("a source in two modules is allowed", cl.photo_notes(top, mods) == [], cl.photo_notes(top, mods))
    put("module03", "c.png", 4, {"url_or_origin": "https://commons.wikimedia.org/wiki/File:Pump_a.jpg"})
    put("module04", "d.png", 5, {"url_or_origin": "https://example.org/valve.jpg"})
    got = cl.photo_notes(top, mods + ["module03", "module04"])
    check("in three it is named once, whichever address its records give", len(got) == 1 and "in 3 modules" in got[0], got)
    check("... and another picture is not", "module04" not in " ".join(got), got)

print("\n%s" % ("ALL PASS" if not BAD else "%d FAILED" % len(BAD)))
sys.exit(1 if BAD else 0)
