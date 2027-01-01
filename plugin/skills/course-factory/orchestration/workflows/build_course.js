/* NOVIKONTAS Course Factory - build a whole course in the six stages of orchestration/GUIDE.md.
 *
 * Pass this to the Workflow tool as `script`, with `args`:
 *
 *   { master:  "<absolute path to the operator's folder - it holds source_files/>",
 *     title:   "<the course's name>",
 *     factory: "<the course-factory skill folder>"             (optional: the installed plugin's otherwise)
 *     modules: [1, 2, 3, ...]                                   (pass 2: the module numbers to write and build)
 *     mode:    "automatic" | "manual"                           (optional: the course's own - scripts/course_mode.py)
 *     by:      "<who chose the mode>"                           (with mode)
 *     wave:    4                                                (optional: modules finished before the next ones start)
 *     notes:   "<the operator's words for every agent>" }       (optional)
 *
 * Automatic mode: one pass from the sources to the finished course, with no stop. Manual mode: the run stops twice - with
 * the course plan, until the expert approves it, and with module 1 built, until the expert has checked it - and is run
 * again each time; it goes on where the course stands. The first module is always built alone: what its review finds
 * reaches the others through SEEN_IN_EARLIER_MODULES.md and RUN_LESSONS.md. The others go in waves: no module of the next
 * wave starts before every one of this wave is finished, and what the wave's checks found more than once is written down.
 *
 * Stage 1 (intake + KB), stage 2 (outcomes); then per wave: stage 2b (the photo shelf) and stage 3 (script + its two
 * reviewers) a module, then the photographs of all of them in one go with one picture check (scripts/photo_plan.py), stage 4
 * (build, which runs every check of an approval) and stage 5 (the one-sheet visual review) a module; then stage 6
 * for the whole course. Nothing in a run is approved in anybody's name: the finished course waits for one approval.
 */

export const meta = {
  name: 'novikontas-build-course',
  description: 'Build a course in six stages: intake + KB, outcomes, scripts, build, visual review, package',
  phases: [
    { title: 'Intake', detail: 'The knowledge base from source_files, unasked' },
    { title: 'Outcomes', detail: 'Modules, minutes, ILO map, Sub-ILO proposals - in manual mode the expert approves them' },
    { title: 'Script', detail: 'A photo shelf and one writer a module, then the fact-checker and the cold trainee' },
    { title: 'Build', detail: 'One builder a module, until MODULE CLEAN' },
    { title: 'Review', detail: 'One contact sheet a module, judged by someone who did not build it' },
    { title: 'Package', detail: 'The course pages, the scorecard and the LND package check' },
  ],
}

const A = args || {}
const F = A.factory || '<the course-factory skill folder: Glob **/course-factory/scripts/course_gate.py, the newest plugin version>'
const UX = A.factory ? `${A.factory}/../course-module-ux/measure/scripts` : '<the course-module-ux skill folder>/measure/scripts'
const AGENTS = A.factory ? `${A.factory}/../../agents` : '<the plugin folder>/agents'
const C = `${A.master}/course`
const NOTES = A.notes ? `\n\nTHE OPERATOR SAYS, FOR THIS RUN: ${A.notes}` : ''
const SEEN = `\n\nSEEN IN EARLIER MODULES: if ${C}/working_claude/RUN_LESSONS.md exists, read it first - what the finished modules' checks,
reviews and mends found more than once, how it is avoided, and what of it stands in this module already: mend that first.
Then ${C}/working_claude/SEEN_IN_EARLIER_MODULES.md, when it exists - the faults the visual reviewers found in the modules
built before this one. This module must not have them.`
const SONNET = { model: 'sonnet', effort: 'medium' }
const two = (n) => String(n).padStart(2, '0')
const ONE_SHELL = 'Run every command in the FOREGROUND with the longest timeout the shell allows; never end your turn while one runs.'

