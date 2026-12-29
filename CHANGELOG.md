# Changelog

All notable changes to this project will be documented in this file.

## [Unreleased]

### Fixed

- `show-final-grade-signature`: the lines under „Endnote“ and „Unterschrift“ now sit at
  the same height (the grade field had an extra `v(0.3em)`). With a filled-in grade the
  grade stands on the line.
- The CLI no longer writes temporary files into the installed package directory (which
  does not exist or is read-only for a package from Typst Universe). It writes them next
  to the Typst file, passes them as bytes and removes them afterwards.
- `load-students`, `generate-rubrics-from-state` and `generate-with-all-rubrics` accept
  the files as bytes (`read("students.tsv", encoding: none)`); a path string is resolved
  relative to the package, not to the project.

- Nested subtasks (`subtask(1)` inside `subtask("b")`) no longer need one extra layout
  pass per level: part paths are built with functional state updates. Documents with
  nested subtasks inside a hidden layout (e.g. a separate Modelllösung) converged
  only partially and warned "document did not converge".
- Nested parts are shown as "b) (1)" in `show-solution`, "b (1)" in the rubric and
  "Teilaufgabe b) (1)" in split rubric tables instead of "b.1". Score keys are unchanged.
  The task heading in `show-solution` stays with its first solution instead of ending a
  page alone.

### Added

- `bonus: true` on `expectation`, `elective-expectation` and `additional-expectation`:
  the points are reachable but excluded from every maximum (task totals, grand total,
  grade cutoffs, manifest `max_points`). The rubric shows `+2` and totals like
  `42 (+10)`; `show-points` adds "+2 Bonuspunkte". The manifest marks entries with
  `bonus`. New translation keys `bonus_suffix`, `bonus_suffix_singular`.

- `<assessio-manifest>` metadata: a single machine-readable description of the
  assessment (expectations with score keys and plain-text descriptions, groups,
  elective groups, titles, and the grading system/scale in use), emitted by every
  task. Tools no longer need to know how the document imports assessio.
- Optional `id:` on `expectation`, `elective-expectation` and `additional-expectation`
  as a stable identifier for tools.
- `docs/tool-integration.md`: a guide for tools that read assessments, grade
  them and render rubrics, with classi as the reference implementation.
- Additional expectations accept per-row scores `"additional.<idx>"`. The combined
  `"additional"` key still works.
- `render-blank-rubric` and `render-student-rubrics` render rubrics from a tool's
  wrapper document and mark the first rubric page with `<assessio-rubric-start>`.
- `task` and `elective-task` accept an optional `title:`. It is shown after the task
  number in the heading and in the rubric, e.g. "Aufgabe 3: Addieren und Subtrahieren".
  Without a title, output is unchanged.
- `show-rubric(split-parts: true)` renders one table per subtask with numbered
  expectations and a total per subtask, followed by the task's total — the layout of
  the NRW Abitur marking sheet. New translation key `part_label`.
- `show-grade-table(orientation: "horizontal")` transposes the grade distribution
  table for grading system `"grades"`: the grades form one row, the point cutoffs the
  row below. Default `orientation: "vertical"` keeps the previous layout.

### Fixed

- `<assessio-grade-scale>` and `<assessio-grade-config>` exported the built-in default
  scale even when `show-grade-table(scale: ...)` used a custom one. They now export the
  scale actually used.
- The heading of an elective group printed `if resolved-mode != "label" { … }` as text
  instead of the counted-tasks note.

- Rubric tables longer than a page now break across pages instead of running into the
  footer. The task label stays with its table, the header row repeats, and a single
  expectation is never split.
- In the rubric, a subtask's letter is shown only on its first expectation instead of
  on every row.

### Deprecated

- The helper CLI in `extra/` is superseded by the tool integration (manifest and
  rubric rendering functions) and will be removed.

### Changed

- German rubric headings of tasks inside a `task-group` now read "Aufgabe 1" /
  "Summe Aufgabe 1" like the task sheet, instead of "Teilaufgabe 1". "Teilaufgabe"
  stays reserved for subtasks ("Teilaufgabe a)"). Override `grouped_task_label`
  with `set-i18n-map` to restore the old wording.
- Grade cutoffs in PDF tables and ODS grading formulas now round to the nearest
  whole point, with halves rounded up, instead of requiring the exact percentage.
  For example, a 92% cutoff out of 37 points is now 34 instead of 35.
- The rubric uses the document's text size throughout instead of fixed sizes
  (14/11/10 pt), so it matches the rest of the exam. Only the four grade tables of the
  points-based distribution stay at 9 pt, which is what lets them fit side by side;
  justification is off inside them, so grade names no longer stretch.
- `show-points` uses the singular form for exactly one point ("(1 Punkt)" instead of
  "(1 Punkte)", "(1 pt.)" in English). New translation key `points_suffix_singular`.
