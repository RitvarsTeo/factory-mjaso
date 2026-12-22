"""The trainee questions of a module, planned by code before its script is written: each Sub-ILO gets a kind of question
for its self-check and another for the module check, varied across the module by family (how the trainee answers) and
by mechanic, at the Sub-ILO's Bloom level; the module check's slots come in an order where no two neighbours answer the
same way. The writer fills the slots; content_script.py checks the result (theory-rules.json task_plan, task_variety).

spread() is also the order the content check proposes for a set with two neighbours of one family."""
import io
import json
import os
import re
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
KNOW = os.path.join(os.path.dirname(HERE), "knowledge")
_load = lambda n: json.load(io.open(os.path.join(KNOW, n), encoding="utf-8"))
_MEDIA_FILE = _load("media-and-tasks.json")
MEDIA = _MEDIA_FILE["mechanics"]
LIMITS = _MEDIA_FILE["answer_kinds"]["_limits"]
KINDS = _load("course-kinds.json")
LEVELS = _load("bloom.json")["mechanics"]
RULES = _load("theory-rules.json")
TP = RULES["task_plan"]
ORDER = [k for k in MEDIA if not k.startswith("_") and k in LEVELS]


FRAME = ["play"]            # the task frame of the module being planned (set_frame); a module not in the play frame
                            # is never given a mechanic only the play frame can show


def set_frame(frame):
    FRAME[0] = frame or "play"


def family(m):
    return (MEDIA.get(m) or {}).get("family") or m


def engine(m):
    """what the hands do to answer - the player of the mechanic (media-and-tasks.json "engine")"""
    return (MEDIA.get(m) or {}).get("engine") or m


def is_course_made(m):
    return bool((MEDIA.get(m) or {}).get("course_made"))


# ------------------------------------------------------------------ the course-made mechanics (knowledge/course-kinds.json)
def _has(words, text):
    """True when one of the words is in the text: a word of four letters or fewer as a whole word, a longer one as the
    start of a word"""
    t = str(text or "").lower()
    return any(re.search((r"\b%s\b" if len(w) <= 4 else r"\b%s") % re.escape(w), t) for w in words)


def course_made(title_words, topic_words=None):
    """[mechanic] - the course-made mechanics a course may use, by the words of its title and programme (title_words, text
    or a list of texts); with topic_words (a module's title and Sub-ILO words) only those the topic fits"""
    text = " ".join(title_words) if isinstance(title_words, (list, tuple)) else str(title_words or "")
    out = [m for m, k in KINDS.items() if not m.startswith("_") and _has(k["course_words"], text)]
    if topic_words is not None:
        topic = " ".join(topic_words) if isinstance(topic_words, (list, tuple)) else str(topic_words or "")
        out = [m for m in out if _has(KINDS[m]["topic_words"], topic)]
    return out


# ------------------------------------------------------------------ the limits on engines (answer_kinds "_limits")
def caps(n):
    """(most questions one engine may take, most the plain engine ask may take) in a module of n questions - a module of
    fewer than four may use each once"""
    return (max(1, int(LIMITS["max_engine_share"] * n)), max(1, int(LIMITS["max_ask_share"] * n)))


def engine_findings(sets):
    """[text] - where sets (a list of sets, each the mechanics in the order asked) break the limits: the same engine twice in
    a row in a set, an engine over its share of the module's questions, the plain engine over its share"""
    out, cnt = [], Counter()
    for k, st in enumerate(sets, 1):
        ens = [engine(m) for m in st]
        cnt.update(ens)
        out += ["set %d: %s twice in a row (questions %d-%d)" % (k, ens[i], i, i + 1) for i in range(1, len(ens)) if ens[i] == ens[i - 1]]
    most, ask = caps(sum(cnt.values()))
    out += ["%s takes %d of %d questions (at most %d)" % (e, c, sum(cnt.values()), ask if e == "ask" else most)
            for e, c in cnt.items() if c > (ask if e == "ask" else most)]
    return out


