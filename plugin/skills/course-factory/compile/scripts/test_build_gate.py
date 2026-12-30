# -*- coding: utf-8 -*-
"""test_build_gate - the quick checks and the queue in front of a module's build.

    python test_build_gate.py"""
import io
import os
import shutil
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_gate as g  # noqa: E402

N = [0, 0]


def check(what, ok, more=""):
    N[0 if ok else 1] += 1
    print("  %s  %s%s" % ("ok  " if ok else "FAIL", what, "" if ok else "  %s" % (more,)))


def main():
    tmp = tempfile.mkdtemp(prefix="gate_")
    os.environ["CF_BUILD_GATE_DIR"] = d = os.path.join(tmp, "queue")
    other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
    gone = subprocess.Popen([sys.executable, "-c", "pass"])
    gone.wait()
    try:
        g.queue_dir()
        for folder in (".", "", os.path.join(tmp, "nowhere"), tmp):
            course, why = g.course_of(folder, 1)
            check("no build of %r: %s" % (folder, "that is no course"), course is None and why, (course, why))
        code = g.main([".", "--module", "1"])
        check("a wrong call is refused with exit 2 and nothing is written where it was made",
              code == 2 and not os.path.exists(os.path.join(os.getcwd(), "working_claude")) and not os.listdir(d), code)
        for n in (1, 2):
            io.open(os.path.join(d, "slot%d" % n), "w").write("%d x\n" % other.pid)
        mine = g.ticket(d)
        check("two builds that run hold both slots", g.try_slot(d, mine) is None)
        io.open(os.path.join(d, "slot2"), "w").write("%d x\n" % gone.pid)
        earlier = os.path.join(d, "wait_%017d_%d" % (1, other.pid))
        io.open(earlier, "w").write("%d x\n" % other.pid)
        check("first come, first served: the one free slot is the earlier ticket's", g.try_slot(d, mine) is None)
        os.remove(earlier)
        dead = os.path.join(d, "wait_%017d_%d" % (1, gone.pid))
        io.open(dead, "w").write("%d x\n" % gone.pid)
        slot = g.try_slot(d, mine)
        check("a ticket and a slot of processes that no longer run are cleared",
              slot and slot.endswith("slot2") and not os.path.exists(dead) and not os.path.exists(mine), (slot, os.listdir(d)))
        g.release(os.path.join(d, "slot1"))
        check("a slot another build holds is never freed", os.path.isfile(os.path.join(d, "slot1")))
        g.release(slot)
        check("this build's own slot is freed", not os.path.exists(slot))
    finally:
        other.kill()
        shutil.rmtree(tmp, ignore_errors=True)
    print("\n%d passed, %d failed" % tuple(N))
    return 1 if N[1] else 0


if __name__ == "__main__":
    sys.exit(main())