/* ---------------------------------------------------------------- 1 · intake + knowledge base */
phase('Intake')
const INTAKE = {
  type: 'object', required: ['kb_ok', 'output'],
  properties: { kb_ok: { type: 'boolean' }, skipped: { type: 'array', items: { type: 'string' } }, output: { type: 'string' } },
}
const intake = await agent(`Run, in ONE shell call, and report. ${ONE_SHELL}

    python "${F}/scripts/course_memory.py" start "${A.master}" --title "${A.title}"${A.mode ? ` --mode ${A.mode} --by "${A.by || 'the operator'}"` : ''}

kb_ok = true when it printed "Knowledge base made", "refreshed", "already up to date" or "already recorded"; else false.
skipped = each line of ${A.master}/source_files/KNOWLEDGE_BASE/SKIPPED_FILES.md that starts with "- ". output = the last
15 lines printed. Fix nothing, write nothing else.`, { label: 'intake:kb', phase: 'Intake', schema: INTAKE, model: 'sonnet', effort: 'low' })
if (!intake || !intake.kb_ok) return { stopped: 'no knowledge base - no script', intake }

/* ---------------------------------------------------------------- 2 · outcomes */
if (!A.modules) {
  phase('Outcomes')
  const OUT = {
    type: 'object', required: ['modules', 'page', 'proposals'],
    properties: {
      modules: { type: 'array', items: { type: 'number' } }, page: { type: 'string' },
      proposals: { type: 'number' }, approved: { type: 'boolean' }, open: { type: 'string' },
    },
  }
  const outcomes = await agent(`Stage 2 of ${F}/orchestration/GUIDE.md for the course in ${A.master}. Read that page, then
${F}/orchestration/INPUTS.md and ${F}/bloom/GUIDE.md - nothing else of the factory. Find the programme and the model course
in source_files; search the knowledge base with ${F}/kb/scripts/kb_tool.py search (cite what you use).

If ${A.master} holds an old course: python "${F}/scripts/old_course.py" inventory <its folder> --course "${C}"
If ${C}/working_claude/portal.json exists, the experts may have answered in the training app: before you write or change
anything, python "${F}/scripts/course_portal.py" pull --course "${C}" - and carry out every note it brings, writing its done.

Write working_claude/programme.json (the programme as it is written: its topics, hours and outcomes) and
working_claude/architecture.json (modules one per programme topic, minutes adding up to the programme's, Main ILOs
verbatim, Sub-ILOs), then:
    python "${F}/scripts/make_architecture_page.py" --course "${C}" --check      until it has nothing that stops approval
    python "${F}/scripts/make_architecture_page.py" --course "${C}"
    python "${F}/scripts/pedagogy_review.py" draft --course "${C}"
    python "${F}/scripts/pedagogy_review.py" next --course "${C}"    and answer each with propose / task, until it says done
Propose a better Sub-ILO only where it gains a clearer verb, the right Bloom level or a measurable standard; never touch a
Main ILO. Then:
    python "${F}/scripts/pedagogy_review.py" proposals --course "${C}"
Then, once more, for the plan as it now is:
    python "${F}/scripts/pedagogy_review.py" render --course "${C}"
    python "${F}/scripts/make_architecture_page.py" --course "${C}"
When portal.json exists and the page was not recorded (manual mode), send the plan to the experts:
    python "${F}/scripts/course_portal.py" push --course "${C}" --pedagogy
approved = it printed "Recorded: the Stage 2 page". Never use --approve: a person does, in manual mode.
modules = the module numbers of the architecture. page = the path of ARCHITECTURE_REVIEW.html. proposals = how many
Sub-ILO proposals. open = what the expert must still decide, in plain words.${NOTES}`,
    { label: 'outcomes', phase: 'Outcomes', schema: OUT })
  if (!(outcomes && outcomes.approved)) {
    return { stage: 2, intake, outcomes, next: 'Manual mode: the expert approves the course plan (make_architecture_page.py --approve --by); then run again with modules. In automatic mode: what the page stopped on is fixed first.' }
  }
  A.modules = outcomes.modules
}

