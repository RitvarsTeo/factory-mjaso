# -*- coding: utf-8 -*-
"""test_activity_cards - what an activity hands out is written, gives no answer away and is printed with the day's papers.

    python test_activity_cards.py

Pinned: an activity whose words hand out something printed and has no card is said (a data sheet or the kit's observation
card is not one, "none" with its reason settles it); a card that calls something planted or wrong, or repeats what the case
data says of it, is said, and the task's own "find the wrong marks" is not; an approval ends with the next change; the PDF
page and the Word file hold the title, the table, the picture and the lines; the instructor's sheet and the index name the
file; the package waits for the cards only where the course has begun them.
"""
from __future__ import annotations

import base64
import io
import os
import re
import shutil
import sys
import tempfile
import zipfile
import xml.dom.minidom

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "compile", "scripts"))
import test_additional_materials as tam  # noqa: E402  - the same fixture course
import additional_materials as am  # noqa: E402
import activity_cards as ac  # noqa: E402
import check_course_package as ccp  # noqa: E402
from test_compile_module import cs, run  # noqa: E402

PASS, FAIL = [], []


def check(name, ok, detail=""):
    (PASS if ok else FAIL).append(name)
    print(("  ok    " if ok else "  FAIL  ") + name + (("  -> " + str(detail)[:600]) if detail and not ok else ""))


# a project-management activity: nothing in it is equipment
RISK = {"id": "a02", "kind": "activity", "sub_ilo": ["1.1"], "title": "Find the wrong scores in the risk register", "minutes": 10,
        "text": "1 Sheet 1: read the register and find the two wrong scores.\n2 Agree one response for each risk.",
        "equipment": ["One printed risk register per pair", "Three stakeholder cards"], "setup": "Hand out the register.\nKeep the answers face down.",
        "notes": "- Pairs compare.",
        "case_data": [{"value": "Supplier delay, likelihood 4, impact 5, score 9", "where": "a02 sheet 1",
                       "what": "planted wrong score: the score is likelihood times impact, so 20"}]}
SHEET = {"title": "Risk register, week 12", "kind": "sheet", "copies": "pair", "text": "Find the two wrong scores and correct them.",
         "rows": [["Risk", "Likelihood", "Impact", "Score"], ["Supplier delay", "4", "5", "9"], ["Key person leaves", "2", "4"]],
         "picture": "assets/img/office.png", "blank": ["Correction", "Rule"]}
CARDS = [SHEET] + [{"title": "Stakeholder %d" % n, "text": "You pay for the project.\nYou want it two weeks earlier.", "copies": "group", "blank": 2}
                   for n in (1, 2, 3)]


