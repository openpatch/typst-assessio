// lib.typ - Multilingual assessment helpers for tasks, rubrics, and grading

#import "i18n.typ": *
#import "grades.typ": *

// -- States -------------------------------------------------------------------

#let expectations-state = state("expectations", ())
#let additional-expectations-state = state("additional-expectations", ())
#let expectations-export = state("expectations-export", ())

// Groups for regular tasks
#let task-groups-state = state("task-groups", ())

// Elective tasks
#let elective-groups-state = state("elective-groups", ())
#let elective-expectations-state = state("elective-expectations", ())

// Global counter for document order (advanced by task/elective-task)
#let _doc-order = state("_doc-order", 0)

// Context states for automatic inheritance in expectation()
#let _current-task = state("_current-task", none)
#let _current-part = state("_current-part", none)
#let _current-group = state("_current-group", none)
#let _elective-current-group = state("_elective-current-group", none)
#let _elective-current-task = state("_elective-current-task", none)
#let _elective-current-part = state("_elective-current-part", none)
#let _assessio-render-suppressed = state("_assessio-render-suppressed", false)

#let reset-assessment-state() = {
  expectations-state.update(_ => ())
  additional-expectations-state.update(_ => ())
  expectations-export.update(_ => ())
  task-groups-state.update(_ => ())
  elective-groups-state.update(_ => ())
  elective-expectations-state.update(_ => ())
  _doc-order.update(_ => 0)
  _current-task.update(_ => none)
  _current-part.update(_ => none)
  _current-group.update(_ => none)
  _elective-current-group.update(_ => none)
  _elective-current-task.update(_ => none)
  _elective-current-part.update(_ => none)
  _assessio-render-suppressed.update(_ => false)
}

#let set-assessio-render-suppressed(suppressed: true) = {
  _assessio-render-suppressed.update(_ => suppressed)
}
// -- Define groups ------------------------------------------------------------

#let task-group(id, label: none) = context {
  let labels = resolve-assessio-labels(text.lang, text.region, custom-map: _assessio-custom-i18n-map.get())
  task-groups-state.update(old => {
    old.push((
      id: str(id),
      label: if label != none { label } else { (labels.task_group)(id) },
    ))
    old
  })
}

#let elective-group(id, label: none, counted-tasks: 1) = context {
  let labels = resolve-assessio-labels(text.lang, text.region, custom-map: _assessio-custom-i18n-map.get())
  elective-groups-state.update(old => {
    old.push((
      id: str(id),
      label: if label != none { label } else { (labels.elective_group)(id) },
      counted_tasks: counted-tasks,
    ))
    old
  })
}

// -- Internal helpers ---------------------------------------------------------

#let _expectation-impl(st, export-st, group, task, part, points, label, description) = {
  let order = _doc-order.get()
  st.update(old => {
    old.push((
      task: task,
      part: part,
      group: group,
      description: description,
      points: points,
      label: label,
      idx: old.len() + 1,
      order: order,
    ))
    old
  })
  export-st.update(old => {
    old.push((
      task: task,
      part: part,
      group: group,
      points: points,
      label: label,
      idx: old.len() + 1,
      order: order,
    ))
    old
  })
}

#let _alternative-expectation-impl(st, export-st, group, task) = context {
  let labels = resolve-assessio-labels(text.lang, text.region, custom-map: _assessio-custom-i18n-map.get())
  let expectations = st.final()
  let matching = expectations.filter(e => (
    (group == none or e.group == str(group)) and (task == none or str(e.task) == str(task))
  ))
  let points = if matching.len() > 0 { matching.map(e => e.points).sum() } else { 0 }
  let g = if group != none { str(group) } else { none }
  _expectation-impl(st, export-st, g, task, none, 0, none, (labels.alternative_expectation)(points))
}

