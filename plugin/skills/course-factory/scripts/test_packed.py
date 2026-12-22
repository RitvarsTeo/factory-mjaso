# -*- coding: utf-8 -*-
"""test_packed - a photograph named only inside a played task's packed data is seen by everything that reads pages: it stays
in the module, its credit is listed, a changed one is judged again, and a lost one stops the build.

    python test_packed.py
"""
from __future__ import annotations

import base64
import io
import json
import os
import shutil
import struct
import sys
import tempfile
import zlib

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(os.path.dirname(HERE), "compile", "scripts"), HERE]
import check_cache  # noqa: E402
import compile_course as cc  # noqa: E402
import compile_module as cm  # noqa: E402
import packed  # noqa: E402

N = [0, 0]


def check(name, ok, detail=""):
    N[0 if ok else 1] += 1
    print(("  ok    " if ok else "  FAIL  ") + name + (("  -> " + str(detail)[:600]) if detail and not ok else ""))


def png(w=8, h=6):
    part = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d) & 0xffffffff)
    return (b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + part(b"IDAT", zlib.compress(b"".join(b"\0" + b"\x40" * (3 * w) for _ in range(h)))) + part(b"IEND", b""))


def page(*tasks):
    return "<html><body>%s</body></html>" % "".join(
        '<section class="scr" data-script="%s"><div class="lab" data-lab="play" data-play="%s"></div></section>'
        % (i, base64.b64encode(json.dumps(t).encode("utf-8")).decode("ascii")) for i, t in tasks)


tmp = tempfile.mkdtemp(prefix="packed_")
try:
    md = os.path.join(tmp, "module01")
    img = os.path.join(md, "assets", "img")
    for d in (img, os.path.join(md, "tasks"), os.path.join(md, "presentation")):
        os.makedirs(d)
    for n in ("office.png", "desk.png", "spare.png"):
        io.open(os.path.join(img, n), "wb").write(png())
    meta = {n: {"description": n[:-4], "author": "A. Person", "licence": "CC BY 4.0", "source": "Wikimedia Commons",
                "url_or_origin": "https://example.org/" + n} for n in ("office.png", "desk.png", "spare.png")}
    cm.cs.save(os.path.join(img, "_photo_meta.json"), meta)
    task = os.path.join(md, "tasks", "sc1.html")
    text = page(("q01", {"photo": {"src": "../assets/img/office.png"}}), ("q02", {"html": '<img src="../assets/img/desk.png" alt="Desk">'}))
    io.open(task, "w", encoding="utf-8").write(text)

    check("both ways a packed task names a picture are read", packed.pictures(text) == ["../assets/img/office.png", "../assets/img/desk.png"], packed.pictures(text))
    check("a page with nothing packed, or with a packed text that is damaged, stays as it is",
          packed.unpacked("<p>x</p>") == "<p>x</p>" and packed.unpacked('<i data-play="abc"></i>') == '<i data-play="abc"></i>')
    left, _ = cm.ship_only_shown(md)
    check("the build puts aside only the picture no page shows", left == ["spare.png"] and sorted(os.listdir(img)) == ["_photo_meta.json", "_unused", "desk.png", "office.png"], (left, os.listdir(img)))
    used = cm.cs.load(os.path.join(img, "_photo_meta.json"))["office.png"].get("used_in", "")
    check("... and its record says which question shows it", used == "M01 tasks, q01", used)
    rows = [r[1] for r in cc.credit_rows(tmp, [{"code": "module01"}])]
    check("the credits page lists a played task's photographs", rows == ["office.png", "desk.png"], rows)

    was = check_cache.fingerprints(task, False, "s")
    io.open(os.path.join(img, "desk.png"), "wb").write(png(9, 6))
    check("a changed photograph makes the page a new one for the checks", was != check_cache.fingerprints(task, False, "s"))

    check("every picture there: nothing to say", cm.lost_pictures(md) == [], cm.lost_pictures(md))
    os.replace(os.path.join(img, "office.png"), os.path.join(img, "_unused", "office.png"))
    io.open(os.path.join(img, "desk.png"), "wb").write(b"not a picture")
    got = cm.lost_pictures(md)
    check("a picture that is gone and one that cannot be read are each a problem of the build", len(got) == 2
          and "tasks/sc1.html: its picture ../assets/img/office.png is not there" in got[0] and "desk.png cannot be read" in got[1], got)
finally:
    shutil.rmtree(tmp, ignore_errors=True)
print("\n%d passed, %d failed" % tuple(N))
sys.exit(1 if N[1] else 0)