/* ---------------------------------------------------------------- the gate, checked - not trusted */
const GATE = {
  type: 'object', required: ['open', 'first_module_waits', 'output'],
  properties: { open: { type: 'boolean' }, first_module_waits: { type: 'boolean' }, output: { type: 'string' } },
}
const gate = await agent(`Run exactly this and report: python "${F}/scripts/course_gate.py" "${C}"
open = true only if it exited 0. first_module_waits = true only if it printed "MODULE 1 IS NOT CHECKED YET". output = what it printed, word for word. Fix nothing.`,
  { label: 'gate', phase: 'Script', schema: GATE, model: 'sonnet', effort: 'low' })
if (!gate || !gate.open) return { stopped: 'the gate is closed', gate }

/* ---------------------------------------------------------------- 3 · script and its reviewers */
const SCRIPT = {
  type: 'object', required: ['module', 'gates_failing'],
  properties: { module: { type: 'number' }, gates_failing: { type: 'number' }, said: { type: 'string' } },
}
const shelf = (n) => `Make the photo shelf of module ${n}, before its script is written: the real photographs its slides can be planned
on. Read stage 2b and "Photographs before the words" in ${F}/orchestration/GUIDE.md - nothing else. Course: ${A.master}.
    python "${F}/kb/scripts/kb_tool.py" search <the KB> "<words>" --course "${C}"     the real things it speaks of: equipment, places, people at work, papers, screens
    python "${F}/../course-visuals/scripts/photo_shelf.py" make "${C}" --module ${n} --about "<a real thing>" [--about ...] --web
Open each numbered sheet it names ONCE, then keep every good photograph with what it really shows:
    python "${F}/../course-visuals/scripts/photo_shelf.py" keep "${C}" --module ${n} --photo <number> --shows "<what is in it>" --for "<Sub-ILO>#<point>"
${ONE_SHELL} kept = how many you kept. bare = the points with no photograph. Never keep one that only nearly fits.${NOTES}`
const SHELF = { type: 'object', required: ['kept'], properties: { kept: { type: 'number' }, bare: { type: 'array', items: { type: 'string' } } } }
const write = (n) => `Write module ${n}'s content script. Read ${F}/script/GUIDE.md - the writer card - and NOTHING else of the
factory; never a rule file (the check reads the rules and prints findings). Course: ${A.master}.
    python "${F}/scripts/module_skeleton.py" make "${C}" --module ${n}
    python "${F}/kb/scripts/kb_tool.py" search <the KB> "<words>" --course "${C}"     for every fact; cite it in "src"
    python "${F}/scripts/content_script.py" check "${C}" --module ${n}               until no gate fails
${ONE_SHELL} gates_failing = the gate fails check still prints.${SEEN}${NOTES}`
const review = (n, who) => `Act as the ${who} agent: read ${AGENTS}/${who}.md and do exactly what it says for module ${n} of
${A.master} (script: ${C}/working_claude/script/M${two(n)}.json). Return its change list as "said".`
const carryOut = (n, fc, tr) => `The two reviewers of module ${n} left these change lists. Carry out each item in the script
(${C}/working_claude/script/M${two(n)}.json) once - the writer card ${F}/script/GUIDE.md says how; nothing else of the factory.
Then run python "${F}/scripts/content_script.py" check "${C}" --module ${n} until no gate fails, and
python "${F}/scripts/content_script.py" render "${C}" --module ${n}.
Last, the same checks the build starts with, words that must fit their slides included - correct the script until it passes:
    python "${F}/scripts/content_script.py" clear "${C}" --module ${n}
gates_failing = 0 when that printed "passed every check", else how many things it still names. Never approve the script.

FACT-CHECKER:
${(fc && fc.said) || '(nothing returned)'}

COLD TRAINEE:
${(tr && tr.said) || '(nothing returned)'}${SEEN}${NOTES}`

