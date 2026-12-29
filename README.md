# assessio

`assessio` is a Typst library for building assessments with reusable task definitions, rubric tables, grade tables, and per-student output.

The repository also includes an optional helper app in `extra/assessio`. It is not required to use `lib.typ`, but it can generate an ODS grading sheet and compile per-student rubric PDFs. If you prefer a single executable over the Python script, `bash extra/build-assessio` builds a standalone binary in `extra/dist/assessio`.

## What the library does

With `assessio`, you can:

- define tasks and subtasks once,
- attach expectations with point values,
- organize regular tasks into groups,
- define elective groups where only the best `n` tasks count,
- render a rubric and grade distribution from the collected data,
- load student lists and generate one rubric page per student from a score file.

## Importing the library

From a Typst project:

```typst
#import "@preview/assessio:0.1.0": *
```

For a narrower import:

```typst
#import "@preview/assessio:0.1.0": task, subtask, expectation, show-rubric
```

Inside this repository, the bundled examples keep using relative imports such as `#import "../lib.typ": *`.

## Quick start

```typst
#import "@preview/assessio:0.1.0": *

#task-group("A", label: "Algebra")
#elective-group("G", label: "Geometry choices", counted-tasks: 1)

#task(1, group: "A")[
  Solve the equation.
  #show-points(group: "A", task: 1)

  #expectation(points: 1, [Uses a valid method.])
  #expectation(points: 1, [Gives the correct result.])
]

#task(2, title: [Function values])[
  Evaluate the function values.
  #show-points(task: 2)

  #subtask("a")[
    Compute $f(2)$.
    #show-points(part: "a")
    #expectation(points: 1, [Substitutes correctly.])
    #expectation(points: 1, [Gives the correct result.])
  ]
]

#elective-task(3, group: "G")[
  Solve the elective problem.
  #elective-show-points(group: "G", task: 3)

  #elective-expectation(points: 2, [Provides a correct solution.])
]

#additional-expectation(points: 1, [Shows clear reasoning.])

#show-rubric()
#show-grade-table()
```

Compile the bundled example from the repository root with:

```sh
typst compile --root . examples/basic.typ
```

## Core concepts

### Localization

`assessio` defaults to English, but it also supports built-in German text and custom language maps.

The localization helpers live in `i18n.typ` and are re-exported through the package entrypoint, so normal usage can keep importing from `assessio`.

Use `set-language(...)` near the top of your document, before defining tasks and rendering output:

```typst
#import "@preview/assessio:0.1.0": *

#set-language(lang: "de")
```

This is a convenience wrapper around Typst's own language setting. The following is equivalent:

```typst
#set text(lang: "de")
```

The active text language changes the generated text used by:

- `task` and `elective-task`,
- `show-rubric`,
- `show-grade-table`,
- `show-final-grade-signature`,
- `generate-with-all-rubrics`.

When `lang: "de"` is active and you do not pass a custom `scale:`, the built-in German grade scales are used automatically.

For custom languages, keep the Typst language in sync with your translation keys and add translations with `set-i18n-map(...)`.

```typst
#set text(lang: "fr")

#set-i18n-map((
  rubric_title: (fr: "Barème"),
  task_heading: (fr: "Exercice"),
  elective_task_heading: (fr: "Exercice au choix"),
  total_label: (fr: label => "Total " + label),
  counted_tasks_note: (fr: (counted, total, max) => [Compter #counted de #total exercices, max. #max pts.]),
))
```

Custom entries are merged into the built-in `assessio-i18n-map`, so you only need to provide the keys you want to add or override.

You can also override selected built-in German labels:

```typst
#set-language(lang: "de")
#set-i18n-map((
  rubric_title: (de: "Bewertungsübersicht"),
))
```

To clear previously added overrides, call:

```typst
#reset-i18n-map()
```

The built-in translation dictionary exported by the package is:

- `assessio-i18n-map`

The most important translation keys are:

- `task_group`
- `elective_group`
- `task_heading`
- `elective_task_heading`
- `alternative_expectation`
- `points_suffix`
- `points_suffix_singular` (used by `show-points` when a task or part is worth exactly 1 point)
- `bonus_suffix`, `bonus_suffix_singular` (bonus points in `show-points`)
- `criterion_header`
- `points_header`
- `score_header`
- `total_label`
- `rubric_title`
- `task_label`
- `grouped_task_label`
- `elective_tasks_title`
- `elective_task_label`
- `counted_tasks_note`
- `counted_score_note`
- `additional_expectations_title`
- `expectation_header`
- `label_header`
- `total_additional_label`
- `grand_total_label`
- `final_grade_label`
- `guardian_signature_label`
- `page_name_label`
- `grade_distribution_title`
- `grade_points_header`
- `grade_header`
- `at_least_header`

