# Integrating assessio into other tools

This guide is for developers of grade books, correction tools or school apps
that want to work with assessio documents: read an assessment's structure,
collect points per expectation, compute grades the way assessio does, and
render filled rubrics (Erwartungshorizonte) as PDFs.

Everything goes through the `typst` command line. A tool never parses `.typ`
files itself and never needs to know how a document imports assessio.

[classi](https://github.com/openpatch/classi) implements this exchange and
serves as the reference implementation; see [Reference implementation](#reference-implementation-classi).

## Overview

```
exam.typ ──typst eval──► <assessio-manifest> (JSON)
                          │  structure, score keys, grading scale,
                          │  max points and cutoffs as assessio computes them
                          ▼
                   your tool: points per expectation, grades
                          │
                          ▼  JSON on the command line
wrapper.typ ──typst compile --pages N-──► filled rubrics (PDF)
```

1. **Read** the manifest of the document.
2. **Store** the structure; match expectations across edits of the document.
3. **Grade** with the rules below; cross-check against the manifest.
4. **Render** blank or filled rubrics through a small wrapper document.

Requirements: a `typst` binary that has `eval` (or `query`), `sys.inputs` and
`json(bytes(...))`, and assessio with manifest format 1 (this repository).

## 1. Reading the manifest

Every `task(...)`, `elective-task(...)` and `show-rubric(...)` emits a
`<assessio-manifest>` metadata element. All copies are identical, so take
the first:

```sh
typst eval --root <project-root> --in exam.typ \
  'query(<assessio-manifest>).first().value'
```

`--root` must contain everything the document reads (shared templates such as
`../vorlage.typ`, images). On older Typst versions without `eval`, the same
value is available through
`typst query --root <root> exam.typ '<assessio-manifest>' --field value --one`.

The command prints JSON:

```jsonc
{
  "format": 1,                 // reject formats you do not know
  "lang": "de",                // document language (rubric labels)
  "expectations": [            // regular, elective and alternative rows
    {
      "kind": "regular",       // "regular" | "elective" | "alternative"
      "id": "q1-method",       // optional, from expectation(id: ...)
      "task": "1",
      "part": "a",             // null without subtask; nested parts "a.i"
      "group": "A",            // task group (regular) or elective group
      "key": "1a.1",           // score key, see "Score keys"
      "points": 2,
      "description": "Formt x^2 = 4 korrekt um.",   // plain text
      "label": "AFB I",        // optional category column
      "order": 1,              // document order of the task
      "idx": 1                 // running number within its kind
    }
  ],
  "additional": [              // expectations outside any task
    { "id": null, "key": "additional.1", "points": 1,
      "description": "Darstellung", "label": null, "idx": 1 }
  ],
  "task_groups": [ { "id": "A", "label": "Algebra" } ],
  "elective_groups": [ { "id": "W", "label": "Wahlteil", "counted_tasks": 1 } ],
  "task_titles": { "1": "Gleichungen" },
  "elective_task_titles": {},
  "max_points": 10.5,
  "grading": {
    "grading_system": "grades",   // "grades" | "points" (layout of the table)
    "scale": [ { "grade": "sehr gut", "min": 87 } ],
    "cutoffs": [ { "grade": "sehr gut", "points": 9 } ]
  }
}
```

Notes:

- Sort expectations by `order`, then regular before elective, then `idx`, to
  get document order. Additional expectations come last.
- `description` and `label` are plain text. Formulas are flattened
  (`x^2`, `1/2`); show the rendered rubric PDF where formatting matters.
- `grading.scale` is the scale the document actually uses
  (`show-grade-table(scale: ...)` or `assessio-export(...)`), falling back to
  the built-in scale of the document language. `max_points` and
  `grading.cutoffs` are computed by assessio and let you verify your own
  computation.
- Hash the manifest JSON to notice when the document changed since the last
  import.

## 2. Identity of expectations across edits

Teachers edit documents after points were entered. To keep points attached to
the right expectation:

1. If an expectation has an `id` (`#expectation(points: 2, id: "q1-method", ...)`),
   match on it.
2. Otherwise match on kind, task, part and the normalized description
   (lower case, collapsed whitespace). Number duplicates within one exam.
3. Leftovers in the same kind, task and part can be paired in order, but are
   uncertain: let the user decide between "rewritten" and "removed + added".

Show the user what an import changes before applying it: added and removed
expectations, changed points, scores that would be deleted, points above a
lowered maximum, and grades that would change.

## 3. Score keys

A filled rubric looks up points per expectation by key:

| Expectation | Key | Example |
| --- | --- | --- |
| regular | `<task><part>.<idx>` | `"1.1"`, `"2a.3"`, `"2a.i.4"` |
| elective | `elective_<task><part>.<idx>` | `"elective_3.1"` |
| additional | `additional.<idx>` | `"additional.1"` |

Use the `key` from the manifest rather than building keys yourself.
Alternative expectations are 0-point notes; they have keys but never scores.

## 4. Grading rules

To agree with the printed rubric, compute exactly as assessio does:

- **Maximum points:** sum of regular expectations, plus per elective group the
  `counted_tasks` largest task maxima, plus all additional expectations.
  Elective expectations without a group form one group with `counted_tasks: 1`.
- **Student total:** regular points, plus per elective group the
  `counted_tasks` best task totals of the student, plus additional points.
- **Cutoffs:** for each scale entry, `round(max_points * min / 100)`, rounded
  to the nearest whole point with halves up (Typst's `calc.round`). Keep this
  operation order so floating point matches: 92 % of 37 is 34.04 → 34; 50 % of
  37 is 18.5 → 19.
- **Grade:** the first scale entry (in scale order, best first) whose cutoff
  the total reaches.

Compare your maximum and cutoffs with `max_points` and `grading.cutoffs`
from the manifest and warn on a mismatch.

The scale's labels are free text (`"15 (sehr gut +)"`, `"good"`). If your
tool has its own grade labels, let the user map them once and keep the
mapping per exam.

## 5. Rendering rubrics

assessio renders rubrics from a small wrapper document that includes the exam
with assessio's own output suppressed and then calls one of:

| Function | Output |
| --- | --- |
| `render-blank-rubric(grading-system: auto, scale: auto, mode: "points", split-parts: false)` | Unfilled rubric and grade table. |
| `render-student-rubrics(students, grading-system: auto, scale: auto, mode: "points", split-parts: false)` | One filled rubric per student. |

`students` is an array of `(name: str, scores: dictionary, grade: str or none)`;
`scores` maps score keys to points. The printed grade is the one you pass:
your tool stays the authority for grades (overrides included).

Both functions start on a new page and mark it with
`<assessio-rubric-start>` (physical page number). The exam's own pages come
first and are cut off with `--pages`.

### Wrapper document

Write the wrapper **next to the exam**, so the exam's relative imports
resolve, under a name that cannot clash (e.g. `.mytool-render-<random>.typ`),
and delete it afterwards. Import assessio exactly as the exam does (find the
`#import "...assessio..."` or `#import ".../lib.typ"` line).

Documents built on a template often have no assessio import of their own,
e.g. `#import "@local/magistera:0.1.0": *` where the template imports
assessio with `*`. Wildcard imports pass names on, so import the functions
from the exam module itself instead: `#import "exam.typ": set-assessio-render-suppressed, …`.
If that fails with "unresolved import", the template does not pass assessio on.

```typst
#import "@preview/assessio:0.1.0": set-assessio-render-suppressed, render-blank-rubric, render-student-rubrics
#let data = if "assessio-data" in sys.inputs {
  json(bytes(sys.inputs.at("assessio-data")))
} else {
  json(sys.inputs.at("assessio-data-file"))
}
#set text(lang: data.lang)
#set-assessio-render-suppressed()
#include "exam.typ"
#let scale = data.scale.map(level => (grade: level.grade, min: level.min))
#if data.mode == "blank" {
  render-blank-rubric(grading-system: data.grading_system, scale: scale)
} else {
  render-student-rubrics(data.students, grading-system: data.grading_system, scale: scale)
}
```

The exam's `#set text(lang: ...)` does not reach the wrapper, hence the
explicit `lang` from the manifest.

### Data

```json
{
  "mode": "students",
  "lang": "de",
  "grading_system": "grades",
  "scale": [ { "grade": "sehr gut", "min": 87 } ],
  "students": [
    { "name": "Ada Lovelace", "scores": { "1.1": 2, "2a.3": 1.5 }, "grade": "1" }
  ]
}
```

Pass it inline with `--input assessio-data=<json>` so no student data is
written next to the teacher's files. Single arguments are limited (128 KiB on
Linux, about 32 K characters for a whole command line on Windows); for larger
classes write a temporary file next to the wrapper, pass
`--input assessio-data-file=<file name>` and delete it afterwards.

### Commands

```sh
start=$(typst eval --root <root> --in wrapper.typ \
  --input assessio-data="$json" 'query(<assessio-rubric-start>).first().value')
typst compile --root <root> --input assessio-data="$json" \
  --pages "$start-" --no-pdf-tags wrapper.typ rubrics.pdf
```

Use `mode: "blank"` with an empty `students` array for the unfilled rubric.
For one PDF per student, compile once per student.

## Checklist

- [ ] Reject unknown manifest `format` values.
- [ ] Run Typst with an explicit `--root`; surface Typst's error output.
- [ ] Match expectations by `id`, then by text; show a diff before applying.
- [ ] Compute maximum, cutoffs and grades as in section 4; cross-check.
- [ ] Use the manifest's score keys for rendering.
- [ ] Delete the wrapper and any data file, also when Typst fails.
- [ ] Do not render with a manifest that changed since the last import.

## Reference implementation: classi

[classi](https://github.com/openpatch/classi) (Flutter) implements every step
of this guide in `lib/features/exams/`:

| Step | File |
| --- | --- |
| Running `typst` (eval/query fallback, errors, timeouts) | `typst/typst_service.dart` |
| Manifest, wrapper document, rendering, inline/file data | `typst/exam_typst_workflow.dart` |
| Parsing the manifest, match keys | `domain/assessio_manifest.dart` |
| Diff and import plan | `domain/exam_diff.dart` |
| Grading rules | `domain/exam_calculator.dart`, `domain/grade_scheme.dart` |
| Mapping Typst grade labels to the app's grades | `domain/grade_label_mapping.dart` |
| Review screen for imports | `ui/exam_import_screen.dart` |

Its tests pin the parity with assessio: `tool/generate_assessio_fixtures.sh`
exports manifests of this repository's fixtures, and
`test/exam_domain_test.dart` checks maximum points and cutoffs against them;
`test/exam_typst_workflow_test.dart` renders a real document end to end.
In this repository, `tests/test-manifest` exercises the same interface.
