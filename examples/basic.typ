#import "../lib.typ": *

#set text(lang: "en")
#set page(margin: 1.5cm)

#task-group("A", label: "Algebra")
#elective-group("G", label: "Geometry choices", counted-tasks: 1)

#task(1, group: "A")[
  Solve the quadratic equation $x^2 - 5x + 6 = 0$.
  #show-points(group: "A", task: 1)

  #expectation(points: 1, [Factors or transforms the equation correctly.])
  #expectation(points: 1, [States both solutions correctly.])
]

#task(2)[
  Evaluate the function values.

  #subtask("a")[
    Compute $f(2)$ for $f(x) = 3x - 1$.
    #show-points(part: "a")
    #expectation(points: 1, [Substitutes the value correctly.])
    #expectation(points: 1, [Gives the correct result.])
  ]

  #subtask("b")[
    Compute $f(-1)$ for $f(x) = 3x - 1$.
    #show-points(part: "b")
    #expectation(points: 1, [Substitutes the value correctly.])
    #expectation(points: 1, [Gives the correct result.])
  ]

  #show-points(task: 2)
]

#elective-task(3, group: "G")[
  Determine the area of a rectangle with side lengths $4$ cm and $7$ cm.
  #elective-show-points(group: "G", task: 3)

  #elective-expectation(points: 1, [Uses the area formula correctly.])
  #elective-expectation(points: 1, [Gives the correct area with unit.])
]

#elective-task(4, group: "G")[
  Determine the circumference of a circle with radius $3$ cm.
  #elective-show-points(group: "G", task: 4)

  #elective-expectation(points: 1, [Uses the circumference formula correctly.])
  #elective-expectation(points: 1, [Gives the correct result with unit.])
]

#additional-expectation(points: 1, [Works clearly and presents all relevant intermediate steps.])

#show-rubric()
#show-grade-table()