Each key maps to a language dictionary such as:

```typst
(
  en: "Rubric",
  de: "Erwartungshorizont",
  fr: "Barème",
)
```

For dynamic labels, the language value can also be a function:

```typst
(
  en: label => "Total " + label,
  de: label => "Summe " + label,
)
```

### Tasks and context

`task` and `elective-task` establish context for nested expectations. Inside a task, `expectation(...)` automatically inherits the current task number and active subtask path. Inside an elective task, `elective-expectation(...)` does the same.

`subtask` creates nested part identifiers using dot notation. For example:

- subtask `"a"` inside task `2` becomes part `a`
- nested subtask `"i"` inside `a` becomes part `a.i`

These part identifiers are used in rubric rows and score keys.

### Expectations

Expectations are the rows that appear in the rubric. Each expectation has:

- a description,
- a point value,
- an associated task,
- an optional part,
- an optional group.

Descriptions are passed as trailing content arguments:

```typst
#expectation(points: 2, [Explains the method clearly.])
#elective-expectation(points: 1, [Uses the correct formula.])
#additional-expectation(points: 1, [Uses clear notation.])
```

Bonus points are reachable but do not raise the maximum: pass `bonus: true`.
The rubric shows them as `+2`, totals as `42 (+10)`, and `show-points` as
"(4 Punkte, +2 Bonuspunkte)". Grade cutoffs use the maximum without bonus points,
so a student's score may exceed it.

```typst
#expectation(points: 2, bonus: true, [Solves the extra question.])
```

### Solutions

`solution` records a model solution for the task or subtask it sits in. Like an
expectation it renders nothing in place; `show-solution` prints all of them, ordered as
in the document, with the task-group label, the task heading and the subtask letter.

```typst
#task(1)[
  #subtask("a")[
    Solve $2x = 4$.
    #expectation(points: 1, [Solves the equation.])
    #solution[$x = 2$]
  ]
]

#pagebreak()
#show-solution()
```

A solution is ordinary markup — separate the steps with blank lines:

```typst
#solution[
  $f'(x) = 3x^2 - 3 = 0 <=> x = plus.minus 1$

  $f''(-1) = -6 < 0$

  $=>$ maximum at $x = -1$
]
```

### Task groups

`task-group` lets you collect multiple regular tasks under a shared heading in the rubric.

### Elective groups

`elective-group` defines a group of elective tasks where only the best `counted-tasks` tasks contribute to the maximum point total. The rubric shows each elective task separately and adds one summary row for the counted result.

## API reference

### Structure and task definition

| Function | Purpose |
| --- | --- |
| `set-language(lang: "en", region: none)` | Convenience wrapper for `#set text(lang: ..., region: ...)`. |
| `set-i18n-map(map)` | Merge custom translations into the built-in `assessio-i18n-map`. |
| `reset-i18n-map()` | Clear custom translation overrides added with `set-i18n-map()`. |
| `reset-assessment-state()` | Clear collected tasks, expectations, groups, and render state before defining a new assessment in the same document. |
| `task-group(id, label: none)` | Register a group for regular tasks. |
| `elective-group(id, label: none, counted-tasks: 1)` | Register a group for elective tasks and define how many tasks count. |
| `task(number, group: none, title: none, body)` | Define a regular task block. An optional `title` is shown after the number, both in the heading and in the rubric ("Task 2: Function values"). |
| `elective-task(number, group: none, title: none, body)` | Define an elective task block; `title` works as for `task`. |
| `subtask(letter, body)` | Define a nested part within the current task. |

Notes:

- `group:` links a task to a previously declared group id.
- `label:` changes the heading shown in the rubric.
- `subtask` affects both layout and automatic expectation context.
- Call `reset-assessment-state()` before starting a second independent assessment in the same Typst document.

### Expectations and point summaries

| Function | Purpose |
| --- | --- |
| `expectation(task: auto, part: auto, group: auto, points: 0, label: none, id: none, bonus: false, description)` | Add a rubric row for a regular task. |
| `alternative-expectation(group: none, task: none)` | Add a zero-point row for an alternative correct solution. |
| `elective-expectation(group: auto, task: auto, part: auto, points: 0, label: none, id: none, bonus: false, description)` | Add a rubric row for an elective task. |
| `elective-alternative-expectation(group: none, task: none)` | Add an alternative-solution row for elective tasks. |
| `additional-expectation(points: 0, label: none, id: none, bonus: false, description)` | Add a rubric row outside any task. |
| `solution(task: auto, part: auto, group: auto, body)` | Record a model solution for the current task or subtask; renders nothing in place. |
| `show-points(group: none, task: none, part: none)` | Show a point summary for matching regular expectations. |
| `elective-show-points(group: none, task: none, part: none)` | Show a point summary for matching elective expectations. |

