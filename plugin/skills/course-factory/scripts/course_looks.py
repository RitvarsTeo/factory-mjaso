#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Two looks over the whole course that no single module's build can make.

    course_looks.py <course or modules folder> [--photos] [--contrast] [--modules 3,5]     (neither named: both)

PHOTOGRAPHS  one photograph shown in more than two modules: the same file, a crop or another size of the same web
             address, or nearly the same picture.
CONTRAST     the lines of the built question pages that stand under 3:1 against the pixels really behind them (the text
             made invisible, the screen photographed): white card text over a light photograph.

check_course_package.py lists both as "worth a look"; nothing here stops a package. Exit 0 nothing found, 1 found, 2 bad
input.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import glob
import hashlib
import io
import json
import os
import re
import sys
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [HERE, os.path.join(SKILLS, "course-visuals", "scripts"), os.path.join(SKILLS, "course-module-ux", "measure", "scripts")]

import browser_slots  # noqa: E402
import photo_search as ps  # noqa: E402
import workspace  # noqa: E402

MODULE = re.compile(r"^(?:module\d+|final\w*)$", re.I)
PHOTO = (".jpg", ".jpeg", ".png", ".webp")
MORE_THAN = 2               # modules a photograph may be in
NEAR = 4                    # bits of 64 two difference hashes may differ by and still be one picture
RATIO = 3.0
SIZES = ((1280, 800), (1024, 768))


def modules_of(folder):
    """the modules folder of a course (or the folder itself) and its module folder names"""
    try:
        work = workspace.work_folder(os.path.abspath(folder), create=False)
    except Exception:                                    # noqa: BLE001 - not a course folder: taken as it is
        work = folder
    under = os.path.join(work, workspace.MODULES)
    top = under if os.path.isdir(under) else os.path.abspath(folder)
    return top, sorted(d for d in os.listdir(top) if MODULE.match(d) and os.path.isdir(os.path.join(top, d)))


def instruments():
    """the factory's own photographs of instruments: one instrument is meant to be the same picture wherever it is used"""
    out = set()
    for p in glob.glob(os.path.join(SKILLS, "course-task-ux", "assets", "instruments", "*")):
        out.add(hashlib.sha256(io.open(p, "rb").read()).hexdigest())
    return out


def pictures(top, mods):
    """[(module, file name, bytes hash, web address or "", difference hash or None)] of the photographs the modules ship
    (assets\\img; _unused\\ and drawn stills are not photographs shown)"""
    out, own = [], instruments()
    for mod in mods:
        img = os.path.join(top, mod, "assets", "img")
        try:
            meta = json.load(io.open(os.path.join(img, "_photo_meta.json"), encoding="utf-8"))
        except (OSError, ValueError):
            meta = {}
        for name in sorted(os.listdir(img)) if os.path.isdir(img) else []:
            path = os.path.join(img, name)
            if not name.lower().endswith(PHOTO) or name.startswith("_") or not os.path.isfile(path):
                continue
            h = hashlib.sha256(io.open(path, "rb").read()).hexdigest()
            if h in own:
                continue
            rec = meta.get(name) if isinstance(meta, dict) and isinstance(meta.get(name), dict) else {}
            u = str(rec.get("url_or_origin") or "").strip()
            dh = ps.dhash_of(path)
            # a flat drawing or a plain ground hashes to almost nothing and would be "like" every other one
            if dh and not 8 <= bin(int(dh, 16)).count("1") <= 56:
                dh = None
            out.append((mod, name, h, ps.url_key(u) if re.match(r"https?://", u, re.I) else "", dh))
    return out


def same(a, b):
    """why two photographs are one, or \"\""""
    if a[2] == b[2]:
        return "the same file"
    if a[3] and a[3] == b[3]:
        return "the same web address"
    if a[4] and b[4] and bin(int(a[4], 16) ^ int(b[4], 16)).count("1") <= NEAR:
        return "nearly the same picture"
    return ""


