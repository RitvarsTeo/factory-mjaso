# -*- coding: utf-8 -*-
"""packed - what a played task page (course-task-ux/assets/gb_play.js) carries packed in data-play="...".

The whole task sits there in base64: its words, and the names of its photographs. Whoever looks in a page for the pictures
it shows reads it through here - the packed text alone names nothing, and a picture nobody finds is put aside."""
from __future__ import annotations

import base64
import os
import re
import sys
from urllib.parse import unquote

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "course-visuals", "scripts"))
from image_size import pixel_size  # noqa: E402

DATA = re.compile(r'\bdata-play="([A-Za-z0-9+/=]+)"')
REF = re.compile(r'(?:\.\./)+assets/[^"\\()<>?#]+?\.(?:jpe?g|png|webp|gif|svg)\b', re.I)
SIZED = (".jpg", ".jpeg", ".png", ".webp", ".gif")


def _plain(m):
    try:
        return 'data-play="%s"' % base64.b64decode(m.group(1)).decode("utf-8")
    except ValueError:
        return m.group(0)


def unpacked(page):
    """the page with every packed task in its place as readable text"""
    return DATA.sub(_plain, page or "")


def pictures(page):
    """the pictures the packed tasks of a page name, as the page writes them (../assets/img/tank.jpg)"""
    out = []
    for m in DATA.finditer(page or ""):
        out += [x for x in REF.findall(_plain(m)) if x not in out]
    return out


def missing(page, folder):
    """["../assets/img/tank.jpg is not there"] - the packed pictures a page in this folder would show as an empty panel"""
    out = []
    for ref in pictures(page):
        p = os.path.join(folder, unquote(ref))
        if not os.path.isfile(p):
            out.append("%s is not there" % ref)
        elif not os.path.getsize(p) or p.lower().endswith(SIZED) and not pixel_size(p):
            out.append("%s cannot be read as a picture" % ref)
    return out
