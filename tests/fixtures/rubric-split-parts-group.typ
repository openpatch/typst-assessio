#import "../../lib.typ": *

#set text(lang: "en")

#task-group("A", label: "Part A")
#task-group("B", label: "Part B")

#task(1, group: "A")[
  #subtask("a")[#expectation(points: 1, [Does a.])]
  #subtask("b")[#expectation(points: 1, [Does b.])]
]

#task(2, group: "B")[
  #subtask("a")[#expectation(points: 2, [Does c.])]
  #subtask("b")[#expectation(points: 2, [Does d.])]
]

#show-rubric(split-parts: ("B",))