def photo_notes(top, mods):
    rows = pictures(top, mods)
    group = list(range(len(rows)))

    def root(i):
        while group[i] != i:
            group[i] = group[group[i]]
            i = group[i]
        return i
    why = {}
    for i in range(len(rows)):
        for j in range(i):
            w = same(rows[i], rows[j])
            if w and root(i) != root(j):
                group[root(i)] = root(j)
                why.setdefault(i, w)
    sets = {}
    for i in range(len(rows)):
        sets.setdefault(root(i), []).append(i)
    out = []
    for ids in sets.values():
        in_ = sorted({rows[i][0] for i in ids})
        if len(in_) > MORE_THAN:
            out.append("one photograph in %d modules (%s): %s" % (
                len(in_), ", ".join(sorted({why[i] for i in ids if i in why})),
                ", ".join("%s/%s" % (rows[i][0], rows[i][1]) for i in ids)))
    return sorted(out)


# ------------------------------------------------------------------ text over pictures
def question_pages(top, mods):
    """the built question pages of the modules: (module, page) - never an answer key or a simulator task"""
    out = []
    for mod in mods:
        for p in sorted(glob.glob(os.path.join(top, mod, "tasks", "*.html")) + glob.glob(os.path.join(top, mod, "assessment", "*.html"))):
            name = os.path.basename(p).lower()
            if "answer_key" in name or re.match(r"sim\d+_", name):
                continue
            text = io.open(p, encoding="utf-8", errors="replace").read()
            if "gb_task.js" in text and re.search(r'class="scr[" ]', text):
                out.append((mod, p))
    return out


LIST = "()=>[...document.querySelectorAll('.scr[data-script]')].map(s=>s.dataset.script)"
# the cards of a sort are shown one at a time: each is measured as the longest of them, which reaches furthest
CARDS = """()=>{const s=document.querySelector('.scr.on');return s&&s.dataset.mech==='categorise'?[...s.querySelectorAll('li')].map(x=>x.textContent.trim()).filter(Boolean):[]}"""
SHOW = """(cards)=>{window.scrollTo(0,0);const r=[],roots=[document.body];const find=x=>{for(const e of x.querySelectorAll('*'))if(e.shadowRoot){roots.push(e.shadowRoot);find(e.shadowRoot)}};find(document.body);
 if(cards.length){for(const root of roots){for(const e of root.querySelectorAll('*'))if(!e.children.length&&cards.includes(e.textContent.trim())&&e.getBoundingClientRect().width>0&&parseFloat(getComputedStyle(e).fontSize)>=20){e.textContent=cards.reduce((a,b)=>b.length>a.length?b:a)}}}
 for(const root of roots){const w=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);let n;while(n=w.nextNode()){const t=n.textContent.trim(),e=n.parentElement;if(!t||!e||/^(SCRIPT|STYLE)$/.test(e.tagName))continue;const c=getComputedStyle(e);if(c.visibility!=='visible'||+c.opacity===0||e.closest('[disabled]'))continue;
 const g=document.createRange();g.selectNodeContents(n);for(const b of g.getClientRects()){if(b.width<6||b.height<6||b.bottom>innerHeight||b.top<0||b.right>innerWidth||b.left<0)continue;const top=(root.elementFromPoint?root:document).elementFromPoint(b.x+b.width/2,b.y+b.height/2);if(top&&c.pointerEvents!=='none'&&!(top===e||e.contains(top)||top.contains(e)))continue;r.push({t:t.slice(0,60),x:b.x,y:b.y,w:b.width,h:b.height,c:c.color,f:parseFloat(c.fontSize)})}}}return r}"""
HIDE = """(on)=>{const roots=[document.documentElement];const find=x=>{for(const e of x.querySelectorAll('*'))if(e.shadowRoot){roots.push(e.shadowRoot);find(e.shadowRoot)}};find(document);
 for(const r of roots){const o=r.querySelector('style[data-pc]');if(o)o.remove();if(on){const s=document.createElement('style');s.dataset.pc=1;s.textContent='*{color:transparent!important;-webkit-text-fill-color:transparent!important;text-shadow:none!important;transition:none!important}';(r.querySelector('head')||r).appendChild(s)}}}"""


def luminance(c):
    f = lambda v: v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4
    return .2126 * f(c[0] / 255) + .7152 * f(c[1] / 255) + .0722 * f(c[2] / 255)