def balance(sets, options, frozen=lambda si, i: False):
    """sets: [[[sid, mechanic], ...]] changed in place so no set has one engine twice in a row and the module keeps to
    engine_findings' shares. options(si, i): the mechanics the question may be asked in instead, kept in the order of
    preference; one that breaks a neighbour's engine or family or goes over a share is never taken, and the engine the
    module has used least is taken first. A question that has no such mechanic stays as it is."""
    stuck = set()
    for _ in range(4 * sum(len(s) for s in sets) + 4):
        cnt = Counter(engine(m) for st in sets for _, m in st)
        most, ask = caps(sum(cnt.values()))
        cap = lambda e: ask if e == "ask" else most
        at = None
        for si, st in enumerate(sets):                                      # the same engine twice in a row
            for i in range(1, len(st)):
                if engine(st[i][1]) == engine(st[i - 1][1]):
                    at = [x for x in ((si, i), (si, i - 1)) if x not in stuck and not frozen(*x)]
                    if at:
                        break
            if at:
                break
        if not at:
            over = [e for e in cnt if cnt[e] > cap(e)]
            at = [(si, i) for si, st in enumerate(sets) for i in range(len(st) - 1, -1, -1)
                  if over and engine(st[i][1]) in over and (si, i) not in stuck and not frozen(si, i)]
        if not at:
            break
        for si, i in at:
            st = sets[si]
            near = [st[j][1] for j in (i - 1, i + 1) if 0 <= j < len(st)]
            ok = [m for m in options(si, i) if m != st[i][1] and engine(m) not in {engine(x) for x in near}
                  and family(m) not in {family(x) for x in near} and cnt[engine(m)] + 1 <= cap(engine(m))]
            if ok:
                ok = list(dict.fromkeys(ok))
                st[i][1] = min(ok, key=lambda m: (cnt[engine(m)], ok.index(m)))
                break
            stuck.add((si, i))
        else:
            continue
    return sets


def label(m):
    return (MEDIA.get(m) or {}).get("en") or m


# ------------------------------------------------------------------ an order with no two neighbours of one family
def spread(fams, parts=None):
    """[indexes] - the items in the order nearest their own where no two neighbours share a family, or None when there
    is none. parts: a rank per item kept in order (a self-check's Part A before Part B)."""
    n = len(fams)
    parts = list(parts) if parts is not None else [0] * n
    keys = [(parts[i], fams[i]) for i in range(n)]
    failed = set()

    def go(left, prev):
        if not left:
            return []
        state = (tuple(sorted(Counter(keys[i] for i in left).items())), prev)
        if state in failed:
            return None
        low = min(parts[i] for i in left)
        tried = set()
        for i in left:
            if parts[i] != low or fams[i] == prev or keys[i] in tried:
                continue
            tried.add(keys[i])
            rest = go([j for j in left if j != i], fams[i])
            if rest is not None:
                return [i] + rest
        failed.add(state)
        return None

    return go(list(range(n)), None)


# ------------------------------------------------------------------ the plan
def _pool(task_type):
    """the mechanics a Sub-ILO of this task type may be asked in - the equipment ones only where hands do the work, the
    new ones only in the play frame and in the task types their entry names, a course-made one never (the skeleton
    offers it by itself, once a module, to the course that has it)"""
    eq = set(TP["equipment_mechanics"])
    hands = task_type in TP["equipment_task_types"]
    play = FRAME[0] == "play"
    return [m for m in ORDER if (hands or m not in eq) and not is_course_made(m)
            and (play or not MEDIA[m].get("play_only"))
            and task_type in (MEDIA[m].get("task_types") or [task_type])]


def _pick(level, task_type, used_m, used_f, avoid_fam=None, part=None, rich=False):
    """the mechanic for one question: one that reaches the level, of the families this task type prefers, the family and
    the mechanic least used in the module so far, closest to the level"""
    prefer = TP["by_task_type"].get(task_type) or TP["by_task_type"]["decision"]
    basic = set(RULES["self_check"]["basic_families"])
    cands = [m for m in _pool(task_type)
             if LEVELS[m]["ceiling"] >= level and family(m) != avoid_fam
             and (part is None or MEDIA[m].get("part") == part)
             and not (rich and family(m) in basic)]
    if not cands:
        return None
    rank = lambda m: (prefer.index(family(m)) if family(m) in prefer else len(prefer))
    return min(cands, key=lambda m: (used_f[family(m)] + used_m[m], rank(m), abs(LEVELS[m]["typical"] - level), ORDER.index(m)))


