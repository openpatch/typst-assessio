#import "../../lib.typ": *

#set text(lang: "de")

#task-group("A", label: "Algebra")
#elective-group("W", label: [Wahlteil], counted-tasks: 1)

#task(1, group: "A", title: [Gleichungen])[
  Löse.
  #expectation(points: 2, id: "q1-method", label: [AFB I], [Formt $x^2 = 4$ korrekt um.])
  #expectation(points: 1, ["Lösung" angegeben, $1/2$ geprüft.])
  #alternative-expectation(task: 1)
]

#task(2)[
  #subtask("a")[
    #expectation(points: 1.5, [Teil a])
  ]
  #subtask("b")[
    #expectation(points: 2, [Teil b])
  ]
]

#elective-task(3, group: "W")[
  #elective-expectation(points: 3, id: "w3", [Wahl drei])
]
#elective-task(4, group: "W")[
  #elective-expectation(points: 2, [Wahl vier])
]

#additional-expectation(points: 1, [Darstellung])

#show-rubric()
#show-grade-table(scale: ((grade: "X", min: 77), (grade: "Y", min: 0)))
