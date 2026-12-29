#let _resolve-i18n(map, lang, region) = {
  if type(map) != dictionary {
    return map
  }

  let value = map

  if "en" in map {
    if type(map.at("en")) != dictionary {
      value = map.at("en")
    } else {
      value = map.at("en").values().at(0, default: value)
    }
  }

  if lang == none {
    return value
  }

  if lang in map {
    if type(map.at(lang)) != dictionary {
      value = map.at(lang)
    } else {
      if region != none and lower(region) in map.at(lang) {
        value = map.at(lang).at(lower(region))
      } else {
        value = map.at(lang).values().at(0, default: value)
      }
    }
  }

  value
}

#let assessio-i18n(map) = context {
  _resolve-i18n(map, text.lang, text.region)
}
}

#let _merge-dictionaries(base, extra) = {
  if type(base) != dictionary or type(extra) != dictionary {
    return extra
  }

  let result = (:)

  for key in base.keys() {
    result.insert(key, base.at(key))
  }

  for key in extra.keys() {
    if key in result and type(result.at(key)) == dictionary and type(extra.at(key)) == dictionary {
      result.insert(key, _merge-dictionaries(result.at(key), extra.at(key)))
    } else {
      result.insert(key, extra.at(key))
    }
  }

  result
}

#let _assessio-custom-i18n-map = state("_assessio-custom-i18n-map", (:))

#let set-language(lang: "en", region: none) = {
  if region != none {
    set text(lang: lang, region: region)
  } else {
    set text(lang: lang)
  }
}

#let set-i18n-map(map) = context {
  _assessio-custom-i18n-map.update(old => _merge-dictionaries(old, map))
}

#let reset-i18n-map() = {
  _assessio-custom-i18n-map.update(_ => (:))
}

