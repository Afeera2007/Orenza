export const hubs = [
  ['Home', 'dashboard', [['Dashboard', 'dashboard']]],
  ['Learn', 'book', [['My Learning', 'book'], ['AI Tutor', 'tutor']]],
  ['Practice', 'exam', [['Quiz', 'check'], ['Exam Preparation', 'exam'], ['Knowledge Arena', 'group']]],
  ['Workspace', 'calendar', [['Study Planner', 'calendar'], ['Group Studies', 'group']]],
  ['Journey', 'quest', [['Progress & Analytics', 'chart']]],
  ['Omni Mode', 'tutor', [['Omni Mode', 'tutor']]],
]

// Shown only to administrators; the server checks the role on every admin request as well.
export const adminHub = ['Admin', 'shield', [['Admin', 'shield']]]

export function workspacePageKey(user) {
  return `orenza-page-${user.id ?? user.email}`
}
