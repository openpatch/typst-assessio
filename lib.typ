// lib.typ - Multilingual assessment helpers for tasks, rubrics, and grading

#import "i18n.typ": *
#import "grades.typ": *

// -- States -------------------------------------------------------------------

#let expectations-state = state("expectations", ())
#let additional-expectations-state = state("additional-expectations", ())
#let expectations-export = state("expectations-export", ())
#let solutions-state = state("solutions", ())

// Groups for regular tasks
#let task-groups-state = state("task-groups", ())

// Elective tasks
#let elective-groups-state = state("elective-groups", ())
#let elective-expectations-state = state("elective-expectations", ())

// Optional task titles, keyed by the task number as string
#let task-titles-state = state("task-titles", (:))
#let elective-task-titles-state = state("elective-task-titles", (:))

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

// Grading system and scale actually used by the document. Set by
// show-grade-table and assessio-export; none means "built-in default".
#let _grade-config-state = state("assessio-grade-config", none)

#let reset-assessment-state() = {
  expectations-state.update(_ => ())
  additional-expectations-state.update(_ => ())
  expectations-export.update(_ => ())
  solutions-state.update(_ => ())
  task-groups-state.update(_ => ())
  elective-groups-state.update(_ => ())
  elective-expectations-state.update(_ => ())
  task-titles-state.update(_ => (:))
  elective-task-titles-state.update(_ => (:))
  _doc-order.update(_ => 0)
  _current-task.update(_ => none)
  _current-part.update(_ => none)
  _current-group.update(_ => none)
  _elective-current-group.update(_ => none)
  _elective-current-task.update(_ => none)
  _elective-current-part.update(_ => none)
  _assessio-render-suppressed.update(_ => false)
  _grade-config-state.update(_ => none)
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

// The grading system and scale the document actually uses (requires context).
#let _grade-config-final(lang) = {
  let cfg = _grade-config-state.final()
  let system = if cfg != none { cfg.grading_system } else { "grades" }
  let scale = if cfg != none { cfg.scale } else { none }
  (grading_system: system, scale: _resolved-grade-scale(system, scale, lang: lang))
}

// Plain-text rendering of content, used for machine-readable exports.
#let _plain-text(it) = {
  if it == none {
    ""
  } else if type(it) == str {
    it
  } else if type(it) in (int, float, decimal) {
    str(it)
  } else if type(it) != content {
    repr(it)
  } else if it.func() == smartquote {
    if it.at("double", default: true) { "\"" } else { "'" }
  } else if repr(it.func()) in ("space", "linebreak", "parbreak") {
    " "
  } else if it.has("text") {
    _plain-text(it.text)
  } else if it.has("children") {
    it.children.map(_plain-text).join()
  } else if it.func() == math.frac {
    _plain-text(it.num) + "/" + _plain-text(it.denom)
  } else if it.func() == math.root {
    "√" + _plain-text(it.radicand)
  } else if it.has("base") {
    let out = _plain-text(it.base)
    if it.has("b") and it.b != none { out += "_" + _plain-text(it.b) }
    if it.has("t") and it.t != none { out += "^" + _plain-text(it.t) }
    out
  } else if it.has("body") {
    _plain-text(it.body)
  } else if it.has("child") {
    _plain-text(it.child)
  } else {
    ""
  }
}

#let _text-or-none(it) = if it == none { none } else { _plain-text(it).trim() }

// Bonuspunkte sind erreichbar, zählen aber nicht zur Höchstpunktzahl.
#let _ist-bonus(e) = e.at("bonus", default: false)
#let _w(e) = if _ist-bonus(e) { 0 } else { e.points }
// Punktzelle im Bewertungsbogen: Bonuspunkte als „+2“.
// Summe ohne Bonus, Bonus in Klammern dahinter: „4 (+2)“.
#let _summe-mit-bonus(punkte, items) = {
  let bonus = items.filter(_ist-bonus).map(e => e.points).sum(default: 0)
  if bonus == 0 { [#punkte] } else { [#punkte (+#bonus)] }
}
// Display of a part path: "b" stays "b", nested levels are numbered in
// parentheses: "b.1" → "b (1)"; with `schluss: ")"` → "b) (1)".
#let _teil-anzeige(part, schluss: "") = {
  let ebenen = str(part).split(".")
  ebenen.first() + schluss + ebenen.slice(1).map(x => " (" + x + ")").join()
}
#let _punktzelle(e) = if e.points == 0 { "" } else if _ist-bonus(e) { "+" + str(e.points) } else { str(e.points) }

#let _regular-score-key(e) = if e.part != none {
  str(e.task) + str(e.part) + "." + str(e.idx)
} else {
  str(e.task) + "." + str(e.idx)
}

#let _elective-score-key(e) = "elective_" + str(e.task) + if e.part != none { str(e.part) } else { "" } + "." + str(e.idx)

