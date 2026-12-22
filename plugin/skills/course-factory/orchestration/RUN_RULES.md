# How every session runs its jobs

Copy this page into every run sheet. It holds for the coordinator and each module agent.

- **The coordinator runs `scripts/run_status.py next <course>`, starts the agents it lists, and ends its turn.** A fresh
  coordinator session for each wave; it reads `working_claude/RUN_STATUS.md` and goes on from it.
- **Agents report through `run_status.py claim / done / blocked`**, never by messages between sessions. There are no
  queue sessions.

- **Every build, check and review a session starts runs as a harness-tracked background command (`run_in_background`) or
  in a subagent**, so its exit wakes the session. A session never ends a turn "waiting" on a job nothing tracks (a command
  started with `&`, a console left running): in one run a stale "running" marker with no process behind it left a run
  idle for 15 hours.
- **After a pin move** an agent reads `working_claude/FACTORY_PIN.json` and retries the same command; a pin move is never a
  reason to stop. Then `compile/scripts/course_refresh.py <course>` brings every module's design files and task pages to the
  new pin (two modules at a time, then the package check; no deck, words, claims or pictures are touched).
- **The stall watcher is `run_status.py stalled <course>`** (exit 1 names what stopped). It counts every file a module's
  job writes, `working_claude/_build`, `working_claude/figures` and `working_claude/COURSE_STATE.md` among them. A loop
  that calls it ends itself before its own timeout.
- **Builds start only through the gate** (`build_gate.py`, the course's slot), and never alongside factory tests in the
  shared factory tree: run the tests in a worktree. A scratch file in the factory tree makes it dirty and stops every build.
- **Web photos go through `photo_search.py` only** (one shared pace for every process; a web fetch or curl to Commons
  gets them all throttled). `COMMONS BUSY` means ask again at the end of the pass, not "no photo".
