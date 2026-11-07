#import "../../lib.typ": *

#set text(lang: "de")

#let school-scale = (
  (grade: "sehr gut", min: 92),
  (grade: "gut", min: 79),
  (grade: "befriedigend", min: 64),
  (grade: "ausreichend", min: 50),
  (grade: "mangelhaft", min: 25),
  (grade: "ungenügend", min: 0),
)

#task(1)[#expectation(points: 37, [Test.])]
#assessio-export(scale: school-scale, lang: "de")
#show-grade-table(scale: school-scale)

#pagebreak()
#show-grade-table(grading-system: "points")