// Maximum points: regular + best counted elective tasks per group + additional.
#let _max-points-of(expectations, elective-expectations, elective-groups, additional) = {
  let total = if expectations.len() > 0 { expectations.map(_w).sum() } else { 0 }
  let additional-total = if additional.len() > 0 { additional.map(_w).sum() } else { 0 }
  let elective-total = 0
  for group-id in elective-expectations.map(e => e.group).dedup() {
    let group-expectations = elective-expectations.filter(e => e.group == group-id)
    let meta = {
      let m = elective-groups.filter(g => g.id == group-id)
      if m.len() > 0 { m.at(0) } else { none }
    }
    let counted-tasks = if meta != none { meta.counted_tasks } else { 1 }
    let sorted-points = group-expectations
      .map(e => str(e.task))
      .dedup()
      .map(task-number => group-expectations.filter(e => str(e.task) == task-number).map(_w).sum())
      .sorted()
      .rev()
    elective-total = (
      elective-total
        + if sorted-points.len() >= counted-tasks {
          sorted-points.slice(0, counted-tasks).sum()
        } else { sorted-points.sum() }
    )
  }
  total + elective-total + additional-total
}

#let _grade-cutoffs(max-points, grade-scale) = grade-scale.map(entry => (
  grade: entry.grade,
  points: calc.round(max-points * entry.min / 100),
))

// Machine-readable description of the whole assessment (requires context).
// Consumers: classi. Bump `format` on breaking changes.
#let _assessio-manifest() = {
  let lang = text.lang
  let entry(e, kind-default, key-fn) = (
    id: e.at("id", default: none),
    kind: if e.at("kind", default: "regular") == "alternative" { "alternative" } else { kind-default },
    task: str(e.task),
    part: if e.part != none { str(e.part) } else { none },
    group: if e.group != none { str(e.group) } else { none },
    key: key-fn(e),
    points: e.points,
    bonus: _ist-bonus(e),
    description: _plain-text(e.description).trim(),
    label: _text-or-none(e.label),
    order: e.order,
    idx: e.idx,
  )
  (
    format: 1,
    lang: lang,
    expectations: expectations-state.final().map(e => entry(e, "regular", _regular-score-key))
      + elective-expectations-state.final().map(e => entry(e, "elective", _elective-score-key)),
    additional: additional-expectations-state.final().map(e => (
      id: e.at("id", default: none),
      key: "additional." + str(e.idx),
      points: e.points,
      bonus: _ist-bonus(e),
      description: _plain-text(e.description).trim(),
      label: _text-or-none(e.label),
      idx: e.idx,
    )),
    task_groups: task-groups-state.final().map(g => (id: g.id, label: _plain-text(g.label).trim())),
    elective_groups: elective-groups-state.final().map(g => (
      id: g.id,
      label: _plain-text(g.label).trim(),
      counted_tasks: g.counted_tasks,
    )),
    task_titles: {
      let out = (:)
      for (k, v) in task-titles-state.final() { out.insert(k, _plain-text(v).trim()) }
      out
    },
    elective_task_titles: {
      let out = (:)
      for (k, v) in elective-task-titles-state.final() { out.insert(k, _plain-text(v).trim()) }
      out
    },
    max_points: _max-points-of(
      expectations-state.final(),
      elective-expectations-state.final(),
      elective-groups-state.final(),
      additional-expectations-state.final(),
    ),
    grading: {
      let cfg = _grade-config-final(lang)
      let max-points = _max-points-of(
        expectations-state.final(),
        elective-expectations-state.final(),
        elective-groups-state.final(),
        additional-expectations-state.final(),
      )
      cfg + (cutoffs: _grade-cutoffs(max-points, cfg.scale))
    },
  )
}

#let _emit-manifest() = context [#metadata(_assessio-manifest()) <assessio-manifest>]