/* ---------------------------------------------------------------- 3c · the photographs of the course, once */
const PLAN = `python "${F}/scripts/photo_plan.py"`
const photoPlan = (failed) => `Choose the photographs of the whole course in one go, before anything is built: every slide, tile, question and
practical that wants one, for all modules whose script is written. The script holds the rules (a source in two modules at
most, never in neighbours; crops are one source; a question's photograph does not say its answer, and is dark and calm where
white card text stands; its size) and refuses what breaks one: take another, never go round it. Course: ${C}
    ${PLAN} make "${C}"                       the places by subject; what is chosen already stays, never choose it again
    ${PLAN} offer "${C}" --library <the course's subject library id>          the course's own files and the libraries first
    ${PLAN} offer "${C}" --library <id> --web   then the web, for the subjects with too few; again until it names none
        (it is photo_search.py underneath: any licence, the credit kept; COMMONS BUSY means again at the end, not "none")
    ${PLAN} offer "${C}" --subject <N> --web --words "<the thing's usual name>"     once, for a subject it found nothing for
Open each numbered sheet ONCE. Then place by place, a slide before a question:
    ${PLAN} pick "${C}" --photo <number> --place "M05 s07" --shows "<what is really in it>" --reads "<words and numbers one can read, or none>" --by "photos (workflow picker)"
Each photograph goes to one place; a second place only in a module further on, when no other true one is there. People only
with the protection the course teaches. Never one that only nearly fits. Where none is found the place gets a figure - there is no
photograph to take:
    ${PLAN} leave "${C}" --place "M05 s07" --why "<what was searched>"
    ${PLAN} check "${C}"                      until it finds nothing
${failed ? `The picture check failed these; their places are open again, and nothing else changes:\n${failed}\n` : ''}${ONE_SHELL} open = what check still names.${SEEN}${NOTES}`
const PHOTOS = { type: 'object', required: ['open'], properties: { open: { type: 'number' }, figures: { type: 'array', items: { type: 'string' } } } }
const photoCheck = `The one picture check of the whole course, before anything is built. You did NOT pick these. Read
${AGENTS}/picture-checker.md for how to judge; the commands are these. Course: ${C}
    ${PLAN} sheet "${C}"                      each picture and each shared 3D part once, with what its places name
Look at each sheet once, and open at full size every picture you are not sure of, every question's, and every 3D part's. Then one verdict each:
    ${PLAN} verdict "${C}" --photo <id> --checker "photo-check (workflow checker)" --sees "<..>" --match yes|partly|no --kind <..> --context <..> [--wrong gives_answer,..] --people none|protected|unprotected
    ${PLAN} verdict "${C}" --part <3D part> --checker "photo-check (workflow checker)" --sees "<..>" --match yes|no
A picture with several places must be right for all of them. A 3D part is right when it is built as the real thing is (a vent mast open upward, a valve on its pipe);
a wrong one also goes to python "${F}/compile/scripts/factory_freeze.py" queue add "${C}" "<what is wrong>" --file course-visuals/kit3d. Last:
    ${PLAN} place "${C}" --library <the course's subject library id>          the passed ones into the modules and their build sheets
${ONE_SHELL} failed = each picture or part that does not pass, with its places and the reason.${NOTES}`

/* ---------------------------------------------------------------- between two waves */
const lessons = (mods) => `Between two waves: what the finished modules' checks, reviews and mends found more than once must not be made again.
    python "${F}/scripts/run_status.py" found "${C}" --modules ${mods.join(',')}
Read what it prints (and the files it names). Then add one part to ${C}/working_claude/RUN_LESSONS.md - keep the parts before it - headed exactly
## ${mods.map((n) => `M${two(n)}`).join(', ')}
Under it, in plain words, at most 12 lines: each fault found in two modules or more, or found once and sure to come back (a
shared part, a template, a photograph, a wording): what it is, where, and how the next module avoids it. No fault of one module only.
Then look through what is already made in the later modules (scripts, build sheets, figures, the photo plan) for the same
faults, by a search and not by reading everything, and add "Already there:" with one line a module: the module, the slide or
question, the fault. Change nothing in a module: whoever works on it next mends it first. A fault of the factory's own goes to
python "${F}/compile/scripts/factory_freeze.py" queue add "${C}" "<finding>" --file <the factory's file>. lines = how many lessons.${NOTES}`