Notes:

- `task: auto`, `part: auto`, and `group: auto` mean "inherit from the current context".
- You can still pass `task:`, `part:`, or `group:` explicitly when defining expectations outside a task body.
- `label:` adds an optional rubric category column value such as `AFB I`, `AFB II`, or `AFB III`.
- `id:` gives an expectation a stable identifier for tools such as classi. It is not rendered. When you edit an exam after points were entered, expectations with an `id` keep their points even if their text or position changes.
- `show-points` and `elective-show-points` sum the matching top-level parts and display them inline, such as `(2 + 3 pts.)`.

### Rendering

| Function | Purpose |
| --- | --- |
| `show-rubric(student-name: none, scores: none, mode: "points", split-parts: false)` | Render the collected rubric tables and totals; `split-parts` is a bool or an array of task-group ids. |
| `show-grade-table(grading-system: "grades", scale: none, orientation: "vertical")` | Render a grade distribution table from the current maximum score; `orientation: "horizontal"` sets it in two rows — for `"points"` one row of grade points (15 … 0) and one of thresholds, as on the NRW marking sheets. |
| `show-final-grade-signature(student-name: none, grade: none)` | Render a final grade field and signature line. |
| `show-solution(title: auto, intro: none)` | Render all recorded solutions; `title: auto` is the localized "Model solution" ("Modelllösung"), `none` omits it. |

Notes:

- Call the rendering functions after defining all tasks and expectations.
- `show-rubric(mode: "points")` keeps the current points-based layout.
- `show-rubric(mode: "label")` shows only the expectation label column and hides points, score, and sum rows.
- `show-rubric(mode: "all")` shows both `AFB` and points columns.
- `show-rubric(split-parts: true)` gives every subtask its own table, as on the marking
  sheet of the NRW Abitur: the expectations of a subtask are numbered from 1, each table
  ends with "Total Part a)" ("Summe Teilaufgabe a)"), and the task's total follows the
  last subtask. A task without subtasks keeps its single table.
- `show-rubric(split-parts: ("B",))` splits only the tasks of the listed task groups, e.g.
  Prüfungsteil B, and keeps one table per task elsewhere.
- `grading-system: "grades"` uses `standard-grade-scale`.
- `grading-system: "points"` uses `standard-grade-points-scale`.
- Pass `scale:` to override the default thresholds.

### Data loading and batch generation

| Function | Purpose |
| --- | --- |
| `load-students(csv-file)` | Load a tab-separated student list. |
| `generate-rubrics-from-state(csv-file, grading-system: "grades", scale: none, scores-file: none)` | Generate rubric pages for all students from the assessment data already collected in the current document. |
| `generate-with-all-rubrics(csv-file, assessment-content, grading-system: "grades", scale: none, scores-file: none)` | Reset the collected assessment state, render the assessment content once, then generate rubric pages for all students. |

`generate-with-all-rubrics` expects:

1. a tab-separated student file,
2. Typst content that defines the assessment,
3. optionally, a JSON file with per-student scores and grades.

Pass the files as bytes read by **your** document. A plain path string is resolved relative to
the assessio package, not to your project, and is not found once assessio is installed from
Typst Universe:

```typst
#import "@preview/assessio:0.1.0": generate-with-all-rubrics

#generate-with-all-rubrics(
  read("students.tsv", encoding: none),
  { include "exam.typ" },
  scores-file: read("scores.json", encoding: none),
)
```

If you already rendered or included the assessment content elsewhere in the same document and only want the student-specific rubric pages, use `generate-rubrics-from-state(...)` instead.

### Built-in grade scales

| Value | Purpose |
| --- | --- |
| `standard-grade-scale` | Default percentage thresholds for named grades. |
| `standard-grade-points-scale` | Default percentage thresholds for grade-point style output. |
| `german-grade-scale` | German percentage thresholds for named grades. |
| `german-grade-points-scale` | German percentage thresholds for grade-point style output. |

Both scales are tuples of entries shaped like:

```typst
(grade: "good", min: 73)
```

The `min` value is interpreted as a percentage of the computed maximum score.
Point cutoffs are rounded to the nearest whole point, with halves rounded up:
92% of 37 points is 34.04, so the cutoff is 34; 50% gives 18.5, rounded to 19.
The ODS grading sheet uses the same rounded point cutoffs as the PDF grade table.