#let _expectation-impl(st, export-st, group, task, part, points, label, description, id: none, kind: "regular", bonus: false) = {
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
      id: id,
      kind: kind,
      bonus: bonus,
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
      bonus: bonus,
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
  let points = if matching.len() > 0 { matching.map(_w).sum() } else { 0 }
  let g = if group != none { str(group) } else { none }
  _expectation-impl(st, export-st, g, task, none, 0, none, (labels.alternative_expectation)(points), kind: "alternative")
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
      groups.at(top).push(_w(e))
    } else {
      groups.insert(top, (_w(e),))
    }
  }

  let sums = groups.values().map(arr => arr.sum()).filter(s => s != 0)
  let parts = sums.map(str)

  // "1 Punkt", but "2 Punkte" and "1 + 2 Punkte"
  let suffix = if sums == (1,) { labels.points_suffix_singular } else { labels.points_suffix }
  let bonus = filtered.filter(_ist-bonus).map(e => e.points).sum(default: 0)
  let bonus-text = if bonus == 0 { [] } else {
    [, +#bonus #if bonus == 1 { labels.bonus_suffix_singular } else { labels.bonus_suffix }]
  }

  if sums.len() == 0 {
    align(right)[(+#bonus #if bonus == 1 { labels.bonus_suffix_singular } else { labels.bonus_suffix })]
  } else {
    align(right)[(#parts.join(" + ") #suffix#bonus-text)]
  }
}

#let _task-impl(
  st,
  current-task,
  current-part,
  current-group,
  titles-state,
  task-label,
  number,
  group,
  title,
  body,
) = {
  _doc-order.update(n => n + 1)
  _emit-manifest()
  if title != none {
    titles-state.update(old => {
      old.insert(str(number), title)
      old
    })
  }
  current-task.update(_ => number)
  current-part.update(_ => none)
  current-group.update(_ => if group != none { str(group) } else { none })

  context {
    block(width: 100%, inset: 0pt, [
      #text(weight: "bold", size: 12pt)[#task-label #number#if title != none [: #title]]
      #v(0.5em)
      #body
    ])
  }

  current-task.update(_ => none)
  current-part.update(_ => none)
  current-group.update(_ => none)
}

// -- Expectations -------------------------------------------------------------

// - bonus: true makes the points reachable without raising the maximum
#let expectation(task: auto, part: auto, group: auto, points: 0, label: none, id: none, bonus: false, description) = context {
  let t = if task != auto { task } else { _current-task.get() }
  let p = if part != auto { part } else { _current-part.get() }
  let g = if group != auto { if group != none { str(group) } else { none } } else { _current-group.get() }
  _expectation-impl(expectations-state, expectations-export, g, t, p, points, label, description, id: id, bonus: bonus)
}

#let alternative-expectation(group: none, task: none) = {
  _alternative-expectation-impl(expectations-state, expectations-export, group, task)
}

#let elective-expectation(group: auto, task: auto, part: auto, points: 0, label: none, id: none, bonus: false, description) = context {
  let g = if group != auto { if group != none { str(group) } else { none } } else { _elective-current-group.get() }
  let t = if task != auto { task } else { _elective-current-task.get() }
  let p = if part != auto { part } else { _elective-current-part.get() }
  _expectation-impl(elective-expectations-state, expectations-export, g, t, p, points, label, description, id: id, bonus: bonus)
}

#let elective-alternative-expectation(group: none, task: none) = {
  _alternative-expectation-impl(elective-expectations-state, expectations-export, group, task)
}

#let additional-expectation(points: 0, label: none, id: none, bonus: false, description) = {
  additional-expectations-state.update(old => {
    old.push((description: description, points: points, label: label, idx: old.len() + 1, id: id, bonus: bonus))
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

#let task(number, group: none, title: none, body) = context {
  let labels = resolve-assessio-labels(text.lang, text.region, custom-map: _assessio-custom-i18n-map.get())
  _task-impl(
    expectations-state,
    _current-task,
    _current-part,
    _current-group,
    task-titles-state,
    labels.task_heading,
    number,
    group,
    title,
    body,
  )
}

#let elective-task(number, group: none, title: none, body) = context {
  let labels = resolve-assessio-labels(text.lang, text.region, custom-map: _assessio-custom-i18n-map.get())
  _task-impl(
    elective-expectations-state,
    _elective-current-task,
    _elective-current-part,
    _elective-current-group,
    elective-task-titles-state,
    labels.elective_task_heading,
    number,
    group,
    title,
    body,
  )
}

// Part paths ("b", "b.3") are built with functional state updates. Reading the
// parent with `get()` and writing the result back would cost one extra layout
// pass per nesting level; inside a hidden Modelllösung layout that exceeded
// Typst's five passes.
#let _part-push(letter) = old => if old != none { old + "." + str(letter) } else { str(letter) }
#let _part-pop(old) = if old == none or not old.contains(".") { none } else {
  old.split(".").slice(0, -1).join(".")
}

#let subtask(letter, body) = {
  _current-part.update(_part-push(letter))
  _elective-current-part.update(_part-push(letter))

  context {
    let current = _current-part.get()
    let is-nested = current != none and current.contains(".")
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
  }

  _current-part.update(_part-pop)
  _elective-current-part.update(_part-pop)
}

// -- Solutions ----------------------------------------------------------------

// Records a model solution for the current task or subtask. Like `expectation`,
// it renders nothing in place; `show-solution` collects all of them.
#let solution(task: auto, part: auto, group: auto, body) = context {
  let elective = _current-task.get() == none and _elective-current-task.get() != none
  let t = if task != auto { task } else if elective { _elective-current-task.get() } else { _current-task.get() }
  let p = if part != auto { part } else if elective { _elective-current-part.get() } else { _current-part.get() }
  let g = if group != auto { if group != none { str(group) } else { none } } else if elective {
    _elective-current-group.get()
  } else { _current-group.get() }
  let order = _doc-order.get()
  solutions-state.update(old => {
    old.push((task: t, part: p, group: g, body: body, order: order, elective: elective))
    old
  })
}

