#import "../../lib.typ": *

#set text(lang: "de")

#task-group("A", label: "Prüfungsteil A")
#task-group("B", label: "Prüfungsteil B")

#task(1, group: "A")[
  Ohne Teile
  #expectation(points: 2, label: "I", [Löst die Gleichung.])
  #solution[$x = 2$]
]

#task(2, group: "B")[
  #subtask("a")[
    Erster Teil
    #expectation(points: 2, label: "I", [Nennt etwas.])
    #solution[Erste Lösung.]
  ]
  #subtask("b")[
    Zweiter Teil
    #expectation(points: 3, label: "II", [Erklärt etwas.])
    #solution[#solution-steps(
      [Zweite Lösung mit $f'(x) = 0$.],
      none,
      solution-item(1, [Schritt eins]),
      solution-result[Ergebnis zwei],
    )]
  ]
]

#elective-group("W", label: "Wahlteil")
#elective-task(3, group: "W")[
  Wahlaufgabe
  #elective-expectation(points: 1, label: "I", [Tut etwas.])
  #solution[Wahllösung.]
]

#task(4)[
  Ohne Gruppe
  #expectation(points: 1, label: "I", [Tut etwas.])
  #solution[Lösung ohne Gruppe.]
]

#pagebreak()
#show-solution()