/* ---------------------------------------------------------------- 4 · build, 5 · visual review */
const BUILT = {
  type: 'object', required: ['clean', 'last_line'],
  properties: { clean: { type: 'boolean' }, last_line: { type: 'string' }, builder: { type: 'string' } },
}
const build = (n, fails) => `Build module ${n} of ${A.master}. Read ${F}/compile/BUILDER_CARD.md - it is your whole job - and
nothing else of the factory.
    python "${F}/compile/scripts/build_module.py" "${A.master}" --module ${n} --no-course-pages
until it prints MODULE CLEAN (or PASS). ${ONE_SHELL}
${fails ? `The visual reviewer failed these - fix exactly them, then build again:\n${fails}\n` : ''}Never run walk_review.py: the
review is someone else's. clean = it printed MODULE CLEAN or PASS. builder = "build:${n} (workflow builder)".${SEEN}${NOTES}`
const VIS = {
  type: 'object', required: ['signed', 'fails'],
  properties: { signed: { type: 'boolean' }, fails: { type: 'array', items: { type: 'string' } }, notes: { type: 'string' } },
}
const pictures = (n) => `Picture pass for module ${n} of ${A.master}, before its build. The course's photographs are chosen and in the build
sheet: change none of them. This pass is for what the photo plan left:
    ${PLAN} show "${C}" --module ${n}
A place it left for "a figure" gets one: the n2d or 3D kit's own form, by ${F}/compile/BUILDER_CARD.md, named in the build sheet.
A slide or task that shows a thing (its "picture", "visual", a case or question about a thing, a task's rig) and is in neither
is found as the visual-sourcer agent does it (read ${AGENTS}/visual-sourcer.md), in ONE pass: the subject libraries first - python "${F}/../course-visuals/scripts/photo_search.py" library "<words>" searches every
library on G:/My Drive/Course Libraries (aboard before ashore; add --place any for a slide that is not about a ship; one a subject check
failed is left out) - then the course's found_sources, then the web (Wikimedia Commons, the makers' own pages) only for what the
libraries lack, Commons only through photo_search.py search (its "COMMONS BUSY" means ask again at the end of the pass, not
"no photo"). A web photo of any licence is used with its credit; take it with photo_search.py take ... --subject <the course's
library id> so it joins that library (a library photo is placed with use_asset.py and its credit kept). Save each into ${C}/modules/module${two(n)}/assets/img with its credit in _photo_meta.json, and name it in the
build sheet (${C}/working_claude/script/M${two(n)}.build.json) as the slide's "figure". Never crop by hand - the deck fits one
image to every screen. A photograph for a place of the plan goes through ${PLAN} pick, so its rules hold.
What is not found in about five minutes gets a figure: there is no photograph to take. Write "picked_by": "pictures:${n} (workflow picker)" in each record. ${ONE_SHELL} found = how many placed; figures = the slides that got a figure.${SEEN}${NOTES}`
const PICS = {
  type: 'object', required: ['found'],
  properties: { found: { type: 'number' }, figures: { type: 'array', items: { type: 'string' } } },
}
const pictureCheck = (n) => `Subject check of the pictures of module ${n} of ${A.master}, before its build. You did NOT pick them.
Read ${AGENTS}/picture-checker.md and follow it: ${F}/scripts/picture_check.py queue "${A.master}" --module ${n}, look at each
picture it lists once, and record what you see with picture_check.py record, checker "picture-check:${n} (workflow checker)".
${ONE_SHELL} checked = pictures recorded; failed = each picture whose verdict does not pass, with the reason.${NOTES}`
const CHECKED = {
  type: 'object', required: ['checked', 'failed'],
  properties: { checked: { type: 'number' }, failed: { type: 'array', items: { type: 'string' } } },
}
const compose3d = (n) => `Compose the 3D scenes of module ${n} of ${A.master}. The builder placed the parts only. Read
${AGENTS}/scene-composer.md and follow it: it sets each scene's camera, framing and what each step lights, looking at the
rendered picture of every step before it reports. If ${C}/working_claude/figures/M${two(n)} holds no .kit3d.json, change
nothing and answer composed = 0. ${ONE_SHELL} composed = the scenes you looked at and set; problems = each part the builder
must fix.${NOTES}`
const LESSONS = { type: 'object', required: ['lines'], properties: { lines: { type: 'number' } } }
const COMPOSED = {
  type: 'object', required: ['composed'],
  properties: { composed: { type: 'number' }, problems: { type: 'array', items: { type: 'string' } } },
}
const look = (n, builders) => `You did NOT build or fix module ${n}. Review it as the owner would: gate 9 first - a slide that does not
teach is a fail (the wrong subject or a shore photo on a ship slide, a half-empty slide, a question that only repeats the
slide before it, the right option plainly the longest, a box standing in for a machine) - then gates 5 and 6.
    python "${UX}/walk_review.py" sheet "${A.master}" --module ${n}
Read the brief it names (visual_brief.md) and each contact sheet once: it shows the module as a whole (variety, rhythm,
the same point twice). The tiles are too small to judge a slide by: open each slide's last-stop tile (sNN_kK.png, the
highest K) at FULL SIZE for EVERY unit the sheet raises any question on, and for every picture of a thing and every
question with options. A fail you did not open at full size is not allowed; a pass of a slide you doubted and did not open
is not allowed either.
Write your JSON exactly as the brief says to a file beside the brief (visual.json), with "reviewed_by":
"visual:${n} (workflow reviewer)", then:
    python "${UX}/walk_review.py" sign-visual "${A.master}" --module ${n} --review <that file> ${builders.map((b) => `--built-by "${b}"`).join(' ')}
signed = it exited 0 or 1. fails = each line it printed under OPEN FAILS. notes = your five notes in one line each.`