// Renders all recorded solutions, ordered as in the document: task groups get
// their label as a heading, each task its heading ("Aufgabe 4"), each subtask
// its letter ("a)").
//
// - title: heading above the solutions; auto uses the localized "Modelllösung",
//   none omits it
// - intro: optional content below the title
#let show-solution(title: auto, intro: none) = context {
  if _assessio-render-suppressed.get() {
    return
  }
  let labels = resolve-assessio-labels(text.lang, text.region, custom-map: _assessio-custom-i18n-map.get())
  let solutions = solutions-state.final()
  let task-groups = task-groups-state.final()
  let elective-groups = elective-groups-state.final()

  let resolved-title = if title == auto { labels.solution_title } else { title }
  if resolved-title != none {
    align(center)[#text(weight: "bold", size: 14pt)[#resolved-title]]
  }
  if intro != none {
    intro
  }

  let group-label(s) = {
    let groups = if s.elective { elective-groups } else { task-groups }
    let m = groups.filter(g => g.id == s.group)
    if m.len() > 0 { m.at(0).label } else if s.elective { (labels.elective_group)(s.group) } else {
      (labels.task_group)(s.group)
    }
  }
  let task-key(s) = (
    (if s.elective { "e" } else { "r" }) + "|" + (if s.group == none { "" } else { str(s.group) }) + "|" + str(s.task)
  )

  let last-group = ()
  let task-keys = solutions.map(task-key).dedup()
  for key in task-keys {
    let items = solutions.filter(s => task-key(s) == key)
    let first = items.at(0)
    let group-id = (first.elective, first.group)
    if first.group != none and group-id != last-group {
      block(above: 1.6em, sticky: true, text(weight: "bold")[#group-label(first)])
    }
    last-group = group-id
    let heading = if first.elective { labels.elective_task_heading } else { labels.task_heading }
    // Normal paragraph spacing between the parts, so the solutions read like text.
    // The heading is sticky so it never stays alone at the bottom of a page.
    block(breakable: true, [
      #block(sticky: true, above: 0pt, below: par.spacing, text(weight: "bold")[#heading #first.task])
      #for s in items {
        if s.part != none {
          block(breakable: false, grid(columns: (auto, 1fr), column-gutter: 0.5em, [#_teil-anzeige(s.part, schluss: ")")], s.body))
        } else {
          block(breakable: false, s.body)
        }
      }
    ])
  }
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

// One table per part, as on the marking sheet of the NRW Abitur: the
// expectations of a part are numbered from 1, each table ends with the part's
// own total, and the task's total follows the last part.
#let _part-tables(label, items, scores, score-key-fn, mode: "points") = context {
  let labels = resolve-assessio-labels(text.lang, text.region, custom-map: _assessio-custom-i18n-map.get())
  let resolved-mode = _resolve-rubric-mode(mode)

  let score-of = e => {
    let k = score-key-fn(e)
    if scores != none and k in scores { str(scores.at(k)) } else { "" }
  }
  let sum-of = its => {
    if scores != none {
      let s = 0
      for e in its {
        let k = score-key-fn(e)
        if k in scores {
          let val = scores.at(k)
          if val != "" and val != none { s = s + float(val) }
        }
      }
      [*#s*]
    } else { [] }
  }
  let points-of = its => if its.len() > 0 { its.map(_w).sum() } else { 0 }

  let columns = if resolved-mode == "all" {
    (auto, 1fr, 3em, 3em, 3em)
  } else if resolved-mode == "label" {
    (auto, 1fr, 3em)
  } else {
    (auto, 1fr, 3em, 3em)
  }
  let aligns = if resolved-mode == "all" {
    (center, left, center, center, center)
  } else if resolved-mode == "label" {
    (center, left, center)
  } else {
    (center, left, center, center)
  }
  let header = if resolved-mode == "all" {
    ([], [*#labels.criterion_header*], [*#labels.label_header*], [*#labels.points_header*], [*#labels.score_header*])
  } else if resolved-mode == "label" {
    ([], [*#labels.criterion_header*], [*#labels.label_header*])
  } else {
    ([], [*#labels.criterion_header*], [*#labels.points_header*], [*#labels.score_header*])
  }
  // The total spans every column before the points column.
  let total-row = (caption, its) => if resolved-mode == "label" {
    ()
  } else {
    (
      table.cell(colspan: columns.len() - 2, align: left)[*#(labels.total_label)(caption)*],
      [*#_summe-mit-bonus(points-of(its), its)*],
      sum-of(its),
    )
  }

  let parts = items.map(e => e.part).dedup()

  block(width: 100%, inset: (top: 0.5em, bottom: 0.5em), breakable: true, {
    block(sticky: true, below: 0.65em, text(weight: "bold")[#label])
    set table.cell(breakable: false)

    for part in parts {
      let its = items.filter(e => e.part == part)
      // Expectations attached to the task itself, not to a part, keep the task's name.
      let caption = if part == none { label } else if str(part).contains(".") {
        let anzeige = _teil-anzeige(part, schluss: ")")
        (labels.part_label)(anzeige.slice(0, anzeige.len() - 1))
      } else { (labels.part_label)(part) }
      block(sticky: true, above: 0.9em, below: 0.45em, text(weight: "bold")[#caption])
      table(
        columns: columns,
        align: aligns,
        stroke: 0.5pt,
        inset: 8pt,
        table.header(..header),
        ..its
          .enumerate()
          .map(((i, e)) => {
            let nr = str(i + 1)
            let pts = _punktzelle(e)
            if resolved-mode == "all" {
              (nr, e.description, _rubric-label-cell(e.label), pts, score-of(e))
            } else if resolved-mode == "label" {
              (nr, e.description, _rubric-label-cell(e.label))
            } else {
              (nr, e.description, pts, score-of(e))
            }
          })
          .flatten(),
        ..total-row(caption, its),
      )
    }

    if parts.len() > 1 and resolved-mode != "label" {
      v(0.3em)
      table(
        columns: columns,
        align: aligns,
        stroke: 1pt,
        inset: 8pt,
        ..total-row(label, items),
      )
    }
  })
}

#let _task-table(label, items, scores, score-key-fn, mode: "points", split-parts: false) = context {
  if split-parts and items.any(e => e.part != none) {
    return _part-tables(label, items, scores, score-key-fn, mode: mode)
  }
  let labels = resolve-assessio-labels(text.lang, text.region, custom-map: _assessio-custom-i18n-map.get())
  let resolved-mode = _resolve-rubric-mode(mode)
  let task-points = if items.len() > 0 { items.map(_w).sum() } else { 0 }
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
  // A task with many expectations can be taller than a page, so the table must
  // be allowed to break. The label stays with the first rows, the header row
  // repeats on every page, and a single expectation is never split.
  block(width: 100%, inset: (top: 0.2em, bottom: 0.2em), breakable: true, [
    #block(sticky: true, below: 0.65em, text(weight: "bold")[#label])
    #set table.cell(breakable: false)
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
      table.header(..if resolved-mode == "all" {
        ([], [*#labels.criterion_header*], [*#labels.label_header*], [*#labels.points_header*], [*#labels.score_header*])
      } else if resolved-mode == "label" {
        ([], [*#labels.criterion_header*], [*#labels.label_header*])
      } else {
        ([], [*#labels.criterion_header*], [*#labels.points_header*], [*#labels.score_header*])
      }),
      ..items
        .enumerate()
        .map(((i, e)) => {
          let k = score-key-fn(e)
          let sv = if scores != none and k in scores { str(scores.at(k)) } else { "" }
          if e.part != none {
            // Name the part only where it begins, not on every expectation of it.
            let part = if i > 0 and items.at(i - 1).part == e.part { [] } else if e.part == none { none } else {
              _teil-anzeige(e.part)
            }
            if resolved-mode == "all" {
              (part, e.description, _rubric-label-cell(e.label), _punktzelle(e), sv)
            } else if resolved-mode == "label" {
              (part, e.description, _rubric-label-cell(e.label))
            } else {
              (part, e.description, _punktzelle(e), sv)
            }
          } else {
            if resolved-mode == "all" {
              (
                table.cell(colspan: 2, align: left)[#e.description],
                _rubric-label-cell(e.label),
                _punktzelle(e),
                sv,
              )
            } else if resolved-mode == "label" {
              (
                table.cell(colspan: 2, align: left)[#e.description],
                _rubric-label-cell(e.label),
              )
            } else {
              (table.cell(colspan: 2, align: left)[#e.description], _punktzelle(e), sv)
            }
          }
        })
        .flatten(),
      ..if resolved-mode == "all" {
        (
          table.cell(colspan: 3, align: left)[*#(labels.total_label)(label)*],
          [*#_summe-mit-bonus(task-points, items)*],
          score-sum-content,
        )
      } else if resolved-mode == "points" {
        (
          table.cell(colspan: 2, align: left)[*#(labels.total_label)(label)*],
          [*#_summe-mit-bonus(task-points, items)*],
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
    grouped.insert(key, grouped.at(key) + _w(e))
  }

  for e in elective-expectations-state.get() {
    let key = "elective_" + str(e.task) + if e.part != none { str(e.part) } else { "" }
    if not (key in grouped) {
      ordered-keys.push(key)
      grouped.insert(key, 0)
    }
    grouped.insert(key, grouped.at(key) + _w(e))
  }

  let additional = additional-expectations-state.get()
  let additional-total = if additional.len() > 0 { additional.map(_w).sum() } else { 0 }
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
        let key = "elective_" + str(e.task) + if e.part != none { str(e.part) } else { "" } + "." + str(e.idx)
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

// -- Rubric -------------------------------------------------------------------

// Score of the additional expectations: per row ("additional.<idx>") or, as
// before, one combined "additional" value.
#let _additional-row-score(scores, e) = {
  if scores == none { return none }
  let key = "additional." + str(e.idx)
  if key in scores { scores.at(key) } else if "additional" in scores { scores.at("additional") } else { none }
}

#let _additional-total-score(scores, additional) = {
  if scores == none { return none }
  let per-row = additional.filter(e => ("additional." + str(e.idx)) in scores)
  if per-row.len() > 0 {
    let s = 0
    for e in per-row {
      let val = scores.at("additional." + str(e.idx))
      if val != "" and val != none { s = s + float(val) }
    }
    s
  } else if "additional" in scores {
    let val = scores.at("additional")
    if val != "" and val != none { float(val) } else { none }
  } else { none }
}

// `split-parts` is either a bool for the whole rubric or an array of task-group
// ids, e.g. ("B",): only those groups split their tasks into one table per subtask.
#let _split-parts-for(split-parts, group-id) = if type(split-parts) == bool {
  split-parts
} else {
  group-id != none and str(group-id) in split-parts.map(str)
}

#let show-rubric(student-name: none, scores: none, mode: "points", split-parts: false) = context {
  if _assessio-render-suppressed.get() {
    return
  }

  let resolved-mode = _resolve-rubric-mode(mode)
  let labels = resolve-assessio-labels(text.lang, text.region, custom-map: _assessio-custom-i18n-map.get())
  let expectations = expectations-state.get()
  let elective-expectations = elective-expectations-state.get()
  let task-groups = task-groups-state.get()
  let elective-groups = elective-groups-state.get()
  let task-titles = task-titles-state.final()
  let elective-task-titles = elective-task-titles-state.final()
  // Append the optional task title to a rubric heading: "Task 3: Title"
  let titled(label, titles, task-number) = if task-number in titles {
    [#label: #titles.at(task-number)]
  } else { label }

  // Export metadata for tools
  let grade-config = _grade-config-final(text.lang)
  [#metadata(_query-score-entries()) <assessio-score-entries>]
  [#metadata(grade-config.scale) <assessio-grade-scale>]
  [#metadata(grade-config) <assessio-grade-config>]
  _emit-manifest()

  align(center)[#text(weight: "bold")[#labels.rubric_title]]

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
    let score-key = e => if e.part != none { str(e.task) + str(e.part) + "." + str(e.idx) } else { str(e.task) + "." + str(e.idx) }
    blocks.push((
      order: min-order,
      content: _task-table(titled((labels.task_label)(task-number), task-titles, task-number), items, scores, score-key, mode: resolved-mode, split-parts: _split-parts-for(split-parts, none)),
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
    let group-points = group-expectations.map(_w).sum()

    let group-score-content = {
      if scores != none {
        let s = 0
        for e in group-expectations {
          let k = if e.part != none { str(e.task) + str(e.part) + "." + str(e.idx) } else { str(e.task) + "." + str(e.idx) }
          if k in scores {
            let val = scores.at(k)
            if val != "" and val != none { s = s + float(val) }
          }
        }
        [*#s*]
      } else { [] }
    }

    let score-key = e => if e.part != none { str(e.task) + str(e.part) + "." + str(e.idx) } else { str(e.task) + "." + str(e.idx) }
    let content = {
      if tasks-in-group.len() > 0 {
        let task-number = tasks-in-group.at(0)
        block(breakable: false, [
          #align(center)[#text(weight: "bold")[#group-label]]
          #v(0.3em)
          #_task-table(titled((labels.grouped_task_label)(task-number), task-titles, task-number), group-expectations.filter(e => str(e.task) == task-number), scores, score-key, mode: resolved-mode, split-parts: _split-parts-for(split-parts, group-id))
        ])
      }
      for task-number in tasks-in-group.slice(1) {
        _task-table(titled((labels.grouped_task_label)(task-number), task-titles, task-number), group-expectations.filter(e => str(e.task) == task-number), scores, score-key, mode: resolved-mode, split-parts: _split-parts-for(split-parts, group-id))
      }
      if resolved-mode != "label" {
        table(
          columns: (auto, 1fr, 3em, 3em),
          align: (left, right, center, center),
          stroke: 1pt,
          inset: 8pt,
          table.cell(colspan: 2)[*#(labels.total_label)(group-label)*],
          [*#_summe-mit-bonus(group-points, group-expectations)*],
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
      .map(task-number => group-expectations.filter(e => str(e.task) == task-number).map(_w).sum())
      .sorted()
      .rev()
    let max-group-points = if sorted-points.len() >= counted-tasks {
      sorted-points.slice(0, counted-tasks).sum()
    } else { sorted-points.sum() }

    let min-order = group-expectations.map(e => e.order).fold(99999, (a, b) => calc.min(a, b))
    let score-key = e => "elective_" + str(e.task) + if e.part != none { str(e.part) } else { "" } + "." + str(e.idx)
    let resolved-group-score = _elective-group-score(scores, group-id, group-expectations, counted-tasks)
    let group-score-value = if resolved-group-score != none { str(resolved-group-score) } else { "" }

    let content = {
      align(center)[
        #text(weight: "bold")[#group-label]
        #if resolved-mode != "label" {
          linebreak()
          text(style: "italic")[#(labels.counted_tasks_note)(counted-tasks, tasks-in-group.len(), max-group-points)]
        }
      ]
      v(0.3em)
      for task-number in tasks-in-group {
        _task-table(
          titled((labels.elective_task_label)(task-number), elective-task-titles, task-number),
          group-expectations.filter(e => str(e.task) == task-number),
          scores,
          score-key,
          mode: resolved-mode,
          split-parts: _split-parts-for(split-parts, group-id),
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
            #text(style: "italic")[#(labels.counted_score_note)(counted-tasks, tasks-in-group.len())]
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
      #text(weight: "bold")[#labels.additional_expectations_title]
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
            let row-score = _additional-row-score(scores, e)
            let sv = if row-score != none { str(row-score) } else { "" }
            if resolved-mode == "all" {
              (e.description, _rubric-label-cell(e.label), _punktzelle(e), sv)
            } else if resolved-mode == "label" {
              (e.description, _rubric-label-cell(e.label))
            } else {
              (e.description, _punktzelle(e), sv)
            }
          })
          .flatten(),
        ..if resolved-mode != "label" {
          (
            table.cell(align: left)[*#labels.total_additional_label*],
            [*#_summe-mit-bonus(additional.map(_w).sum(), additional)*],
            {
              let total = _additional-total-score(scores, additional)
              if total != none { [*#total*] } else { [] }
            },
          )
        },
      )
    ])
  }

  if resolved-mode != "label" {
    // -- Grand total -----------------------------------------------------------

    let total = if expectations.len() > 0 { expectations.map(_w).sum() } else { 0 }
    let additional-total = if additional.len() > 0 { additional.map(_w).sum() } else { 0 }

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
        .map(task-number => group-expectations.filter(e => str(e.task) == task-number).map(_w).sum())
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
      [*#_summe-mit-bonus(total + elective-total + additional-total, expectations + elective-expectations + additional)*],
      {
        if scores != none {
          let total-score = 0
          for e in expectations {
            let k = if e.part != none { str(e.task) + str(e.part) + "." + str(e.idx) } else { str(e.task) + "." + str(e.idx) }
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
          if additional.len() > 0 {
            let additional-score = _additional-total-score(scores, additional)
            if additional-score != none { total-score = total-score + additional-score }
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
  
  // Export metadata for tools (in case show-rubric wasn't called)
  let grade-config = _grade-config-final(text.lang)
  [#metadata(_query-score-entries()) <assessio-score-entries>]
  [#metadata(grade-config.scale) <assessio-grade-scale>]
  [#metadata(grade-config) <assessio-grade-config>]

  // Both fields share one row of equal height, so their lines sit at the same
  // height whether or not a grade is filled in.
  let field(body) = box(
    width: 100%,
    height: 2em,
    stroke: (bottom: 0.5pt),
    inset: (bottom: 4pt),
    align(left + bottom, body),
  )
  v(1.5em)
  grid(
    columns: (1fr, 1fr),
    column-gutter: 2em,
    row-gutter: 0.3em,
    strong(labels.final_grade_label), strong(labels.guardian_signature_label),
    field(if grade != none { text(size: 14pt, weight: "bold", grade) }), field([]),
  )
}

// One function, clear name, no redundancy
#let assessio-export(grading-system: "grades", scale: none, lang: "de") = {
  let grade-scale = _resolved-grade-scale(grading-system, scale, lang: lang)
  _grade-config-state.update(_ => (grading_system: grading-system, scale: grade-scale))

  // Export everything needed by external tools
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
      max_points: _query-score-entries().map(_w).sum(),
      entries: _query-score-entries(),
    )) <assessio-scores>]
  }
}

// -- Grade table --------------------------------------------------------------

#let _show-grade-table-impl(grading-system, scale, orientation) = context {
  if _assessio-render-suppressed.get() {
    return
  }

  let labels = resolve-assessio-labels(text.lang, text.region, custom-map: _assessio-custom-i18n-map.get())
  let expectations = expectations-state.get()
  let elective-expectations = elective-expectations-state.get()
  let elective-groups = elective-groups-state.get()
  let additional = additional-expectations-state.get()

  let max-points = _max-points-of(expectations, elective-expectations, elective-groups, additional)
  let grade-scale = _resolved-grade-scale(grading-system, scale, lang: text.lang)

  v(1em)
  block(width: 100%, breakable: false)[
    #align(center)[#text(weight: "bold")[#labels.grade_distribution_title]]

    #let table-data = _grade-cutoffs(max-points, grade-scale)

    #if grading-system == "points" and orientation == "horizontal" {
      // One row of grade points, one of thresholds, as on the NRW marking sheets;
      // the verbal grade is dropped to fit 16 columns on the page.
      let kurz(g) = if type(g) == str { g.split(" ").first() } else { g }
      set text(size: 9pt)
      align(center, table(
        columns: (auto,) + ((1fr,) * table-data.len()),
        align: center,
        stroke: 0.5pt,
        inset: 5pt,
        [*#labels.grade_points_header*], ..table-data.map(e => [*#kurz(e.grade)*]),
        [*#labels.at_least_header*], ..table-data.map(e => str(e.points)),
      ))
    } else if grading-system == "points" {
      // Four tables side by side fit the page only below the text size.
      set par(justify: false)
      set text(size: 9pt)
      grid(
        columns: (1fr, 1fr, 1fr, 1fr), column-gutter: 1em,
        ..(
          table-data.slice(0, 4),
          table-data.slice(4, 8),
          table-data.slice(8, 12),
          table-data.slice(12, 16),
        ).map(group => table(
          columns: (auto, auto),
          align: (left, center),
          stroke: 0.5pt,
          inset: 6pt,
          [*#labels.grade_points_header*], [*#labels.at_least_header*],
          ..group.map(e => (e.grade, str(e.points))).flatten(),
        ))
      )
    } else if orientation == "horizontal" {
      align(center)[
        #table(
          columns: (auto,) + ((auto,) * table-data.len()),
          align: center,
          stroke: 0.5pt,
          inset: 8pt,
          table.header([*#labels.grade_header*], ..table-data.map(e => e.grade)),
          [*#labels.at_least_header*], ..table-data.map(e => str(e.points)),
        )
      ]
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

#let show-grade-table(grading-system: "grades", scale: none, orientation: "vertical") = {
  _grade-config-state.update(_ => (grading_system: grading-system, scale: scale))
  _show-grade-table-impl(grading-system, scale, orientation)
}

// -- Rubric rendering for tools ------------------------------------------------
//
// Used by tools (classi) through a small wrapper document that includes the
// assessment with rendering suppressed and then calls one of these. Both mark
// the first rubric page with <assessio-rubric-start> (physical page number), so
// the tool can drop the assessment pages with `typst compile --pages N-`.

#let _mark-rubric-start() = {
  pagebreak(weak: true)
  context [#metadata(here().page()) <assessio-rubric-start>]
}

#let _resolve-render-config(grading-system, scale) = {
  let cfg = _grade-config-final(text.lang)
  (
    grading_system: if grading-system == auto { cfg.grading_system } else { grading-system },
    scale: if scale == auto { cfg.scale } else { _resolved-grade-scale(grading-system, scale, lang: text.lang) },
  )
}

/// Unfilled rubric (Erwartungshorizont) followed by the grade table.
#let render-blank-rubric(grading-system: auto, scale: auto, mode: "points", split-parts: false) = {
  set-assessio-render-suppressed(suppressed: false)
  _mark-rubric-start()
  context {
    let cfg = _resolve-render-config(grading-system, scale)
    show-rubric(mode: mode, split-parts: split-parts)
    _show-grade-table-impl(cfg.grading_system, cfg.scale, "vertical")
  }
}

/// One filled rubric per student. `students` is an array of dictionaries
/// `(name: str, scores: dictionary, grade: str or none)`; score keys are the
/// per-expectation keys from <assessio-manifest> ("2a.3", "elective_3.1",
/// "additional").
/// With duplex enabled, pad odd multi-page rubrics to an even page count.
#let render-student-rubrics(students, grading-system: auto, scale: auto, mode: "points", split-parts: false, duplex: false) = {
  set-assessio-render-suppressed(suppressed: false)
  _mark-rubric-start()
  context {
    let labels = resolve-assessio-labels(text.lang, text.region, custom-map: _assessio-custom-i18n-map.get())
    let cfg = _resolve-render-config(grading-system, scale)
    for (i, student) in students.enumerate() {
      if i > 0 { pagebreak() }
      if duplex { [#metadata(i) <assessio-student-start>] }
      let name = student.at("name", default: "")
      let scores = student.at("scores", default: (:))
      let grade = student.at("grade", default: none)
      block(width: 100%, below: 1em, text(size: 9pt)[#labels.page_name_label: #name])
      show-rubric(student-name: name, scores: scores, mode: mode, split-parts: split-parts)
      _show-grade-table-impl(cfg.grading_system, cfg.scale, "vertical")
      show-final-grade-signature(student-name: name, grade: grade)
      if duplex {
        // Query both endpoints from the same layout pass. Earlier padding
        // shifts both equally, even when the exam pages are later stripped.
        [#metadata(i) <assessio-student-end>]
        context {
          let starts = query(selector(<assessio-student-start>).before(here()))
          let ends = query(selector(<assessio-student-end>).before(here()))
          if starts.len() > 0 and ends.len() > 0 {
            let pages = ends.last().location().page() - starts.last().location().page() + 1
            if pages > 1 and calc.odd(pages) { pagebreak(); box() }
          }
        }
      }
    }
  }
}

// -- Load students ------------------------------------------------------------

// `csv-file` is a path (resolved relative to this package!) or the file's bytes,
// e.g. `read("students.tsv", encoding: none)` from your own document.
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