#let _show-points-impl(st, group, task, part) = context {
  let labels = resolve-assessio-labels(text.lang, text.region, custom-map: _assessio-custom-i18n-map.get())
  let expectations = st.final()

  let filtered = expectations.filter(e => (
    e.points != 0
      and (group == none or e.group == str(group))
      and (task == none or str(e.task) == str(task))
      and (
        part == none
          or (
            e.part != none
              and (
                str(e.part) == str(part) or str(e.part).starts-with(str(part) + ".")
              )
          )
      )
  ))

  if filtered.len() == 0 {
    return
  }

  let groups = (:)

  for e in filtered {
    let p = if e.part != none { str(e.part) } else { "" }

    let top = if p.contains(".") {
      p.split(".").at(0)
    } else {
      p
    }

    if top in groups {
      groups.at(top).push(e.points)
    } else {
      groups.insert(top, (e.points,))
    }
  }

  let parts = groups.values().map(arr => str(arr.sum()))

  align(right)[(#parts.join(" + ") #labels.points_suffix)]
}

#let _task-impl(
  st,
  current-task,
  current-part,
  current-group,
  task-label,
  number,
  group,
  body,
) = {
  _doc-order.update(n => n + 1)
  current-task.update(_ => number)
  current-part.update(_ => none)
  current-group.update(_ => if group != none { str(group) } else { none })

  context {
    block(width: 100%, inset: 0pt, [
      #text(weight: "bold", size: 12pt)[#task-label #number]
      #v(0.5em)
      #body
    ])
  }

  current-task.update(_ => none)
  current-part.update(_ => none)
  current-group.update(_ => none)
}

// -- Expectations -------------------------------------------------------------

#let expectation(task: auto, part: auto, group: auto, points: 0, label: none, description) = context {
  let t = if task != auto { task } else { _current-task.get() }
  let p = if part != auto { part } else { _current-part.get() }
  let g = if group != auto { if group != none { str(group) } else { none } } else { _current-group.get() }
  _expectation-impl(expectations-state, expectations-export, g, t, p, points, label, description)
}

#let alternative-expectation(group: none, task: none) = {
  _alternative-expectation-impl(expectations-state, expectations-export, group, task)
}

#let elective-expectation(group: auto, task: auto, part: auto, points: 0, label: none, description) = context {
  let g = if group != auto { if group != none { str(group) } else { none } } else { _elective-current-group.get() }
  let t = if task != auto { task } else { _elective-current-task.get() }
  let p = if part != auto { part } else { _elective-current-part.get() }
  _expectation-impl(elective-expectations-state, expectations-export, g, t, p, points, label, description)
}

#let elective-alternative-expectation(group: none, task: none) = {
  _alternative-expectation-impl(elective-expectations-state, expectations-export, group, task)
}

#let additional-expectation(points: 0, label: none, description) = {
  additional-expectations-state.update(old => {
    old.push((description: description, points: points, label: label, idx: old.len() + 1))
    old
  })
}

// -- Show points --------------------------------------------------------------

#let show-points(group: none, task: none, part: none) = {
  _show-points-impl(expectations-state, group, task, part)
}

#let elective-show-points(group: none, task: none, part: none) = {
  _show-points-impl(elective-expectations-state, group, task, part)
}

// -- Tasks --------------------------------------------------------------------

#let task(number, group: none, body) = context {
  let labels = resolve-assessio-labels(text.lang, text.region, custom-map: _assessio-custom-i18n-map.get())
  _task-impl(
    expectations-state,
    _current-task,
    _current-part,
    _current-group,
    labels.task_heading,
    number,
    group,
    body,
  )
}

#let elective-task(number, group: none, body) = context {
  let labels = resolve-assessio-labels(text.lang, text.region, custom-map: _assessio-custom-i18n-map.get())
  _task-impl(
    elective-expectations-state,
    _elective-current-task,
    _elective-current-part,
    _elective-current-group,
    labels.elective_task_heading,
    number,
    group,
    body,
  )
}

