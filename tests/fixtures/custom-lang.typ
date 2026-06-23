#import "../../lib.typ": *

#set text(lang: "fr")
#set-i18n-map((
  rubric_title: (fr: "Barème"),
  task_heading: (fr: "Exercice"),
  total_label: (fr: label => "Total " + label),
  counted_tasks_note: (fr: (counted, total, max) => [Compter #counted de #total exercices, max. #max pts.]),
  counted_score_note: (fr: (counted, total) => [Entrer le score retenu (#counted sur #total):]),
))

#task(1)[
  Test
  #show-points(task: 1)
  #expectation(points: 1, [Correct.])
]

#show-rubric()
#show-grade-table()
