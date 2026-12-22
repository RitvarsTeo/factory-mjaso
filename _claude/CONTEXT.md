# Current state

- **Version:** the one in `plugin/.claude-plugin/plugin.json`; what changed, one line each: `CHANGELOG.md`. No document
  repeats a version number.
- **Laws:** `docs/FACTORY_LAWS.md` - nine hard gates and a few principles. How a course is made, stage by stage:
  `plugin/skills/course-factory/orchestration/GUIDE.md`.
- **Why it works this way:** `docs/REWORK_PLAN.md` is the finished rework from 2.153 to 3.0, kept as history. Measurements of
  real courses are not kept here: this repository is public, and course records are not.
- **Where to work:** a git worktree of your own, never the main folder: courses are pinned to it, and one uncommitted
  file there stops their builds.

## Before a release

1. The tests of what changed, then all of them: `python plugin/run_tests.py`.
2. The golden modules: `python plugin/skills/course-factory/scripts/golden.py run`. Look at every slide it says looks
   different; `accept` only what was meant.
3. The version and one line in `CHANGELOG.md`.

## Before a new check or gate

One complaint about one slide is fixed on that slide, or in the layout that made it. A rule is added only when the same
fault came from two courses, and when it can stand at the earliest stage that has what it needs: words before approval,
pictures before the build. A new rule replaces an old one where it can.