#let subtask(letter, body) = context {
  let parent-part = _current-part.get()
  let elective-parent-part = _elective-current-part.get()

  let composed-part = if parent-part != none { parent-part + "." + str(letter) } else { str(letter) }
  let elective-composed-part = if elective-parent-part != none {
    elective-parent-part + "." + str(letter)
  } else {
    str(letter)
  }

  _current-part.update(_ => composed-part)
  _elective-current-part.update(_ => elective-composed-part)

  let is-nested = parent-part != none
  grid(
    columns: (auto, 1fr),
    column-gutter: 0.5em,
    row-gutter: 0pt,
    if is-nested { h(1.5em) } else { [] }, [],
    if is-nested { h(1.5em) } else { [] },
    grid(
      columns: (auto, 1fr),
      column-gutter: 0.5em,
      text(weight: "bold")[(#letter)], body,
    ),
  )

  _current-part.update(_ => parent-part)
  _elective-current-part.update(_ => elective-parent-part)
}

// -- Helper: single task table ------------------------------------------------

#let _resolve-rubric-mode(mode) = {
  if mode == "points" or mode == "all" or mode == "label" {
    mode
  } else {
    panic("show-rubric mode must be one of \"points\", \"all\", or \"label\".")
  }
}

#let _rubric-label-cell(value) = if value != none { value } else { [] }

