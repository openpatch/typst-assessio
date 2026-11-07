#import "../../lib.typ": *

#set text(lang: "de")

#let scale = (
  (grade: "1", min: 90),
  (grade: "2", min: 75),
  (grade: "3", min: 60),
  (grade: "4", min: 45),
  (grade: "5", min: 20),
  (grade: "6", min: 0),
)

#task(1)[
  Beispiel
  #expectation(points: 40, label: "AFB I", [Beschreibt das Verfahren korrekt.])
]

#show-grade-table(scale: scale, orientation: "horizontal")
