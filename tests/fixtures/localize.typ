#import "../../lib.typ": *

#set text(lang: "de")

#task(1)[
  Test
  #show-points(task: 1)
  #expectation(points: 1, [Richtig.])
]

#show-rubric()
#show-grade-table(grading-system: "points")