#let assessio-i18n-map = (
  task_group: (
    en: id => "Task group " + str(id),
    de: id => "Aufgabengruppe " + str(id),
  ),
  elective_group: (
    en: id => "Elective group " + str(id),
    de: id => "Wahlpflichtbereich " + str(id),
  ),
  task_heading: (
    en: "Task",
    de: "Aufgabe",
  ),
  elective_task_heading: (
    en: "Elective task",
    de: "Wahlpflichtaufgabe",
  ),
  alternative_expectation: (
    en: points => [Substantively correct alternative solution to the model answer (#points):
      #v(0.5em)
      #line(length: 100%, stroke: (dash: "dotted"))
      #v(0.5em)
      #line(length: 100%, stroke: (dash: "dotted"))
    ],
    de: points => [Sachlich richtige Lösungsalternative zur Modellloesung (#points):
      #v(0.5em)
      #line(length: 100%, stroke: (dash: "dotted"))
      #v(0.5em)
      #line(length: 100%, stroke: (dash: "dotted"))
    ],
  ),
  points_suffix: (
    en: "pts.",
    de: "Punkte",
  ),
  points_suffix_singular: (
    en: "pt.",
    de: "Punkt",
  ),
  bonus_suffix: (
    en: "bonus pts.",
    de: "Bonuspunkte",
  ),
  bonus_suffix_singular: (
    en: "bonus pt.",
    de: "Bonuspunkt",
  ),
  criterion_header: (
    en: "Criterion: The student ...",
    de: "Anforderung: Der Prüfling ...",
  ),
  points_header: (
    en: "Pts.",
    de: "Pkt.",
  ),
  score_header: (
    en: "Score",
    de: "Err.",
  ),
  total_label: (
    en: label => "Total " + label,
    de: label => "Summe " + label,
  ),
  rubric_title: (
    en: "Rubric",
    de: "Erwartungshorizont",
  ),
  solution_title: (
    en: "Model solution",
    de: "Modelllösung",
  ),
  task_label: (
    en: number => "Task " + str(number),
    de: number => "Aufgabe " + str(number),
  ),
  // Same wording as task_label: the rubric names a task like the task sheet does,
  // also inside a task-group. Kept as its own key so documents can still override it.
  grouped_task_label: (
    en: number => "Task " + str(number),
    de: number => "Aufgabe " + str(number),
  ),
  part_label: (
    en: part => "Part " + str(part) + ")",
    de: part => "Teilaufgabe " + str(part) + ")",
  ),
  elective_tasks_title: (
    en: "Elective tasks",
    de: "Wahlpflichtaufgaben",
  ),
  elective_task_label: (
    en: number => "Elective task " + str(number),
    de: number => "Wahlpflichtaufgabe " + str(number),
  ),
  counted_tasks_note: (
    en: (counted, total, max) => [Only #counted of #total tasks count, max. #max pts.],
    de: (counted, total, max) => [Es zählen #counted von #total Aufgaben, max. #max Pkt.],
  ),
  counted_score_note: (
    en: (counted, total) => [Enter the score for the counted tasks (#counted of #total):],
    de: (counted, total) => [Punktzahl der gewerteten Aufgaben (#counted von #total) eintragen:],
  ),
  additional_expectations_title: (
    en: "Additional expectations",
    de: "Zusätzliche Erwartungen",
  ),
  expectation_header: (
    en: "Expectation",
    de: "Erwartung",
  ),
  label_header: (
    en: "AFB",
    de: "AFB",
  ),
  total_additional_label: (
    en: "Total additional",
    de: "Summe Zusatz",
  ),
  grand_total_label: (
    en: "Grand total",
    de: "Summe insgesamt",
  ),
  final_grade_label: (
    en: "Final grade:",
    de: "Endnote:",
  ),
  guardian_signature_label: (
    en: "Parent/guardian signature:",
    de: "Unterschrift Erziehungsberechtigte/r:",
  ),
  page_name_label: (
    en: "Name",
    de: "Name",
  ),
  grade_distribution_title: (
    en: "Grade distribution",
    de: "Notenverteilung",
  ),
  grade_points_header: (
    en: "Grade points",
    de: "Notenpunkte",
  ),
  grade_header: (
    en: "Grade",
    de: "Note",
  ),
  at_least_header: (
    en: ">=",
    de: "≥",
  ),
)

#let resolve-assessio-labels(lang, region, custom-map: (:)) = {
  let map = _merge-dictionaries(assessio-i18n-map, custom-map)
  let label-header-map = if "label_header" in map {
    map.label_header
  } else if "afb_header" in map {
    map.afb_header
  } else {
    (en: "AFB", de: "AFB")
  }

  (
    task_group: _resolve-i18n(map.task_group, lang, region),
    elective_group: _resolve-i18n(map.elective_group, lang, region),
    task_heading: _resolve-i18n(map.task_heading, lang, region),
    elective_task_heading: _resolve-i18n(map.elective_task_heading, lang, region),
    alternative_expectation: _resolve-i18n(map.alternative_expectation, lang, region),
    points_suffix: _resolve-i18n(map.points_suffix, lang, region),
    points_suffix_singular: _resolve-i18n(map.points_suffix_singular, lang, region),
    bonus_suffix: _resolve-i18n(map.bonus_suffix, lang, region),
    bonus_suffix_singular: _resolve-i18n(map.bonus_suffix_singular, lang, region),
    criterion_header: _resolve-i18n(map.criterion_header, lang, region),
    points_header: _resolve-i18n(map.points_header, lang, region),
    score_header: _resolve-i18n(map.score_header, lang, region),
    total_label: _resolve-i18n(map.total_label, lang, region),
    rubric_title: _resolve-i18n(map.rubric_title, lang, region),
    solution_title: _resolve-i18n(map.at("solution_title", default: assessio-i18n-map.solution_title), lang, region),
    task_label: _resolve-i18n(map.task_label, lang, region),
    grouped_task_label: _resolve-i18n(map.grouped_task_label, lang, region),
    part_label: _resolve-i18n(map.part_label, lang, region),
    elective_tasks_title: _resolve-i18n(map.elective_tasks_title, lang, region),
    elective_task_label: _resolve-i18n(map.elective_task_label, lang, region),
    counted_tasks_note: _resolve-i18n(map.counted_tasks_note, lang, region),
    counted_score_note: _resolve-i18n(map.counted_score_note, lang, region),
    additional_expectations_title: _resolve-i18n(map.additional_expectations_title, lang, region),
    expectation_header: _resolve-i18n(map.expectation_header, lang, region),
    label_header: _resolve-i18n(label-header-map, lang, region),
    total_additional_label: _resolve-i18n(map.total_additional_label, lang, region),
    grand_total_label: _resolve-i18n(map.grand_total_label, lang, region),
    final_grade_label: _resolve-i18n(map.final_grade_label, lang, region),
    guardian_signature_label: _resolve-i18n(map.guardian_signature_label, lang, region),
    page_name_label: _resolve-i18n(map.page_name_label, lang, region),
    grade_distribution_title: _resolve-i18n(map.grade_distribution_title, lang, region),
    grade_points_header: _resolve-i18n(map.grade_points_header, lang, region),
    grade_header: _resolve-i18n(map.grade_header, lang, region),
    at_least_header: _resolve-i18n(map.at_least_header, lang, region),
  )
}

#let assessio-labels() = context {
  resolve-assessio-labels(text.lang, text.region, _assessio-custom-i18n-map.get())
}
