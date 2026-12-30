# Play tasks - the trainee does the job

Every trainee question is shown in one frame and played, not ticked. The frame has three places, always the same:

| Place | What it holds | Where it comes from |
|---|---|---|
| Brief, left | the situation, **your job** in one sentence, the step to do now; turns green or red as a whole at the end and says why | `situation`, `question`, `feedback` / `brief` |
| Stage, right | the thing itself, large: a real photograph, a live system, a real form | `answer`, and the build sheet's pictures |
| Bar, bottom | what just happened, and one button that says what it does or what is still missing | the engine |

Nothing is dragged. Every kind is tapped, changes its values from try to try where that makes sense, and answers with a
consequence before it answers with a verdict.

The build sheet turns the frame on for the module: `"task_frame": "play"` (a new course has it from the start). An older
module gets it with `python play_tasks.py on <course>` and a rebuild: **no script is changed**, so nothing is approved again.

## What a question carries

    {"id": "q05", "kind": "self-check", "set": "SC1", "mechanic": "scenario", "sub_ilo": "1.c",
     "situation": "You are the officer on deck. Cargo is running through the loading arms.",
     "question": "Get everybody through the next five minutes.",
     "answer": "...the lines below...",
     "feedback": "Why: first take away what feeds the leak.", "brief": "What feeds the leak?"}

- `question` is the job: one sentence that starts with a verb. `situation` is where the trainee stands, two sentences at most.
- `feedback` is the reason, not a repeat of the answer. `brief` is what to look at again, never the answer.
- Every fact in `answer` has its source, like every other line of a script.

## The twelve universal kinds

### Written as before, played now
These ways of answering are written exactly as they were; the frame plays them.

| Kind | `mechanic` | New and optional |
|---|---|---|
| Incident with consequences | `scenario` | `14:02 \|` in front of a situation shows the time |
| Do the next step | `order`, `build_the_plan` (the cards that do not belong are the traps) | `says`: what happens after a step |
| Stop the tape | `timeline` | `09:31 \|` in front of an event shows the time |
| One at a time | `categorise`, `match`, `true_false` | `says`: why an item belongs where it does |
| Show me | `hotspot`, `label_diagram`, `where_it_sits` | `says`: what a part is for |
| Inspect the scene | `spot_the_hazard` | `says`: why it is wrong, or why it is fine |

`"says"` is one sentence for any step, part or item, by its own words:

    "says": {"Lock the breaker and hang your tag on it": "Your key, your name. Nobody else can close it."}

The plain ways stay for a quick check of a fact, in the same frame: `single_choice`, `multi_select`, `choose_and_justify`,
`compare`, `critique`, `cloze`, `read_instrument`, `spot_the_error` (mark the paper), `find_the_fault` (check the parts),
`fill_matrix` (tap a cell, then its value), `calculate` and `set_value` (work it out).

### New ways of answering
**`operate_system`** - Operate the system. A line that flows, or a board with branches.

    system: line
    parts: Ship tank > Cargo pump > Manifold valve > Shore ESD valve > Shore tank
    flow: 600 m³/h
    pressure: 6 bar, red from 10, scale 16
    end: Cargo pump stopped; Manifold valve shut; Shore ESD valve shut
    never: The moving cargo has nowhere to go, and the pressure jumps.

    system: board
    source: Main switchboard
    branch: Cooling pumps, must stay on => The engine overheats.
    branch: Windlass
    branch: Air conditioning
    fault: 0.02 MΩ, healthy 4.4 MΩ        (one branch that may fail is at fault, another one each time)

    system: network
    source: Network switch
    branch: Bridge, must stay on => The charts stop updating.
    branch: Office PC
    branch: Crew laptop
    branch: Engine control PC, never reached => The engine room loses its screens.
    spread: 16 s

**`read_meter`** - Read the instrument. The number moves before it settles.

    unit: % LEL
    At the pump room door: 0-1
    Beside the drip tray: 3-9
    to 1: Work may go on => It is within the limit on the permit.
    to 10: Stop work and ventilate => Gas is present.
    above: Leave and raise the alarm => It is close to burning.

A place where the numbers mean something else is followed by its own `to` / `above` lines; the others use the last ones. The build sheet names the device:
`"instrument": "oldham_ex2000"` (`knowledge/instruments.json`: its photograph and where its display is).

**`find_the_limit`** - Find it by testing.

    test: Spark, 9 tries
    scale: 0-14 % propane, step 0.5
    zones: Too lean | 2 | It burns | 9.5 | Too rich
    results: nothing, there is too little propane | it burns | nothing, there is too little air
    find: Lower limit = 2; Upper limit = 9.5

The build sheet's `"scene"`: `flame` (gas and a spark), `crack` (a password), or none (a plain test bench).