#let _task-table(label, items, scores, score-key-fn, mode: "points") = context {
  let labels = resolve-assessio-labels(text.lang, text.region, custom-map: _assessio-custom-i18n-map.get())
  let resolved-mode = _resolve-rubric-mode(mode)
  let task-points = if items.len() > 0 { items.map(e => e.points).sum() } else { 0 }
  let score-sum-content = {
    if scores != none {
      let s = 0
      for e in items {
        let k = score-key-fn(e)
        if k in scores {
          let val = scores.at(k)
          if val != "" and val != none { s = s + float(val) }
        }
      }
      [*#s*]
    } else { [] }
  }
  block(width: 100%, inset: (top: 0.5em, bottom: 0.5em), breakable: false, [
    #text(weight: "bold", size: 11pt)[#label]
    #table(
      columns: if resolved-mode == "all" {
        (auto, 1fr, 3em, 3em, 3em)
      } else if resolved-mode == "label" {
        (auto, 1fr, 3em)
      } else {
        (auto, 1fr, 3em, 3em)
      },
      align: if resolved-mode == "all" {
        (center, left, center, center, center)
      } else if resolved-mode == "label" {
        (center, left, center)
      } else {
        (center, left, center, center)
      },
      stroke: 0.5pt,
      inset: 8pt,
      ..if resolved-mode == "all" {
        ([], [*#labels.criterion_header*], [*#labels.label_header*], [*#labels.points_header*], [*#labels.score_header*])
      } else if resolved-mode == "label" {
        ([], [*#labels.criterion_header*], [*#labels.label_header*])
      } else {
        ([], [*#labels.criterion_header*], [*#labels.points_header*], [*#labels.score_header*])
      },
      ..items
        .map(e => {
          let k = score-key-fn(e)
          let sv = if scores != none and k in scores { str(scores.at(k)) } else { "" }
          if e.part != none {
            if resolved-mode == "all" {
              (e.part, e.description, _rubric-label-cell(e.label), if e.points != 0 { str(e.points) } else { "" }, sv)
            } else if resolved-mode == "label" {
              (e.part, e.description, _rubric-label-cell(e.label))
            } else {
              (e.part, e.description, if e.points != 0 { str(e.points) } else { "" }, sv)
            }
          } else {
            if resolved-mode == "all" {
              (
                table.cell(colspan: 2, align: left)[#e.description],
                _rubric-label-cell(e.label),
                if e.points != 0 { str(e.points) } else { "" },
                sv,
              )
            } else if resolved-mode == "label" {
              (
                table.cell(colspan: 2, align: left)[#e.description],
                _rubric-label-cell(e.label),
              )
            } else {
              (table.cell(colspan: 2, align: left)[#e.description], if e.points != 0 { str(e.points) } else { "" }, sv)
            }
          }
        })
        .flatten(),
      ..if resolved-mode == "all" {
        (
          table.cell(colspan: 3, align: left)[*#(labels.total_label)(label)*],
          [*#task-points*],
          score-sum-content,
        )
      } else if resolved-mode == "points" {
        (
          table.cell(colspan: 2, align: left)[*#(labels.total_label)(label)*],
          [*#task-points*],
          score-sum-content,
        )
      } else {
        ()
      },
    )
  ])
}

#let _query-score-entries() = {
  let grouped = (:)
  let ordered-keys = ()

  for e in expectations-state.get() {
    let key = if e.part != none { str(e.task) + str(e.part) } else { str(e.task) }
    if not (key in grouped) {
      ordered-keys.push(key)
      grouped.insert(key, 0)
    }
    grouped.insert(key, grouped.at(key) + e.points)
  }

  for e in elective-expectations-state.get() {
    let key = "elective_" + str(e.task) + if e.part != none { str(e.part) } else { "" }
    if not (key in grouped) {
      ordered-keys.push(key)
      grouped.insert(key, 0)
    }
    grouped.insert(key, grouped.at(key) + e.points)
  }

  let additional = additional-expectations-state.get()
  let additional-total = if additional.len() > 0 { additional.map(e => e.points).sum() } else { 0 }
  if additional-total != 0 {
    if not ("additional" in grouped) {
      ordered-keys.push("additional")
      grouped.insert("additional", 0)
    }
    grouped.insert("additional", grouped.at("additional") + additional-total)
  }

  ordered-keys.map(key => (
    key: key,
    points: grouped.at(key),
  ))
}

#let _elective-group-score(scores, group-id, group-expectations, counted-tasks) = {
  let group-score-key = "elective_group_" + if group-id != none { group-id } else { "none" }

  if scores == none {
    none
  } else if group-score-key in scores {
    let val = scores.at(group-score-key)
    if val != "" and val != none { float(val) } else { none }
  } else {
    let task-scores = ()
    let tasks-in-group = group-expectations.map(e => str(e.task)).dedup()

    for task-number in tasks-in-group {
      let task-score = 0
      let has-score = false

      for e in group-expectations.filter(e => str(e.task) == task-number) {
        let key = "elective_" + str(e.task) + if e.part != none { str(e.part) } else { "" }
        if key in scores {
          let val = scores.at(key)
          if val != "" and val != none {
            task-score = task-score + float(val)
            has-score = true
          }
        }
      }

      if has-score {
        task-scores.push(task-score)
      }
    }

    if task-scores.len() > 0 {
      let sorted-scores = task-scores.sorted().rev()
      if sorted-scores.len() >= counted-tasks {
        sorted-scores.slice(0, counted-tasks).sum()
      } else {
        sorted-scores.sum()
      }
    } else {
      none
    }
  }
}

// -- Helper: resolve grade scale ------------------------------------------------

#let _resolved-grade-scale(grading-system, scale, lang: none) = {
  let resolved-lang = if lang != none { lang } else { "en" }
  if scale != none {
    scale
  } else if grading-system == "points" {
    if resolved-lang == "de" { german-grade-points-scale } else { standard-grade-points-scale }
  } else {
    if resolved-lang == "de" { german-grade-scale } else { standard-grade-scale }
  }
}

// -- Rubric -------------------------------------------------------------------

#let show-rubric(student-name: none, scores: none, mode: "points") = context {
  if _assessio-render-suppressed.get() {
    return
  }

  let resolved-mode = _resolve-rubric-mode(mode)
  let labels = resolve-assessio-labels(text.lang, text.region, custom-map: _assessio-custom-i18n-map.get())
  let expectations = expectations-state.get()
  let elective-expectations = elective-expectations-state.get()
  let task-groups = task-groups-state.get()
  let elective-groups = elective-groups-state.get()

  // Export metadata for CLI tools
  let grade-scale = _resolved-grade-scale("grades", none, lang: text.lang)
  [#metadata(_query-score-entries()) <assessio-score-entries>]
  [#metadata(grade-scale) <assessio-grade-scale>]
  [#metadata((
    grading_system: "grades",
    scale: grade-scale,
  )) <assessio-grade-config>]

  align(center)[#text(size: 14pt, weight: "bold")[#labels.rubric_title]]

  let blocks = ()

  // -- Regular tasks --------------------------------------------------------

  let task-numbers = expectations.map(e => str(e.task)).dedup()

  let task-to-group = (:)
  for task-number in task-numbers {
    let items = expectations.filter(e => str(e.task) == task-number)
    task-to-group.insert(task-number, items.at(0).group)
  }

  for task-number in task-numbers.filter(task-number => task-to-group.at(task-number) == none) {
    let items = expectations.filter(e => str(e.task) == task-number)
    let min-order = items.map(e => e.order).fold(99999, (a, b) => calc.min(a, b))
    let score-key = e => if e.part != none { str(e.task) + str(e.part) } else { str(e.task) }
    blocks.push((
      order: min-order,
      content: _task-table((labels.task_label)(task-number), items, scores, score-key, mode: resolved-mode),
    ))
  }

  let regular-group-ids = expectations.filter(e => e.group != none).map(e => e.group).dedup()
  for group-id in regular-group-ids {
    let group-expectations = expectations.filter(e => e.group == group-id)
    let meta = {
      let m = task-groups.filter(g => g.id == group-id)
      if m.len() > 0 { m.at(0) } else { none }
    }
    let group-label = if meta != none { meta.label } else { (labels.task_group)(group-id) }
    let tasks-in-group = group-expectations.map(e => str(e.task)).dedup()
    let min-order = group-expectations.map(e => e.order).fold(99999, (a, b) => calc.min(a, b))
    let group-points = group-expectations.map(e => e.points).sum()

    let group-score-content = {
      if scores != none {
        let s = 0
        for e in group-expectations {
          let k = if e.part != none { str(e.task) + str(e.part) } else { str(e.task) }
          if k in scores {
            let val = scores.at(k)
            if val != "" and val != none { s = s + float(val) }
          }
        }
        [*#s*]
      } else { [] }
    }

    let score-key = e => if e.part != none { str(e.task) + str(e.part) } else { str(e.task) }
    let content = {
      if tasks-in-group.len() > 0 {
        let task-number = tasks-in-group.at(0)
        block(breakable: false, [
          #align(center)[#text(weight: "bold", size: 11pt)[#group-label]]
          #v(0.3em)
          #_task-table((labels.grouped_task_label)(task-number), group-expectations.filter(e => str(e.task) == task-number), scores, score-key, mode: resolved-mode)
        ])
      }
      for task-number in tasks-in-group.slice(1) {
        _task-table((labels.grouped_task_label)(task-number), group-expectations.filter(e => str(e.task) == task-number), scores, score-key, mode: resolved-mode)
      }
      if resolved-mode != "label" {
        table(
          columns: (auto, 1fr, 3em, 3em),
          align: (left, right, center, center),
          stroke: 1pt,
          inset: 8pt,
          table.cell(colspan: 2)[*#(labels.total_label)(group-label)*],
          [*#group-points*],
          group-score-content,
        )
      }
    }
    blocks.push((order: min-order, content: content))
  }

  // -- Elective tasks -------------------------------------------------------

  let elective-group-ids = elective-expectations.map(e => e.group).dedup()
  for group-id in elective-group-ids {
    let group-expectations = elective-expectations.filter(e => e.group == group-id)
    let meta = {
      let m = elective-groups.filter(g => g.id == group-id)
      if m.len() > 0 { m.at(0) } else { none }
    }
    let group-label = if meta != none { meta.label } else if group-id != none { (labels.elective_group)(group-id) } else {
      labels.elective_tasks_title
    }
    let counted-tasks = if meta != none { meta.counted_tasks } else { 1 }
    let tasks-in-group = group-expectations.map(e => str(e.task)).dedup()

    let sorted-points = tasks-in-group
      .map(task-number => group-expectations.filter(e => str(e.task) == task-number).map(e => e.points).sum())
      .sorted()
      .rev()
    let max-group-points = if sorted-points.len() >= counted-tasks {
      sorted-points.slice(0, counted-tasks).sum()
    } else { sorted-points.sum() }

    let min-order = group-expectations.map(e => e.order).fold(99999, (a, b) => calc.min(a, b))
    let score-key = e => "elective_" + str(e.task) + if e.part != none { str(e.part) } else { "" }
    let resolved-group-score = _elective-group-score(scores, group-id, group-expectations, counted-tasks)
    let group-score-value = if resolved-group-score != none { str(resolved-group-score) } else { "" }

    let content = {
      align(center)[
        #text(weight: "bold", size: 11pt)[#group-label]
        if resolved-mode != "label" {
          linebreak()
          text(
            size: 9pt,
            style: "italic",
          )[#(labels.counted_tasks_note)(counted-tasks, tasks-in-group.len(), max-group-points)]
        }
      ]
      v(0.3em)
      for task-number in tasks-in-group {
        _task-table(
          (labels.elective_task_label)(task-number),
          group-expectations.filter(e => str(e.task) == task-number),
          scores,
          score-key,
          mode: resolved-mode,
        )
      }
      if resolved-mode != "label" {
        table(
          columns: (1fr, 3em, 3em),
          align: (left, center, center),
          stroke: 1pt,
          inset: 8pt,
          table.cell(align: left)[
            *#(labels.total_label)(group-label)* #linebreak()
            #text(
              size: 9pt,
              style: "italic",
            )[#(labels.counted_score_note)(counted-tasks, tasks-in-group.len())]
          ],
          [*#max-group-points*],
          group-score-value,
        )
      }
    }
    blocks.push((order: min-order, content: content))
  }

  for block in blocks.sorted(key: block => block.order) {
    block.content
  }

  v(1em)

  // -- Additional expectations ----------------------------------------------

  let additional = additional-expectations-state.get()
  if additional.len() > 0 {
    block(width: 100%, inset: (top: 0.5em, bottom: 0.5em), breakable: false, [
      #text(weight: "bold", size: 11pt)[#labels.additional_expectations_title]
      #table(
        columns: if resolved-mode == "all" { (1fr, 3em, 3em, 3em) } else if resolved-mode == "label" { (1fr, 3em) } else { (1fr, 3em, 3em) },
        align: if resolved-mode == "all" { (left, center, center, center) } else if resolved-mode == "label" { (left, center) } else { (left, center, center) },
        stroke: 0.5pt,
        inset: 8pt,
        ..if resolved-mode == "all" {
          ([*#labels.expectation_header*], [*#labels.label_header*], [*#labels.points_header*], [*#labels.score_header*])
        } else if resolved-mode == "label" {
          ([*#labels.expectation_header*], [*#labels.label_header*])
        } else {
          ([*#labels.expectation_header*], [*#labels.points_header*], [*#labels.score_header*])
        },
        ..additional
          .map(e => {
            let sv = if scores != none and "additional" in scores { str(scores.at("additional")) } else { "" }
            if resolved-mode == "all" {
              (e.description, _rubric-label-cell(e.label), if e.points != 0 { str(e.points) } else { "" }, sv)
            } else if resolved-mode == "label" {
              (e.description, _rubric-label-cell(e.label))
            } else {
              (e.description, if e.points != 0 { str(e.points) } else { "" }, sv)
            }
          })
          .flatten(),
        ..if resolved-mode != "label" {
          (
            table.cell(align: left)[*#labels.total_additional_label*],
            [*#additional.map(e => e.points).sum()*],
            if scores != none and "additional" in scores {
              let val = scores.at("additional")
              if val != "" and val != none { [*#float(val)*] } else { [] }
            } else { [] },
          )
        },
      )
    ])
  }

  if resolved-mode != "label" {
    // -- Grand total -----------------------------------------------------------

    let total = if expectations.len() > 0 { expectations.map(e => e.points).sum() } else { 0 }
    let additional-total = if additional.len() > 0 { additional.map(e => e.points).sum() } else { 0 }

    let elective-total = 0
    for group-id in elective-group-ids {
      let group-expectations = elective-expectations.filter(e => e.group == group-id)
      let meta = {
        let m = elective-groups.filter(g => g.id == group-id)
        if m.len() > 0 { m.at(0) } else { none }
      }
      let counted-tasks = if meta != none { meta.counted_tasks } else { 1 }
      let sorted-points = group-expectations
        .map(e => str(e.task))
        .dedup()
        .map(task-number => group-expectations.filter(e => str(e.task) == task-number).map(e => e.points).sum())
        .sorted()
        .rev()
      elective-total = (
        elective-total
          + if sorted-points.len() >= counted-tasks {
            sorted-points.slice(0, counted-tasks).sum()
          } else { sorted-points.sum() }
      )
    }

    table(
      columns: (auto, 1fr, 3em, 3em),
      align: (left, right, center, center),
      stroke: 1pt,
      inset: 10pt,
      table.cell(colspan: 2)[*#labels.grand_total_label*],
      [*#(total + elective-total + additional-total)*],
      {
        if scores != none {
          let total-score = 0
          for e in expectations {
            let k = if e.part != none { str(e.task) + str(e.part) } else { str(e.task) }
            if k in scores {
              let val = scores.at(k)
              if val != "" and val != none { total-score = total-score + float(val) }
            }
          }
          for group-id in elective-group-ids {
            let group-expectations = elective-expectations.filter(e => e.group == group-id)
            let meta = {
              let m = elective-groups.filter(g => g.id == group-id)
              if m.len() > 0 { m.at(0) } else { none }
            }
            let counted-tasks = if meta != none { meta.counted_tasks } else { 1 }
            let group-score = _elective-group-score(scores, group-id, group-expectations, counted-tasks)
            if group-score != none {
              total-score = total-score + group-score
            }
          }
          if additional.len() > 0 and "additional" in scores {
            let val = scores.at("additional")
            if val != "" and val != none { total-score = total-score + float(val) }
          }
          [*#total-score*]
        } else { [] }
      },
    )
  }
}

// -- Final grade & signature --------------------------------------------------

#let show-final-grade-signature(student-name: none, grade: none) = context {
  if _assessio-render-suppressed.get() {
    return
  }

  let labels = resolve-assessio-labels(text.lang, text.region, custom-map: _assessio-custom-i18n-map.get())
  
  // Export metadata for CLI tools (in case show-rubric wasn't called)
  let grade-scale = _resolved-grade-scale("grades", none, lang: text.lang)
  [#metadata(_query-score-entries()) <assessio-score-entries>]
  [#metadata(grade-scale) <assessio-grade-scale>]
  [#metadata((
    grading_system: "grades",
    scale: grade-scale,
  )) <assessio-grade-config>]
  
  v(1.5em)
  grid(
    columns: (1fr, 1fr),
    column-gutter: 2em,
    [
      *#labels.final_grade_label*
      #v(0.3em)
      #if grade != none [
        #text(size: 14pt, weight: "bold")[#grade]
      ] else [
        #v(1em)
        #box(width: 100%, stroke: (bottom: 0.5pt), inset: (bottom: 4pt))[#h(1fr)]
      ]
    ],
    [
      *#labels.guardian_signature_label*
      #v(1em)
      #box(width: 100%, stroke: (bottom: 0.5pt), inset: (bottom: 4pt))[#h(1fr)]
    ],
  )
}

// One function, clear name, no redundancy
#let assessio-export(grading-system: "grades", scale: none, lang: "de") = {
  let grade-scale = _resolved-grade-scale(grading-system, scale, lang: lang)

  // Export everything needed by the CLI
  context {
    // Score entries for grading sheet generation
    [#metadata(_query-score-entries()) <assessio-score-entries>]
    
    // Static config — fully queryable
    [#metadata(grade-scale) <assessio-grade-scale>]
    [#metadata((
      grading_system: grading-system,
      scale: grade-scale,
    )) <assessio-grade-config>]

    // Dynamic entries — requires context
    [#metadata((
      max_points: _query-score-entries().map(e => e.points).sum(),
      entries: _query-score-entries(),
    )) <assessio-scores>]
  }
}

// -- Grade table --------------------------------------------------------------

#let show-grade-table(grading-system: "grades", scale: none) = context {
  if _assessio-render-suppressed.get() {
    return
  }

  let labels = resolve-assessio-labels(text.lang, text.region, custom-map: _assessio-custom-i18n-map.get())
  let expectations = expectations-state.get()
  let elective-expectations = elective-expectations-state.get()
  let elective-groups = elective-groups-state.get()
  let additional = additional-expectations-state.get()

  let total = if expectations.len() > 0 { expectations.map(e => e.points).sum() } else { 0 }
  let additional-total = if additional.len() > 0 { additional.map(e => e.points).sum() } else { 0 }

  let elective-total = 0
  let elective-group-ids = elective-expectations.map(e => e.group).dedup()
  for group-id in elective-group-ids {
    let group-expectations = elective-expectations.filter(e => e.group == group-id)
    let meta = {
      let m = elective-groups.filter(g => g.id == group-id)
      if m.len() > 0 { m.at(0) } else { none }
    }
    let counted-tasks = if meta != none { meta.counted_tasks } else { 1 }
    let sorted-points = group-expectations
      .map(e => str(e.task))
      .dedup()
      .map(task-number => group-expectations.filter(e => str(e.task) == task-number).map(e => e.points).sum())
      .sorted()
      .rev()
    elective-total = (
      elective-total
        + if sorted-points.len() >= counted-tasks {
          sorted-points.slice(0, counted-tasks).sum()
        } else { sorted-points.sum() }
    )
  }

  let max-points = total + elective-total + additional-total
  let grade-scale = _resolved-grade-scale(grading-system, scale, lang: text.lang)

  v(1em)
  block(breakable: false)[
    #align(center)[#text(size: 12pt, weight: "bold")[#labels.grade_distribution_title]]

    #let table-data = grade-scale.map(entry => (
      grade: entry.grade,
      points: calc.ceil(max-points * entry.min / 100),
    ))

    #if grading-system == "points" {
      grid(
        columns: (1fr, 1fr, 1fr, 1fr), column-gutter: 1em,
        ..(
          table-data.slice(0, 4),
          table-data.slice(4, 8),
          table-data.slice(8, 12),
          table-data.slice(12, 16),
        ).map(group => text(size: 9pt, table(
          columns: (auto, auto),
          align: (left, center),
          stroke: 0.5pt,
          inset: 6pt,
          [*#labels.grade_points_header*], [*#labels.at_least_header*],
          ..group.map(e => (e.grade, str(e.points))).flatten(),
        )))
      )
    } else {
      table(
        columns: (auto, auto),
        align: (center, center),
        stroke: 0.5pt,
        inset: 8pt,
        [*#labels.grade_header*], [*#labels.at_least_header*],
        ..table-data.map(e => (e.grade, str(e.points))).flatten(),
      )
    }
  ]
}

// -- Load students ------------------------------------------------------------

#let load-students(csv-file) = {
  let content = csv(csv-file, delimiter: "\t")
  let students = ()
  for i in range(1, content.len()) {
    let row = content.at(i)
    if row.len() >= 2 and row.at(0) != "" and row.at(1) != "" {
      students.push((
        last_name: row.at(0),
        first_name: row.at(1),
        class: if row.len() > 2 { row.at(2) } else { "" },
      ))
    }
  }
  students
}

// -- Generate full document ---------------------------------------------------

#let _render-rubrics-for-students(students, grading-system: "grades", scale: none, all-scores: (:)) = context {
  let labels = resolve-assessio-labels(text.lang, text.region, custom-map: _assessio-custom-i18n-map.get())

  for student in students {
    let name = student.last_name + ", " + student.first_name
    let student-scores = if name in all-scores { all-scores.at(name) } else { none }
    let student-grade = if student-scores != none and "grade" in student-scores {
      student-scores.at("grade")
    } else { none }

    pagebreak()
    {
      set page(header: [
        #set text(size: 9pt)
        #labels.page_name_label: #name
      ])
      show-rubric(student-name: name, scores: student-scores)
      show-grade-table(grading-system: grading-system, scale: scale)
      show-final-grade-signature(student-name: name, grade: student-grade)
    }
  }
}

#let generate-rubrics-from-state(
  csv-file,
  grading-system: "grades",
  scale: none,
  scores-file: none,
) = context {
  let students = load-students(csv-file)
  let all-scores = if scores-file != none { json(scores-file) } else { (:) }

  _render-rubrics-for-students(
    students,
    grading-system: grading-system,
    scale: scale,
    all-scores: all-scores,
  )
}

#let generate-with-all-rubrics(
  csv-file,
  assessment-content,
  grading-system: "grades",
  scale: none,
  scores-file: none,
) = context {
  reset-assessment-state()
  set-assessio-render-suppressed()
  assessment-content
  set-assessio-render-suppressed(suppressed: false)

  generate-rubrics-from-state(
    csv-file,
    grading-system: grading-system,
    scale: scale,
    scores-file: scores-file,
  )
}
