import { useCallback, useEffect, useState } from 'react'
import { api } from '../lib/api.js'

// Loads one Exam Preparation endpoint. A null path loads nothing; reload() fetches the same path again.
export function useExamData(path) {
  const [state, setState] = useState({ path: null, data: null, error: '' })
  const [revision, setRevision] = useState(0)
  useEffect(() => {
    if (!path) return undefined
    let current = true
    api(path).then(data => { if (current) setState({ path, data, error: '' }) })
      .catch(error => { if (current) setState({ path, data: null, error: error.message }) })
    return () => { current = false }
  }, [path, revision])
  const fresh = state.path === path
  return {
    data: fresh ? state.data : null,
    error: fresh ? state.error : '',
    loading: Boolean(path) && !fresh,
    reload: useCallback(() => setRevision(value => value + 1), []),
  }
}

// Bookmark and "completed" switches for questions. Changes are kept here so every list updates at once.
export function useQuestionToggles({ onError, onSaved } = {}) {
  const [changes, setChanges] = useState({})
  const [busy, setBusy] = useState('')
  const apply = useCallback(question => ({ ...question, ...changes[question.id] }), [changes])
  async function toggle(question, field) {
    const value = !apply(question)[field]
    setBusy(question.id + field)
    try {
      await api(field === 'bookmarked' ? 'exam-preparation/bookmarks' : 'exam-preparation/progress', { questionId: question.id, [field]: value })
      setChanges(previous => ({ ...previous, [question.id]: { ...previous[question.id], [field]: value } }))
      onSaved?.(field)
    } catch (error) {
      onError?.(error.message)
    } finally {
      setBusy('')
    }
  }
  return { apply, toggle, busy }
}