def plan(rows):
    """rows: [{sid, task_type, level}] (activity_formats.plan) -> {"sub_ilos": [{sid, level, self_check, module_check}],
    "module_check": [{sid, mechanic}]} - the self-check question asks at the Sub-ILO's level (Part B, rich, from Apply
    up), the module check's another family; at least one challenge question where a Sub-ILO asks Apply or higher"""
    used_m, used_f, out = Counter(), Counter(), []
    for r in rows:
        lv = int(r.get("level") or 3)
        tt = r.get("task_type") or "decision"
        sc = _pick(lv, tt, used_m, used_f, rich=lv >= TP["challenge_from_level"])
        if sc:
            used_m[sc] += 1; used_f[family(sc)] += 1
        mc = _pick(lv, tt, used_m, used_f, avoid_fam=family(sc) if sc else None)
        if mc:
            used_m[mc] += 1; used_f[family(mc)] += 1
        out.append({"sid": str(r.get("sid")), "level": lv, "task_type": tt, "self_check": sc, "module_check": mc})
    top = [p for p in out if p["level"] >= TP["challenge_from_level"]]
    if top and not any(MEDIA.get(p[k] or "", {}).get("part") == "challenge" for p in out for k in ("self_check", "module_check")):
        p = max(top, key=lambda x: x["level"])
        ch = _pick(p["level"], p["task_type"], used_m, used_f, avoid_fam=family(p["self_check"]) if p["self_check"] else None,
                   part="challenge")
        if ch:
            p["module_check"] = ch
    slots = [{"sid": p["sid"], "mechanic": p["module_check"]} for p in out if p["module_check"]]
    lo = RULES["module_check"]["min_questions"]
    extra = sorted(out, key=lambda p: -p["level"])
    while slots and len(slots) < lo:                  # too few Sub-ILOs: the highest ones ask a second time, in a new kind
        p = extra[(len(slots) - len(out)) % len(extra)]
        got = Counter(s["mechanic"] for s in slots)
        m = _pick(p["level"], p["task_type"], got + used_m, Counter(family(s["mechanic"]) for s in slots) + used_f)
        if not m:
            break
        slots.append({"sid": p["sid"], "mechanic": m})
        used_m[m] += 1; used_f[family(m)] += 1
    order = spread([family(s["mechanic"]) for s in slots])
    return {"sub_ilos": out, "module_check": [slots[i] for i in order] if order else slots}


# ------------------------------------------------------------------ spaced re-asking (theory-rules.json look_back)
def look_back(module_no, earlier, n, used_m=None, used_f=None, avoid_basic=()):
    """[{sid, from_module, level, task_type, mechanic}] - n questions on earlier modules' Sub-ILOs, one for each of the
    module's sets (its self-checks, then the module check), from module look_back.from_module on; [] before it.
    earlier: [{sid, module, level, task_type}] of the modules before this one, in course order. The set k asks the module
    before this one when k is even and an older one when k is odd (where there is one), each pool taken in turn, so a
    course re-asks every earlier module across its sets. avoid_basic: the set numbers whose mix has no room for a basic
    question (theory-rules.json self_check basic_max)."""
    if not earlier or n <= 0 or int(module_no or 0) < RULES["look_back"]["from_module"]:
        return []
    used_m, used_f = Counter(used_m or {}), Counter(used_f or {})
    last = max(int(e["module"]) for e in earlier)
    pools = [[e for e in earlier if int(e["module"]) == last], [e for e in earlier if int(e["module"]) < last]]
    pools = [p for p in pools if p]
    out = []
    for k in range(n):
        pool = pools[k % len(pools)]
        e = pool[(k // len(pools) + int(module_no)) % len(pool)]
        lv = int(e.get("level") or 2)
        m = None
        if k in avoid_basic:
            m = _pick(lv, e.get("task_type") or "decision", used_m, used_f, rich=True)
        m = m or _pick(lv, e.get("task_type") or "decision", used_m, used_f)
        if m:
            used_m[m] += 1
            used_f[family(m)] += 1
        out.append({"sid": str(e["sid"]), "from_module": int(e["module"]), "level": lv,
                    "task_type": e.get("task_type") or "decision", "mechanic": m})
    return out


def report(tp):
    lines = ["  Questions - each Sub-ILO's \"mechanic\" (task_plan.py; another of the same family is fine):"]
    keep = lambda m: "  <- a challenge task: keep this mechanic" if (MEDIA.get(m) or {}).get("part") == "challenge" else ""
    for p in tp["sub_ilos"]:
        lines.append("    %-6s self-check: %s (%s)%s   module check: %s (%s)%s" % (
            p["sid"], p["self_check"], family(p["self_check"]), keep(p["self_check"]),
            p["module_check"], family(p["module_check"]), keep(p["module_check"])))
    lines.append("  Module check, in this order: " + ", ".join("%s %s" % (s["sid"], s["mechanic"]) for s in tp["module_check"]))
    return "\n".join(lines)