async function script(n) {
  await agent(shelf(n), { label: `shelf:${n}`, phase: 'Script', schema: SHELF, ...SONNET })
  const s = await agent(write(n), { label: `script:${n}`, phase: 'Script', schema: SCRIPT })
  const [fc, tr] = await parallel([
    () => agent(review(n, 'fact-checker'), { label: `facts:${n}`, phase: 'Script', ...SONNET }),
    () => agent(review(n, 'task-readiness'), { label: `cold:${n}`, phase: 'Script', model: 'sonnet' }),
  ])
  const done = await agent(carryOut(n, fc, tr), { label: `script-fix:${n}`, phase: 'Script', schema: SCRIPT })
  return !done || done.gates_failing ? { module: n, stage: 3, script: done || s, next: 'the script still fails its checks' } : null
}

/* the photographs: chosen for all, looked at once, and once more only for what failed; what fails twice gets a figure */
async function photographs() {
  await agent(photoPlan(), { label: 'photos', phase: 'Script', schema: PHOTOS, ...SONNET })
  const seen = await agent(photoCheck, { label: 'photo-check', phase: 'Script', schema: CHECKED, ...SONNET })
  if (seen && seen.failed && seen.failed.length) {
    await agent(photoPlan(seen.failed.join('\n')), { label: 'photos2', phase: 'Script', schema: PHOTOS, ...SONNET })
    await agent(photoCheck, { label: 'photo-check2', phase: 'Script', schema: CHECKED, ...SONNET })
  }
}

async function finish(n) {
  const pics = await agent(pictures(n), { label: `pictures:${n}`, phase: 'Build', schema: PICS, ...SONNET })
  const seen = await agent(pictureCheck(n), { label: `picture-check:${n}`, phase: 'Build', schema: CHECKED, ...SONNET })
  if (seen && seen.failed && seen.failed.length) {            /* one more pass of the picker for the failed ones, then a new look */
    await agent(`${pictures(n)}\n\nOnly these failed the independent subject check - replace each with a picture of what its slide names (aboard, when the slide is about a ship):\n${seen.failed.join('\n')}`,
      { label: `pictures2:${n}`, phase: 'Build', schema: PICS, ...SONNET })
    await agent(pictureCheck(n), { label: `picture-check2:${n}`, phase: 'Build', schema: CHECKED, ...SONNET })
  }
  const builders = [`build:${n} (workflow builder)`]
  let b = await agent(build(n),{ label: `build:${n}`, phase: 'Build', schema: BUILT, ...SONNET })
  if (!b || !b.clean) return { module: n, stage: 4, build: b }
  await agent(compose3d(n), { label: `compose3d:${n}`, phase: 'Build', schema: COMPOSED, model: 'opus', effort: 'medium' })   /* the camera is an Opus job, never the builder's */
  let v = await agent(look(n, builders), { label: `visual:${n}`, phase: 'Review', schema: VIS, ...SONNET })
  if (v && v.fails && v.fails.length) {                       /* one fix round, one more look - never a third */
    builders.push(`fix:${n} (workflow fixer)`)
    b = await agent(build(n, v.fails.join('\n')).replace(`build:${n} (workflow builder)`, builders[1]),
      { label: `fix:${n}`, phase: 'Build', schema: BUILT, ...SONNET })
    v = await agent(look(n, builders), { label: `visual2:${n}`, phase: 'Review', schema: VIS, ...SONNET })
  }
  const open = (v && v.fails) || []
  /* done only when the look is signed with no open fail; what is left goes to a named person (walk_review.py accept) */
  return { module: n, stage: 5, done: !!(v && v.signed && !open.length), build: b, visual: v, pictures: pics, for_operator: open }
}