**`predict_curve`** - Predict, then see.

    x: Temperature of the propane, °C
    y: Pressure in the tank, bar absolute, 0-18
    curve: -42=1.0; -20=2.4; 0=4.7; 20=8.4; 40=13.7
    given: -42
    ask: -20; 0; 20; 40

**`fill_form`** - Fill the real form. One line per row: name | limit | the readings it may show.

    form: Enclosed space entry permit | Part 3: atmosphere
    Oxygen (O₂) | 20.8-21.0 % | 20.9; 18.9-20.2
    Flammable gas (LEL) | 0-1 % | 0-1; 3-8
    decide: May entry go ahead?

**`radio_call`** - Radio call. Each part offers choices, the right one marked `*`, each wrong one with what it causes.

    me: Harbour VTS
    > Baltic Star: Harbour VTS, this is Baltic Star. I am not under command.
    Call: Baltic Star, this is Harbour VTS.* | All ships, this is Harbour VTS. => Baltic Star did not answer.
    Message: Question. Can you anchor?* | Do you need something? => That gave them nothing to answer.
    < Answer. Yes. I can anchor in five minutes.

## The course-made kinds
For the one job a course is really about. A course has one or two; `knowledge/course-kinds.json` says which course may use which.

**`tank_test`** (gas and fuel courses): `limits: O₂ 20.8-21.0; LEL 0-1`, then one line per case: `unsafe | 20.9, 0 | 20.8, 1 | 19.2-19.8, 24-41 => The gas was lying on the bottom.`
(top, middle, bottom: oxygen, LEL) - at least one safe and one unsafe case.
**`radar_traffic`** (VTS and bridge courses): `ships: BALTIC STAR; NORD WIND; ...` - five or more names; the traffic is new each time.
**`clear_inbox`** (IT courses): one message per block: `from | address | subject`, then `body: ...`, `link: words -> address`, then `real => why` or `false => why`.
**`dock_plan`** (project courses): `due: 10; late: 38000 euro; crane: one job at a time`, then a line per job: `Paint the hull | 3 | Dock and wash | crane | 4` (days, the job it waits for or `-`, `crane` or `-`, the day the first plan puts it on).
**`open_phase`** (electrical courses): `note: ...`, `volts: 400` - a new open part each time.

## Quick to make, and still good

1. The signed activity picks the kind (`course-factory/knowledge/instructor-led.json`, "placement"). Do not choose from a list of names.
2. Write the lines. `python play_tasks.py check <script.json>` says in a second what is missing, by question and line.
3. `python play_tasks.py example <mechanic>` prints a complete one to start from.
4. Pictures go in the build sheet, never in the script. A real photograph first; `"figure"`, `"areas"` and `"pictures"` as before.
   Where words stand on the picture (`scenario`, `order`, `build_the_plan`, `timeline`, `radio_call`, `true_false`, `categorise`,
   `match`, `find_the_fault`) only a photograph is shown: `"photo": "assets/img/<file>"`, a photograph of that very place. A drawing
   has words of its own and is left out there. No picture is better than one that gives the answer away or is cut out of a slide.

What makes one good:

- **The wrong way is a real mistake.** Somebody has made it. If nobody would choose it, it teaches nothing.
- **The consequence teaches.** "He walks into the cloud, and it can burn" and not "Wrong".
- **The job is one a trainee will do at work**, in the words used there.
- **Three to six steps.** Longer, and it becomes a test of patience.

## Variety

A set never uses one engine twice in a row, and no engine takes more than a third of a module's questions. Plain choice (one
answer, several answers) takes at most a quarter. Variety is counted by what the hands do (`task_variety.py`).

Nothing is dragged, in any kind. A final assessment keeps the quiet page: it is a test, and only the ways written as before
are asked there.

## Practicals and simulator runs

The same module setting puts the practical sheet (`bench_sheets.py`) and the simulator run (`sim_tasks.py`) in this look. The
page keeps its parts, its record and what it hands in; only one thing at a time is open:

- **Left panel**: what the practical is, which part it is in, the clock, and the safety lines from start to end.
- **Briefing**: the photograph of the equipment or the place, what is needed, the time, who does what.
- **Do the work**: every step in sight, the one to do now open and large, with its own photograph where it has one.
- **Record**: one reading or answer to a screen, numbers on the page's own keypad; a reading outside its limit opens its verdict
  and reason beside it.
- **Sign-off**: the instructor opens the marking; only then the criteria show, a row each, and the trainee's record is closed.

`"photo"`, `"bench_photo"` (the page's own, where the slide's does not suit it) and `"step_photos"` in the build sheet give the pictures. `play_check.py` walks these pages too, done well and badly.