If you call `#set-language(lang: "de")` and do not pass `scale:`, `assessio` automatically uses the German built-in scale that matches the selected `grading-system`.

### Custom grading systems

To use a custom grading system, define your own scale as a tuple of `(grade: ..., min: ...)` entries and pass it to `show-grade-table(..., scale: ...)` or `generate-with-all-rubrics(..., scale: ...)`.

For point-based systems, set `grading-system: "points"` so the grade table is rendered in the point-style layout.

Example: NRW Abitur grading system

```typst
#let grading-system = "points"
#let grade-scale = (
  (grade: "15 (sehr gut +)", min: 95),
  (grade: "14 (sehr gut)", min: 90),
  (grade: "13 (sehr gut -)", min: 85),
  (grade: "12 (gut +)", min: 80),
  (grade: "11 (gut)", min: 75),
  (grade: "10 (gut -)", min: 70),
  (grade: "9 (befriedigend +)", min: 65),
  (grade: "8 (befriedigend)", min: 60),
  (grade: "7 (befriedigend -)", min: 55),
  (grade: "6 (ausreichend +)", min: 50),
  (grade: "5 (ausreichend)", min: 45),
  (grade: "4 (ausreichend -)", min: 40),
  (grade: "3 (mangelhaft +)", min: 33),
  (grade: "2 (mangelhaft)", min: 27),
  (grade: "1 (mangelhaft -)", min: 20),
  (grade: "0 (ungenügend)", min: 0),
)

#show-grade-table(grading-system: grading-system, scale: grade-scale)
```

The same `grading-system` and `scale` values can also be passed to `generate-with-all-rubrics(...)` when you generate per-student documents.

## Score dictionaries

`show-rubric` accepts a `scores` dictionary. The library looks up score values by key.

Scores are entered per expectation. The key is the task, the part (if any), a dot,
and the expectation's running number `idx` (counted separately for regular and
elective expectations, in document order). `<assessio-manifest>` lists every key.

### Regular task keys

Regular expectations use:

- `"1.1"` for the first expectation, in task `1` without parts,
- `"2a.3"` for the third expectation, in subtask `a` of task `2`,
- `"2a.i.4"` for an expectation in nested part `a.i` of task `2`.

### Elective task keys

Elective expectations use:

- `"elective_3.1"` for the first elective expectation, in elective task `3`,
- `"elective_4a.2"` for one in part `a` of elective task `4`.

Elective group totals use:

- `"elective_group_G"` for elective group `G`.

If an `elective_group_*` score is present, `assessio` uses it directly for the elective-group summary row and grand total. If it is missing, `assessio` derives the counted elective total from the entered `elective_*` row scores.

### Additional expectation key

Additional expectations use:

- `"additional.1"`, `"additional.2"`, … per additional expectation (`idx`), or
- `"additional"` for one combined value (shown on every additional row).

### Example score dictionary

```typst
#let scores = (
  "1.1": 1,
  "1.2": 1,
  "2a.3": 1,
  "2b.5": 0.5,
  "elective_3.1": 2,
  "additional.1": 1,
)

#show-rubric(scores: scores)
```

## Student file format

`load-students` expects a tab-separated file with a header row and at least these columns:

```text
last_name<TAB>first_name<TAB>class
Miller<TAB>Ava<TAB>10A
Nguyen<TAB>Noah<TAB>10A
```

Only `last_name` and `first_name` are required. A third column is read as `class` when present.

## Score file format for batch generation

`generate-with-all-rubrics(..., scores-file: read("scores.json", encoding: none))` expects a JSON object keyed by `"Last name, First name"`.

Example:

```json
{
  "Miller, Ava": {
    "1": 2,
    "2a": 2,
    "2b": 1,
    "elective_group_G": 2,
    "additional": 1,
    "grade": "good"
  },
  "Nguyen, Noah": {
    "1": 1,
    "2a": 2,
    "2b": 2,
    "elective_group_G": 2,
    "additional": 1,
    "grade": "very good"
  }
}
```

## Typical workflow

1. Define task groups and elective groups.
2. Write the assessment with `task`, `elective-task`, and `subtask`.
3. Add expectations and point summaries.
4. Render `show-rubric()` and `show-grade-table()` for a blank master version, or call `generate-with-all-rubrics(...)` for per-student output.

## Tool integration

