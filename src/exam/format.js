// Small text helpers shared by the Exam Preparation views.

export function examDate(paper) {
  if (paper.session && paper.year) return `${paper.session} ${paper.year}`
  if (paper.year) return String(paper.year)
  return paper.session || 'Year not printed on paper'
}

// 1 -> "1st Sem", 2 -> "2nd Sem", 3 -> "3rd Sem", 4 -> "4th Sem"
export function semesterShort(number) {
  if (!number) return '—'
  const suffix = { 1: 'st', 2: 'nd', 3: 'rd' }[number % 100 > 10 && number % 100 < 14 ? 0 : number % 10] || 'th'
  return `${number}${suffix} Sem`
}

export function semesterName(number) {
  return number ? `BCA · ${semesterShort(number)}` : 'BCA'
}

export function plural(count, word) {
  return `${count} ${word}${count === 1 ? '' : 's'}`
}

// "Q12", "Q13 a)" for a question or one of its sub-questions.
export function questionLabel(question) {
  return question.part ? `Q${question.number} ${question.part}` : `Q${question.number}`
}
