// -- Grade scales -------------------------------------------------------------

#let scales = (
  default: (
    points: (
      (grade: "15 (very good +)", min: 95),
      (grade: "14 (very good)", min: 90),
      (grade: "13 (very good -)", min: 85),
      (grade: "12 (good +)", min: 80),
      (grade: "11 (good)", min: 75),
      (grade: "10 (good -)", min: 70),
      (grade: "9 (satisfactory +)", min: 65),
      (grade: "8 (satisfactory)", min: 60),
      (grade: "7 (satisfactory -)", min: 55),
      (grade: "6 (sufficient +)", min: 50),
      (grade: "5 (sufficient)", min: 45),
      (grade: "4 (sufficient -)", min: 40),
      (grade: "3 (poor +)", min: 33),
      (grade: "2 (poor)", min: 27),
      (grade: "1 (poor -)", min: 20),
      (grade: "0 (insufficient)", min: 0),
    ),
    grades: (
      (grade: "very good", min: 87),
      (grade: "good", min: 73),
      (grade: "satisfactory", min: 59),
      (grade: "sufficient", min: 45),
      (grade: "poor", min: 18),
      (grade: "insufficient", min: 0),
    ),
  ),
  germany: (
    nrw: (
      points: (
        (grade: "15 (sehr gut +)", min: 95),
        (grade: "14 (sehr gut)", min: 90),
        (grade: "13 (sehr gut -)", min: 85),
        (grade: "12 (gut +)", min: 80),
        (grade: "11 (gut)", min: 75),
        (grade: "10 (gut -)", min: 70),
        (grade: "9 (befriedigend +)", min: 65),
        (grade: "8 (befriedigend)", min: 60),
        (grade: "7 (befriedigend -)", min: 55),
        (grade: "6 (ausreichend +)", min: 50),
        (grade: "5 (ausreichend)", min: 45),
        (grade: "4 (ausreichend -)", min: 40),
        (grade: "3 (mangelhaft +)", min: 33),
        (grade: "2 (mangelhaft)", min: 27),
        (grade: "1 (mangelhaft -)", min: 20),
        (grade: "0 (ungenügend)", min: 0),
      ),
      grades: (
        (grade: "sehr gut", min: 87),
        (grade: "gut", min: 73),
        (grade: "befriedigend", min: 59),
        (grade: "ausreichend", min: 45),
        (grade: "mangelhaft", min: 18),
        (grade: "ungenügend", min: 0),
      ),
    ),
  ),
)

#let standard-grade-points-scale = scales.default.points
#let standard-grade-scale = scales.default.grades
#let german-grade-points-scale = scales.germany.nrw.points
#let german-grade-scale = scales.germany.nrw.grades
