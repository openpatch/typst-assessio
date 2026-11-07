#import "@preview/tidy:0.4.3"

#import "./lib.typ" as assessio

#let core-module = tidy.parse-module(
  read("lib.typ"),
  scope: (assessio: assessio, ..dictionary(assessio)),
)
#let i18n-module = tidy.parse-module(
  read("i18n.typ"),
  scope: (assessio: assessio, ..dictionary(assessio)),
)
#let grades-module = tidy.parse-module(
  read("grades.typ"),
  scope: (assessio: assessio, ..dictionary(assessio)),
)

#let show-only(module, name) = {
  module.functions = module.functions.filter(f => f.name == name)
  module.variables = module.variables.filter(v => v.name == name)
  tidy.show-module(
    module,
    show-module-name: false,
    show-outline: false,
    enable-cross-references: false,
  )
}

#set document(
  title: "assessio manual",
  author: "Mike Barkmin",
)

#set page(margin: 1.5cm, numbering: "1")
#set text(lang: "en")

#show link: set text(blue)

#{
  show heading: none
  columns(2, outline(indent: auto, depth: 3))
  pagebreak(weak: true)
}

= assessio

`assessio` is a Typst library for building assessments with reusable task definitions, rubric tables, grade tables, and per-student output.

The repository also includes an optional helper app in `extra/assessio`. It can generate an ODS grading sheet and compile per-student rubric PDFs.

= Usage

```typ
#import "@preview/assessio:0.1.0": *

#task-group("A", label: "Algebra")
#elective-group("G", label: "Geometry choices", counted-tasks: 1)

#task(1, group: "A")[
  Solve the equation.
  #show-points(group: "A", task: 1)

  #expectation(points: 1, [Uses a valid method.])
  #expectation(points: 1, [Gives the correct result.])
]

#task(2)[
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

= Core concepts

== Localization

`assessio` defaults to English, but it also supports built-in German text and custom language maps.

Use `set-language(...)` near the top of your document before defining tasks and rendering output:

```typ
#set-language(lang: "de")
```

The active text language changes the generated text used by:

- `task` and `elective-task`
- `show-rubric`
- `show-grade-table`
- `show-final-grade-signature`
- `generate-with-all-rubrics`

Custom labels can be added or overridden with `set-i18n-map(...)`. To clear overrides, call `reset-i18n-map()`.

The built-in translation dictionary is exported as `assessio-i18n-map`.

== Tasks and expectations

`task` and `elective-task` establish context for nested expectations. Inside a task, `expectation(...)` automatically inherits the current task number and active subtask path. Inside an elective task, `elective-expectation(...)` does the same.

`subtask` creates nested part identifiers using dot notation. For example:

- subtask `"a"` inside task `2` becomes part `a`
- nested subtask `"i"` inside `a` becomes part `a.i`

These part identifiers are used in rubric rows and score keys.

== Rendering

`show-rubric()` renders the collected rubric tables and totals.

`show-grade-table()` renders the grade distribution table from the current maximum score.
Percentage cutoffs are rounded to the nearest whole point, with halves rounded up.
For example, 92% of 37 points gives a cutoff of 34, while 50% gives 19.
The ODS grading sheet uses the same rounded point cutoffs.

With `orientation: "horizontal"` (grading system `"grades"` only) the table is
transposed: the grades form one row, the point cutoffs the row below. This uses
the page width instead of its height and leaves room to place the table beside
`show-final-grade-signature()` or below a rubric on the same page.
The default `orientation: "vertical"` keeps the previous layout.

`show-final-grade-signature()` renders a final grade field and signature line.

`show-rubric(mode: "points")` keeps the standard points layout. `mode: "label"` shows only the rubric labels. `mode: "all"` shows both AFB and points columns.

== Data loading and batch generation

`load-students(csv-file)` reads a tab-separated student list.

`generate-rubrics-from-state(csv-file, grading-system: "grades", scale: none, scores-file: none)` generates rubric pages for all students from the assessment data already collected in the current document.

`generate-with-all-rubrics(csv-file, assessment-content, grading-system: "grades", scale: none, scores-file: none)` resets the assessment state, renders the assessment content once, and then generates student-specific rubric pages.

== Built-in grade scales

`standard-grade-scale`, `standard-grade-points-scale`, `german-grade-scale`, and `german-grade-points-scale` provide the default thresholds used by the grade table.

Pass a custom `scale:` to override the defaults.

== Score dictionaries

`show-rubric` accepts a `scores` dictionary. Regular tasks use keys like `"1"`, `"2a"`, and `"2a.i"`. Elective tasks use keys like `"elective_3"` and `"elective_group_G"`. Additional expectations use `"additional"`.

= API reference

== Structure and task definition

#show-only(core-module, "reset-assessment-state")
#show-only(core-module, "task-group")
#show-only(core-module, "elective-group")
#show-only(core-module, "task")
#show-only(core-module, "elective-task")
#show-only(core-module, "subtask")

== Expectations and point summaries

#show-only(core-module, "expectation")
#show-only(core-module, "alternative-expectation")
#show-only(core-module, "elective-expectation")
#show-only(core-module, "elective-alternative-expectation")
#show-only(core-module, "additional-expectation")
#show-only(core-module, "show-points")
#show-only(core-module, "elective-show-points")

== Rendering

#show-only(core-module, "show-rubric")
#show-only(core-module, "show-final-grade-signature")
#show-only(core-module, "show-grade-table")

== Data loading and batch generation

#show-only(core-module, "load-students")
#show-only(core-module, "generate-rubrics-from-state")
#show-only(core-module, "generate-with-all-rubrics")

== Localization helpers

#show-only(i18n-module, "set-language")
#show-only(i18n-module, "set-i18n-map")
#show-only(i18n-module, "reset-i18n-map")

== Built-in grade scales

#show-only(grades-module, "standard-grade-scale")
#show-only(grades-module, "standard-grade-points-scale")
#show-only(grades-module, "german-grade-scale")
#show-only(grades-module, "german-grade-points-scale")

= Optional helper CLI

For convenience, the repository contains `extra/assessio`, an optional desktop-and-CLI helper for `assessio` documents.

It can:

- open a desktop GUI for the common grading workflows
- generate an ODS grading sheet from a Typst file
- read that ODS file back
- compile a single PDF with all student-specific rubrics

Typical usage:

```sh
python3 -m pip install -r extra/requirements-cli.txt
python3 extra/assessio
python3 extra/assessio generate examples/basic.typ examples/students.tsv
python3 extra/assessio apply examples/basic.typ examples/basic_grading.ods
```