Tools such as [classi](https://github.com/openpatch/classi) read an assessment and
render rubrics through the `typst` CLI. This replaces the former helper CLI.
The [tool integration guide](docs/tool-integration.md) describes the exchange
step by step for your own tool, with classi as the reference implementation.

### Manifest

Every `task`/`elective-task` (and `show-rubric`) emits an `<assessio-manifest>`
metadata element describing the whole assessment, independent of how the document
imports assessio:

```sh
typst eval --root . --in exam.typ 'query(<assessio-manifest>).first().value'
```

It contains `format` (currently `1`), `lang`, `expectations` (with `kind`
`regular`/`elective`/`alternative`, `task`, `part`, `group`, score `key`, `points`,
plain-text `description`, `label`, `id`), `additional`, `task_groups`,
`elective_groups` (with `counted_tasks`), `task_titles`, `elective_task_titles`, and
`grading` – the grading system and scale actually used by `show-grade-table` (or
`assessio-export`), falling back to the built-in scale for the document language.

### Rendering rubrics from a tool

| Function | Purpose |
| --- | --- |
| `render-blank-rubric(grading-system: auto, scale: auto, mode: "points", split-parts: false)` | Unfilled rubric followed by the grade table. |
| `render-student-rubrics(students, grading-system: auto, scale: auto, mode: "points", split-parts: false, duplex: false)` | One filled rubric per student: `(name: str, scores: dictionary, grade: str or none)`. |

Use `duplex: true` to append a blank page to each odd-length rubric longer
than one page, including the last. Print single-page rubrics single-sided.
For classi exams that re-export assessio through a template, add
`#let render-student-rubrics = render-student-rubrics.with(duplex: true)`
to the exam to enable this for the combined PDF.

Both start on a new page and mark it with `<assessio-rubric-start>`. A tool writes
a small wrapper next to the exam, includes the exam with rendering suppressed, and
drops the exam pages:

```typst
#import "@preview/assessio:0.1.0": set-assessio-render-suppressed, render-student-rubrics
#let data = json(bytes(sys.inputs.at("assessio-data")))
#set text(lang: data.lang)
#set-assessio-render-suppressed()
#include "exam.typ"
#render-student-rubrics(data.students, grading-system: data.grading_system, scale: data.scale)
```

```sh
start=$(typst eval --in wrapper.typ --input assessio-data="$json" 'query(<assessio-rubric-start>).first().value')
typst compile --pages "$start-" --input assessio-data="$json" wrapper.typ rubrics.pdf
```

## Optional helper CLI (deprecated)

The helper CLI is superseded by the tool integration above and will be removed.


For convenience, the repository contains `extra/assessio`, an optional desktop-and-CLI helper for `assessio` documents.

It can:

- open a desktop GUI for the common grading workflows,
- generate an ODS grading sheet from a Typst file,
- read that ODS file back,
- compile a single PDF with all student-specific rubrics.

Typical usage:

```sh
python3 -m pip install -r extra/requirements-cli.txt
python3 extra/assessio
python3 extra/assessio generate examples/basic.typ examples/students.tsv
python3 extra/assessio apply examples/basic.typ examples/basic_grading.ods
```

To build a standalone single-file executable:

```sh
bash extra/build-assessio
extra/dist/assessio
extra/dist/assessio generate examples/basic.typ examples/students.tsv
extra/dist/assessio apply examples/basic.typ examples/basic_grading.ods
```

When started without arguments, the helper opens the GUI by default. The `generate` and `apply` subcommands still work from the terminal, and you can also open the GUI explicitly with `python3 extra/assessio gui`.

The Python script expects:

- `typst`,
- Python 3,
- the pinned runtime dependencies from `extra/requirements-cli.txt`,
- a graphical environment for the default GUI mode,
- optionally `fzf` when you want interactive file selection in the terminal commands.

The binary build additionally expects `python3 -m venv` support and installs the pinned build dependencies from `extra/requirements-cli-build.txt` into a temporary virtual environment before packaging the executable with PyInstaller.

GitHub Actions builds and tests standalone binaries on every push and pull request, and the release workflow uploads `assessio-linux-x86_64`, `assessio-macos-*`, and `assessio-windows-x86_64.exe` plus matching checksums to published GitHub Releases.

When a GitHub release is published, the release workflow also updates the preview import version in `README.md`, bumps `typst.toml`, and prepends the release notes to `CHANGELOG.md`.

Both the Python script and the built binary resolve the Typst project root from the selected document, so you can run them from outside the project directory. In headless environments, call the `generate` or `apply` subcommands directly instead of relying on the default GUI launch.

The helper is a convenience layer around `lib.typ`. You can use the Typst library on its own without this CLI.

## Included example

See `examples/basic.typ` for a working document that demonstrates:

- regular tasks,
- nested subtasks,
- elective groups,
- additional expectations,
- rubric rendering,
- grade table rendering.