def main():
    tmp = tempfile.mkdtemp(prefix="activity_cards_")
    try:
        check("what is printed for the class is found in the activity's words",
              len(ac.hands_out(RISK)) == 3, ac.hands_out(RISK))
        check("... a data sheet, a publication's sheet, the kit's observation card and \"no cards\" are not",
              not ac.hands_out({"equipment": ["The cargo data sheet", "Cargo file (ICS sheet 2)", "An observation card"], "setup": "No cards or readings."}))
        check("a card that asks for the wrong scores gives nothing away", ac.gives_away(SHEET, RISK) == "", ac.gives_away(SHEET, RISK))
        bad = [dict(SHEET, title="Register with planted scores"), dict(SHEET, rows=[["Risk", "Score"], ["Supplier delay", "9 (wrong)"]]),
               dict(SHEET, text="Remember: the score is likelihood times impact.")]
        check("... one that calls a value planted or wrong, or repeats what the case data says of it, does",
              all(ac.gives_away(b, RISK) for b in bad), [ac.gives_away(b, RISK) for b in bad])

        got = ac.unwritten({"equipment": ["A sample muster list", "The fire control plan", "Pens", "The cargo data sheet"], "setup": "Hang the plan on the wall."})
        check("a paper in the equipment that the set-up never speaks of is pointed at", got == ["A sample muster list"], got)

        c = tam.course(tmp, minutes=30)
        sp = os.path.join(c, "working_claude", "script", "M01.json")
        s = cs.load(sp)
        s["screens"] = [RISK if x["id"] == "a02" else x for x in s["screens"]]
        s["approved_hash"] = cs.content_hash(s)
        cs.save(sp, s)
        must, said = ccp.card_problems(c)
        check("a course with no cards folder is told of them, not stopped", not must and len(said) == 1 and "1 activities" in said[0], (must, said))
        os.makedirs(ac.folder(c))
        cs.save(os.path.join(ac.folder(c), "M01.json"), {})
        must, _ = ccp.card_problems(c)
        check("... one that has begun them is stopped, by module and activity", len(must) == 1 and "M01 a02" in must[0] and "no card is written" in must[0], must)
        cs.save(os.path.join(ac.folder(c), "M01.json"), {"a02": {"none": "the office has its own register"}})
        check("... \"none\" with its reason settles it", ccp.card_problems(c) == ([], []), ccp.card_problems(c))
        cs.save(os.path.join(ac.folder(c), "M01.json"), {"a02": CARDS, "a09": []})
        ps = ac.problems(c)
        check("an activity the module does not have and a picture that is not there are said; a missing approval waits for the "
              "course's one yes", len(ps) == 2 and any("a09" in p for p in ps) and any("office.png" in p for p in ps) and ac.unapproved(c) == [1], (ps, ac.unapproved(c)))
        code, _ = run(os.path.join(HERE, "activity_cards.py"), "approve", c, "--module", "1", "--by", "A Tester")
        check("... and nothing is approved over them", code == 1)

        img = os.path.join(c, "modules", "module01", "assets", "img")
        os.makedirs(img, exist_ok=True)
        from PIL import Image
        Image.new("RGB", (2400, 1200), "#5a7a9a").save(os.path.join(img, "office.png"))
        cs.save(os.path.join(ac.folder(c), "M01.json"), {"a02": CARDS})
        os.makedirs(os.path.join(img, "_unused"))
        shutil.move(os.path.join(img, "office.png"), os.path.join(img, "_unused", "office.png"))
        check("a picture only a card uses is found where the build put it aside", ac.picture_file(c, "M01", "assets/img/office.png").endswith("office.png")
              and not ac.picture_file(c, "M02", "assets/img/office.png"))
        code, out = run(tam.TOOL, c, "--no-pdf")
        kit = os.path.join(c, am.FOLDER, "practical-kit")
        made = [os.path.join(dp, f) for dp, _, fs in os.walk(kit) for f in fs if f.endswith("_CARDS.docx")]
        check("the build prints them with DRAFT until they are approved", len(made) == 1 and "DRAFT - M01 A02" in tam.docx_text(made[0]), (made, out))
        code, out = run(os.path.join(HERE, "activity_cards.py"), "approve", c, "--module", "1", "--by", "A Tester")
        check("approve records who read them", code == 0 and ac.approved(ac.load(c, "M01")) and ac.problems(c) == [], out)
        code, out = run(tam.TOOL, c)
        check("the build with approved cards has nothing to fix", code == 0, out)
        pdf = made[0][:-5] + ".pdf"
        check("the PDF is printed beside it", os.path.isfile(pdf) and open(pdf, "rb").read(5) == b"%PDF-", os.listdir(os.path.dirname(pdf)))
        with zipfile.ZipFile(made[0]) as z:
            names, doc = z.namelist(), z.read("word/document.xml").decode("utf-8")
            rels = z.read("word/_rels/document.xml.rels").decode("utf-8")
            jpg = z.read("word/media/p1.jpg")
        xml.dom.minidom.parseString(doc)
        text = re.sub(r"<[^>]+>", " ", doc)
        check("the Word file: the table, its short row filled up, the lines, three cards to cut, no DRAFT",
              all(x in text for x in ("Risk register, week 12", "Supplier delay", "Correction", "Stakeholder 3", "one per pair", "one per group"))
              and 'w:val="dashed"' in doc and "DRAFT" not in text, text[:900])
        check("... its picture inside, at most 1600 px wide", 'r:embed="rIdP1"' in doc and "media/p1.jpg" in rels and names.count("word/media/p1.jpg") == 1
              and Image.open(io.BytesIO(jpg)).size == (1600, 800))
        page = am.to_html("x", ac.blocks_of(c, "M01", "M01 A02", CARDS, False))
        check("the page: one sheet, then the three cards together", page.count('class="newpage"') == 1 and page.count('class="piece"') == 3
              and page.count("data:image/jpeg;base64," + base64.b64encode(jpg).decode()[:40]) == 1)
        sheet = tam.docx_text(next(os.path.join(dp, f) for dp, _, fs in os.walk(os.path.join(c, am.FOLDER, "practical-tasks"))
                                   for f in fs if f.startswith("M01_A02") and f.endswith(".docx")))
        check("the instructor's sheet says what to print and how many", "Print before the class" in sheet and "_CARDS.pdf, one per pair: Risk register, week 12" in sheet, sheet[-700:])
        import bench_print
        book = tam.read(bench_print.build_books(c, os.path.join(tmp, "book"))[1])
        check("the instructor's book names the approved cards and keeps the set-up's lines", "<h3>Printed cards: 4</h3>" in book
              and "Risk register, week 12 (one per pair)" in book and "Hand out the register.<br>Keep the answers face down." in book, book[-1500:])
        check("INDEX.html links it", os.path.basename(pdf) in tam.read(c, am.FOLDER, "INDEX.html"))
        cs.save(os.path.join(ac.folder(c), "M01.json"), dict(ac.load(c, "M01"), a02=CARDS[:2]))
        check("a card changed after the approval needs it again", ac.unapproved(c) == [1], ac.unapproved(c))
        if "--keep" in sys.argv:
            shutil.copy(pdf, sys.argv[sys.argv.index("--keep") + 1])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("\n%d passed, %d failed" % (len(PASS), len(FAIL)))
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