def ratio(colour, ground):
    """the contrast a text colour has against the worse fifth of the pixels behind it"""
    a = luminance(colour)
    got = sorted((max(a, b) + .05) / (min(a, b) + .05) for b in map(luminance, ground))
    return got[len(got) // 5]


def look(browser, mod, page):
    """[line] of one page: each question at both tablet sizes"""
    from PIL import Image
    out, name = [], os.path.basename(page)
    engine = os.path.join(os.path.dirname(page), "..", "assets", "gb_task.js")
    with io.open(engine, encoding="utf-8") as f:
        js = f.read().replace("function showQ(i) {", "window.__showQ = showQ; function showQ(i) {", 1)
    for w, h in SIZES:
        pg = browser.new_page(viewport={"width": w, "height": h}, reduced_motion="reduce")
        try:
            pg.route("**/gb_task.js*", lambda r: r.fulfill(body=js, content_type="text/javascript; charset=utf-8"))
            pg.goto(Path(page).resolve().as_uri())
            pg.wait_for_function("()=>typeof window.__showQ === 'function'", timeout=10000)
            for k, qid in enumerate(pg.evaluate(LIST)):
                pg.evaluate("(k)=>window.__showQ(k)", k)
                pg.wait_for_timeout(350)
                cards = pg.evaluate(CARDS)
                lines = pg.evaluate(SHOW, cards)
                pg.wait_for_timeout(120)
                pg.evaluate(HIDE, True)
                shot = Image.open(io.BytesIO(pg.screenshot())).convert("RGB")
                pg.evaluate(HIDE, False)
                worst = {}
                for t in lines:
                    colour = [float(v) for v in re.findall(r"[\d.]+", t["c"])][:3]
                    more = 28 if cards and t["f"] >= 30 else 0       # a longer card of the same sort takes one more line
                    box = shot.crop((int(t["x"]), max(0, int(t["y"]) - more), int(t["x"] + t["w"]), int(t["y"] + t["h"]) + more))
                    small = box.resize((max(1, min(60, box.width)), max(1, min(16, box.height))))
                    px = small.load()
                    r = ratio(colour, [px[x, y] for x in range(small.width) for y in range(small.height)])
                    if r < RATIO and r < worst.get(t["t"], 9):
                        worst[t["t"]] = r
                out += ["%s %s %s at %dx%d: text %.1f:1 over what is behind it: \"%s\"" % (mod, name, qid, w, h, r, t)
                        for t, r in worst.items()]
        except Exception as err:                         # noqa: BLE001 - one page that will not open is said, the rest are looked at
            out.append("%s %s: not looked at - %s" % (mod, name, (str(err).splitlines() or [type(err).__name__])[0][:160]))
        finally:
            pg.close()
    return out


def contrast_notes(top, mods):
    pages = question_pages(top, mods)
    if not pages:
        return []
    from playwright.sync_api import sync_playwright
    from test_audit_drawing import browser as find_browser
    exe = find_browser()
    if not exe:
        return ["the text over pictures was not looked at - no Chrome or Edge"]
    n = max(1, min(browser_slots.count(), len(pages)))

    def group(part):
        with browser_slots.slot(), sync_playwright() as pw:
            b = pw.chromium.launch(executable_path=exe, headless=True, args=["--allow-file-access-from-files"])
            try:
                return [x for mod, page in part for x in look(b, mod, page)]
            finally:
                b.close()
    with cf.ThreadPoolExecutor(max_workers=n) as ex:
        return sorted(x for got in ex.map(group, [pages[k::n] for k in range(n)]) for x in got)


def notes(folder, photos=True, contrast=True, only=None):
    top, mods = modules_of(folder)
    if only:
        mods = [m for m in mods if re.sub(r"\D", "", m).lstrip("0") in only]
    out = photo_notes(top, mods) if photos else []
    if contrast:
        try:
            out += contrast_notes(top, mods)
        except ImportError as e:
            out.append("the text over pictures was not looked at - %s" % e)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("folder")
    ap.add_argument("--photos", action="store_true")
    ap.add_argument("--contrast", action="store_true")
    ap.add_argument("--modules", help="3,5 - these modules only")
    a = ap.parse_args(argv)
    if not os.path.isdir(a.folder):
        print("Stopped - that folder is not there: %s" % a.folder)
        return 2
    both = not (a.photos or a.contrast)
    got = notes(a.folder, a.photos or both, a.contrast or both, {x.strip() for x in a.modules.split(",")} if a.modules else None)
    print("\n".join("  - " + x for x in got) or "Nothing found.")
    return 1 if got else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
