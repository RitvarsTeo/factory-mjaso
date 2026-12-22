# Build a whole course - the six stages, what each reads and writes

One page. Each stage names the only files it reads; an agent reads nothing else (no rule files: the checks read the
rules and print findings). `scripts/run_status.py` writes each agent's brief in `workflows/build_course.js`'s wording.
Input formats: `INPUTS.md`.

Paths: `<master>` is the operator's folder (it holds `source_files/`); `<course>` is `<master>\course`. Scripts are under
the course-factory skill folder.

| # | Stage | Who | Reads | Runs | Writes | Done when |
|---|---|---|---|---|---|---|
| 1 | Intake + KB | one agent, Sonnet low | `source_files/` | `scripts/course_memory.py start <master> --title "<name>"` (builds the KB unasked); `kb/scripts/kb_tool.py sources <kb> --course <course>` | `working_claude/COURSE_STATE.md`, `intake.json`, `source_files/KNOWLEDGE_BASE/` with `SKIPPED_FILES.md` | the KB decision is recorded; the skipped list told to the operator |
| 2 | Outcomes | the session's model | `INPUTS.md`, the programme, the KB (`kb_tool.py search`), `bloom/GUIDE.md` | `make_architecture_page.py --course <course> --check`, then without; `pedagogy_review.py draft / next / propose` per outcome; `proposals` | `working_claude/architecture.json`, `ilo_map.json`, `pedagogy_review.json`, `to_review/ARCHITECTURE_REVIEW.html` | the expert approved the page (`make_architecture_page.py --approve --by`) and ruled on each Sub-ILO proposal |
| 2b | Photo shelf, per module | one picture agent, Sonnet medium | the Sub-ILOs, the KB's names of real equipment and places | `photo_shelf.py make <course> --module N --about "<thing>" ... --web`; ONE look at each sheet; `keep` with what each shows | `working_claude/visuals/MNN_photo_shelf.json` | every point has a photograph or is known to have none |
| 3 | Script, per module | one writer a module, session's model | `script/GUIDE.md` (the writer card) and the KB - nothing else | `module_skeleton.py make <course> --module N`; `kb_tool.py search`; `content_script.py check` until clean; `render` | `working_claude/script/MNN.json`, `to_review/MNN_SCRIPT_REVIEW.html` | no gate fails |
| 3b | Script review | `fact-checker` + `task-readiness` agents, side by side | the script and the KB; the slides before each question | their own commands (`plugin/agents/*.md`) | their change lists | both lists carried out once, `check` clean, the expert approved (`content_script.py approve --by`) |
| 3c | Pictures, per module | one picture agent a module (`plugin/agents/visual-sourcer.md`), Sonnet medium | the approved script, the libraries' index, `found_sources` | the libraries first, then the web, in ONE pass; then `picture_check.py` by a second agent | the photos in `modules/moduleNN/assets/img` with `_photo_meta.json` credits; each slide's `figure` in `MNN.build.json` | every slide about a thing has a checked picture or a `photo_to_take` |
| 4 | Build, per module | one builder a module, Sonnet medium | `compile/BUILDER_CARD.md` and nothing else | `compile/scripts/build_module.py <master> --module N --no-course-pages` | `modules/moduleNN/` | `MODULE CLEAN` (the walk review is stage 5's) |
| 5 | Review, per module | one visual reviewer a module, Sonnet medium - never the builder (`sign-visual` refuses a builder's name) | the contact sheet (`_build/walk/MNN/sheets/MODULE*.png`, 12 tiles a picture) and its `visual_brief.md` | `walk_review.py sheet <master> --module N`; `sign-visual ... --review <json> --built-by "<builder>"`; `gold_standard.py score <course>` | `_build/MNN_walk_review.json`, `_build/MNN_visual_notes.json` | `walk_review.py verify` passes; `build_module.py` prints `PASS MNN` |
| 6 | Package + publish | the coordinator alone | the built modules | `compile_course.py`, `course_overview.py`, `check_course_package.py`, then `course_portal.py upload` | `COURSE.html`, the LND package | the package check passes |

## The coordinator

A coordinator session runs `run_status.py next <course> [--wave 4] [--builds 1]`, starts the agents it lists with the
brief and model given, and ends its turn; a fresh session for the next wave, going on from `working_claude/RUN_STATUS.md`.
Agents report with `run_status.py claim / done / blocked`, never by messages between sessions. `status` shows each
module's stage, `stalled` what stopped writing. `--ai "<session>" --for "<expert>"`
offers the approvals too.

## The rules that hold it together

- **Everything shared is decided at stage 2**: minutes per module, module split, ILO map, Sub-ILO wording.
  `scripts/course_gate.py` refuses a module until the page is approved and the KB exists.
- **One slide changed after the build: `scripts/slide.py`.** Words (propose, apply, fact check, approve), picture, layout,
  focus and the build of that slide in one command; a step that stops says so.
- **No KB, no script**, unless there is no source file at all.
- **The factory is frozen during a run.** A course is built with one factory commit, pinned in
  `working_claude/FACTORY_PIN.json` (the first clean build pins it); `build_module.py` stamps logs and `_last.json` with
  the commit and a dirty flag, and refuses another commit or an uncommitted tree unless given `--factory-change "<why>"`. A factory bug a builder meets goes to `working_claude/FACTORY_FIXES.md`
  (`factory_freeze.py queue add <course> "<finding>" --file F --module N --slide sNN`), never into the factory. One fix
  window a run, with every module between jobs: read `queue summary`, fix in a separate worktree, test, merge,
  `factory_freeze.py pin <course> --why "<reason>" --closes <numbers|file|all>`, rebuild `factory_freeze.py stale
  <course>`. The pin holds while a job is claimed or a build runs (`--blocks-every-module "<why>"` overrides).
- **One agent, one folder.** A module's agents write only that module's files; course pages, package and publish are
  the coordinator's alone.
- **The owner looks at the first module before the rest are built** (`next --first-ok`): a fault in a layout or rule is
  fixed in the factory once.
- **Photographs before the words (stage 2b).** The skeleton plans a photo slide where the shelf holds a kept photograph,
  a figure where it does not; the writer writes on what the photo shows. Stage 3c looks only for what is still missing.
- **Pictures before the build (stage 3c), about 2 minutes a picture.** One pass finds every picture; the builder only
  places them and never crops by hand (the deck fits one image to every screen). With `photo_search.py`: `needs <course>`
  once, then per picture `library "<words>"` first (aboard before neutral before
  ashore), else the web: `search "<words>" --shape ...` -> ONE look at the contact
  sheet -> `take <candidates.json> <n> --course ... --module N --slide sNN --subject <library id>` (it joins that library).
  A finished course adds its photos once with `harvest`.
- **A second agent checks the subject.** The picker never judges its own picks: `plugin/agents/picture-checker.md` runs
  `scripts/picture_check.py` and records, per new or changed picture, what it sees and whether that is what the slide
  names. The pre-check refuses a module whose
  pictures lack a passing, current verdict (escape: a named person's `accept` with a reason).
- **Agents never wait for pictures.** A web call past 60 s is dropped; place the best stand-in.
- **A one-slide fix rebuilds that slide.** After a PASS, `build_module.py` rebuilds and re-reviews only what changed;
  one full build before signing.
- **A module is looked at right after its first clean build.** The next one starts when this one's
  review is signed with no open fail (or a person accepted it). Each signed review refreshes
  `working_claude/SEEN_IN_EARLIER_MODULES.md`, which the later briefs read. `walk_review.py order <master>` fails a course built past a module with no clean look.
- **Two looks, never a third.** Stage 5: first review, one fix round by the builder, one review of the new sheet. What
  still fails goes on the operator's list (`walk_review.py accept` / `reopen` are the operator's own).
- **After the build:** `fix/GUIDE.md`. **Every session's job rules:** `RUN_RULES.md`.

## The expert's decisions, and the AI standing in

The expert accepts the Stage 2 page, each Sub-ILO proposal and each script; Main ILOs never change. When the owner has
said the AI decides for an expert, it does and records it:

    pedagogy_review.py accept-all --course <course> --ai "<session>" --for "<expert>"
    make_architecture_page.py --course <course> --approve --by "AI (<session>) for <expert>"
    content_script.py approve <course> --module N --by "AI (<session>) for <expert>"

`working_claude/AI_ACCEPTED_SUB_ILOS.md` lists what the AI accepted; the expert may reject any later.

## Visual review rubric (stage 5)

Gate 5 (what a trainee sees broken, empty, repeated or missing) and gate 6 (instructor-only matter on a trainee screen)
fail; gate 7 is a person's check of every AI picture (`walk_review.py ai-check`). Full wording: `walk_review.py`
(`VISUAL_RUBRIC`, `VISUAL_GATES`).
