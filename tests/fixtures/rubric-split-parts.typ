#import "../../lib.typ": *

#set text(lang: "en")

#task(1)[
  #subtask("a")[
    First part
    #expectation(points: 2, label: "I", [Names the first thing.])
    #expectation(points: 3, label: "II", [Explains the second thing.])
  ]
  #subtask("b")[
    Second part
    #expectation(points: 4, label: "III", [Judges the third thing.])
  ]
]

#task(2)[
  Without parts
  #expectation(points: 1, label: "I", [Does the only thing.])
]

#show-rubric(mode: "all", split-parts: true, scores: ("1a.1": 1.5, "1a.2": 3, "1b.3": 2, "2.4": 1))
