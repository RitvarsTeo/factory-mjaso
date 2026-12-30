# How every session runs its jobs

Copy this page into every run sheet. It holds for the coordinator and each module agent.

- **The coordinator runs `scripts/run_status.py next <course>`, starts the agents it lists, and ends its turn.** A fresh
  coordinator session for each wave; it reads `working_claude/RUN_STATUS.md` and goes on from it.
- **Only as many helpers as the computer and the allowance carry.** `hooks/limit_helpers.py` refuses the start of one too
  many: half the processor's cores, 4 to 8, helpers of helpers counted; half of that from 60 % of the five-hour allowance,
  2 from 85 %. The coordinator looks at the usage before each wave and at every hourly check and tells it:
  `python hooks/limit_helpers.py usage 71 --resets 04:10`. A refused start waits or is done by the session itself; the limit
  is raised only on the owner's word. A script of your own that opens a hidden browser takes a slot (`browser_slots.slot()`).
- **One wave is finished before the next one starts.** `run_status.py` opens a wave of modules (half of the helpers this
  computer carries, 2 to 4; the first module alone) and lists no job of another module until each of them is built, reviewed
  and signed, or waits for a person; one that waits is named and holds nobody up. A claim outside the wave is refused; only
  the owner's word lets it in (`claim ... --despite "<their words>"`, written down). Never go round it: in one run nearly
  every module was open at once, and what the first ones would have shown was found in all of them.
- **Between two waves: the lessons.** One short job writes what the wave's checks, reviews and mends found more than once
  into `working_claude/RUN_LESSONS.md` and looks for the same faults in what later modules have already. Every writer,
  picture and build agent reads that page first and mends what it names in its own module. Queued factory fixes go in here too.
- **Faults that many modules share are looked for before the first build**, in every module at once. The photographs of all
  written modules are chosen in one go and looked at once (`scripts/photo_plan.py`, the jobs `photos` and `photo-check`), and in
  a rework the pictures and shared 3D parts the course already has, each once: a source in two modules at most and never in
  neighbours, card text on a dark, calm picture. Nobody picks a photograph for a single module past the plan. One wrong
  part drawn once stood in 12 modules and cost a whole extra round of builds.
- **The quick checks come before the queue**: `precheck.py`, and `build_module.py --slides` for the slides that changed. A
  build that stops on what they would have said holds a slot for nothing.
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
- **Builds start only through the gate** (`compile/scripts/build_gate.py <course> --module N`): its quick checks first
  (pre-check, photograph records, the script's checks, the slides' fit - all faults at once), then the computer's queue,
  two builds at once, first come first served - and never alongside factory tests in the shared factory tree: run
  the tests in a worktree (a scratch file in the factory tree makes it dirty and stops every build). In a run a module's package check judges its own files; after assembly
  `check_course_package.py <course>` checks the whole once, with the looks over the course.
- **Web photos go through `photo_search.py` only** (one shared pace for every process; a web fetch or curl to Commons
  gets them all throttled). `COMMONS BUSY` means ask again at the end of the pass, not "no photo".