/* one wave: its scripts, its photographs in one go, its builds and reviews - and, when another wave follows, its lessons */
async function wave(mods, another) {
  const failed = (n) => (e) => ({ module: n, error: String(e) })
  const stopped = await parallel(mods.map((n) => () => script(n).catch(failed(n))))
  const ready = mods.filter((n, i) => !stopped[i])
  if (ready.length) await photographs()
  const built = await parallel(ready.map((n) => () => finish(n).catch(failed(n))))
  if (another) await agent(lessons(mods), { label: 'lessons', phase: 'Review', schema: LESSONS, ...SONNET })
  return [...stopped.filter(Boolean), ...built]
}

const WAVE = Math.max(1, A.wave || 4)
const results = []
let rest = A.modules
if (A.modules.length > 1 && (gate.first_module_waits || !A.first_ok)) {      /* module 1 alone: its faults are not made again in the others */
  results.push(...await wave([A.modules[0]], true))
  rest = A.modules.slice(1)
  if (gate.first_module_waits) {
    return { stopped: 'manual mode: the expert checks module 1 before any other is built', first: results[0],
      next: `The expert opens module ${A.modules[0]}'s deck. What they change goes into the course's standards first; after their yes: course_mode.py "${C}" --first-module-ok --by "<name>", then run again with the other modules.` }
  }
}
for (let i = 0; i < rest.length; i += WAVE) results.push(...await wave(rest.slice(i, i + WAVE), i + WAVE < rest.length))

/* ---------------------------------------------------------------- 6 · package */
phase('Package')
const built = results.filter((r) => r && r.stage === 5).map((r) => r.module)
const pack = built.length ? await agent(`Run, in the FOREGROUND, and report the last lines of each:
    python "${F}/compile/scripts/compile_course.py" "${A.master}"
${built.map((n) => `    python "${F}/compile/scripts/build_module.py" "${A.master}" --module ${n}`).join('\n')}
    python "${F}/scripts/gold_standard.py" score "${C}"
    python "${F}/scripts/course_overview.py" "${C}"
    python "${UX}/walk_review.py" order "${A.master}"
    python "${F}/scripts/check_course_package.py" "${A.master}"
    python "${F}/scripts/course_mode.py" "${C}"
Fix nothing. Say which modules printed PASS, whether walk_review order passed and whether the package check passed; give the last command's
list of what waits for a person in full.`, { label: 'package', phase: 'Package', ...SONNET }) : null

return {
  intake: { skipped: intake.skipped || [] },
  modules: results,
  script_fails: results.filter((r) => r && r.stage === 3).map((r) => r.module),
  not_done: results.filter((r) => r && r.stage === 5 && !r.done).map((r) => r.module),
  not_built: results.filter((r) => r && (r.stage === 4 || r.error)).map((r) => r.module),
  for_operator: results.filter((r) => r && r.for_operator && r.for_operator.length).map((r) => ({ module: r.module, fails: r.for_operator })),
  next: `The course waits for one approval by a person: python "${F}/scripts/course_mode.py" "${C}" shows what, --approve --by "<name>" gives it.`,
  package: pack,
}
