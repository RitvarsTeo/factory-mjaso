# -*- coding: utf-8 -*-
"""python test_limit_helpers.py - the limit of helpers, with made-up transcripts in a private folder"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
HOOK = os.path.join(HERE, "limit_helpers.py")
sys.path.insert(0, HERE)
import limit_helpers as lh  # noqa: E402

T = tempfile.mkdtemp()
ENV = dict(os.environ, CF_HELPER_PROJECTS=T + "/projects", CF_HELPER_DIR=T + "/state", CF_HELPERS="4")
TOOL = {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash", "input": {}}]}}
RESULT = {"type": "user", "message": {"content": [{"type": "tool_result", "content": "ok"}]}}
SAID = {"type": "assistant", "message": {"content": [{"type": "text", "text": "done"}]}}
HANDED = {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "SubagentHandback", "input": {}}]}}
BRIEF = {"prompt": "Read C:/Kursi/x/course/working_claude/STATE.md", "subagent_type": "general-purpose"}
results = []


def check(name, got, want):
    results.append(got == want)
    print("%s  %s%s" % ("ok  " if got == want else "FAIL", name, "" if got == want else " - got %r" % (got,)))


def fresh(*sessions):
    shutil.rmtree(T, ignore_errors=True)
    os.makedirs(T + "/state")
    for s in sessions:
        open(T + "/state/course_" + s, "w").close()


def helper(session, i, last, age=0):
    d = "%s/projects/p/%s/subagents" % (T, session)
    os.makedirs(d, exist_ok=True)
    f = "%s/agent-a%016x.jsonl" % (d, i)
    with open(f, "w", encoding="utf-8") as h:
        h.write(json.dumps(last) + "\n")
    os.utime(f, (time.time() - age,) * 2)


def start(tool="Agent", session="s1", given=None, uid=None):
    p = subprocess.Popen([sys.executable, HOOK], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=ENV, text=True)
    p.stdin.write(json.dumps({"tool_name": tool, "session_id": session, "tool_input": given or BRIEF, "tool_use_id": uid}))
    p.stdin.close()
    return p


def answer(p):
    out, err = p.stdout.read(), p.stderr.read()
    p.wait()
    return "error " + err if err else "waits" if "deny" in out else "starts"


def ask(*a, **k):
    return answer(start(*a, **k))


fresh()
check("nobody works: it starts", ask(), "starts")
fresh("s1")
[helper("s1", i, TOOL if i % 2 else RESULT) for i in range(4)]
check("four work: the fifth waits", ask(), "waits")
check("a helper's own helper counts the same (one session)", ask(given={"prompt": "look at a picture"}), "waits")
check("another course session on the same computer waits too", ask(session="s2"), "waits")
check("work that is no course is left alone", ask(session="s3", given={"prompt": "fix the login page"}), "starts")
check("a message to one that works passes", ask("SendMessage", given={"to": "a%016x" % 1, "message": "x"}), "starts")
check("a message to the main session passes", ask("SendMessage", given={"to": "main", "message": "x"}), "starts")
helper("s1", 9, SAID)
check("a message that wakes a sleeping one waits", ask("SendMessage", given={"to": "a%016x" % 9, "message": "x"}), "waits")
fresh("s1")
[helper("s1", i, x, a) for i, (x, a) in enumerate([(TOOL, 0), (TOOL, 0), (TOOL, 0), (SAID, 0), (HANDED, 0), (TOOL, 1200)])]
check("finished, handed back and dead ones do not count", ask(), "starts")
fresh()
six = [start(uid="t%d" % i) for i in range(6)]
check("six started side by side: four pass", [answer(p) for p in six].count("starts"), 4)

for cores, n in ((4, 4), (8, 4), (14, 7), (32, 8)):
    os.environ.pop("CF_HELPERS", None)
    check("%d cores: %d helpers" % (cores, n), lh.base(cores), n)
os.environ["CF_HELPERS"] = "8"
lh.STATE = T + "/state"
now = time.time()
for pct, n in ((20, 8), (60, 4), (84, 4), (85, 2), (100, 2)):
    lh.tell(pct, None, now)
    check("%d %% used: %d helpers" % (pct, n), lh.limit(now), n)
check("after the reset the mark no longer counts", lh.limit(now + 5 * 3600 + 1), 8)
at = time.localtime(now + 600)
lh.tell(90, "%02d:%02d" % (at.tm_hour, at.tm_min), now)
check("--resets: counts before it, not after", (lh.limit(now), lh.limit(now + 660)), (2, 8))
broken = subprocess.run([sys.executable, HOOK], input="not json", capture_output=True, text=True, env=ENV)
check("a fault of its own blocks nothing", (broken.returncode, broken.stdout), (0, ""))
hooks = json.load(open(os.path.join(HERE, "hooks.json"), encoding="utf-8"))["hooks"]["PreToolUse"]
check("hooks.json calls it for Agent and SendMessage", [h["matcher"] for h in hooks if "limit_helpers" in h["hooks"][0]["command"]], ["Agent|Task|SendMessage"])
shutil.rmtree(T, ignore_errors=True)
print("%d of %d" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
