export const features = [
  ['Knowledge Arena', 'group', 'Practise solo or compete in a private quiz room.', 'arena'],
  ['Omni Mode', 'tutor', 'Work through one topic across connected study tools.', 'omni'],
]

export const difficultyOptions = ['Mixed', 'Easy', 'Medium', 'Hard']

export function downloadText(filename, content, type = 'text/plain;charset=utf-8') {
  const objectUrl = URL.createObjectURL(new Blob([content], { type }))
  const link = document.createElement('a')
  link.href = objectUrl
  link.download = filename
  link.click()
  setTimeout(() => URL.revokeObjectURL(objectUrl), 1000)
}
