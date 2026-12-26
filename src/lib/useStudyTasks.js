import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from './api.js'

export function draftTaskId() { return `draft-${Date.now()}-${Math.random().toString(36).slice(2)}` }

export default function useStudyTasks(user) {
  const key = `orenza-study-tasks-${user.id || user.email}`
  const [tasks, setTasks] = useState([])
  const [subjects, setSubjects] = useState([])
  const [loading, setLoading] = useState(true)
  const [ready, setReady] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [localTasks, setLocalTasks] = useState(() => {
    try { const saved = JSON.parse(localStorage.getItem(key) || '[]'); return Array.isArray(saved) ? saved.filter(item => item && typeof item.title === 'string' && typeof item.done === 'boolean') : [] } catch { return [] }
  })
  const locked = useRef(false)
  const generation = useRef(0)
  const mounted = useRef(false)
  const fetchTasks = useCallback(() => {
    if (locked.current) return
    const request = ++generation.current
    const current = () => mounted.current && request === generation.current
    return api('study/tasks').then(data => {
      if (!current()) return
      setTasks(data.tasks)
      setSubjects(data.subjects)
      setReady(true)
    }).catch(err => {
      if (current()) { setError(err.message); setReady(false) }
    }).finally(() => { if (current()) setLoading(false) })
  }, [])
  const load = useCallback(() => {
    if (locked.current) return
    setLoading(true)
    setError('')
    return fetchTasks()
  }, [fetchTasks])
  useEffect(() => {
    mounted.current = true
    fetchTasks()
    const refresh = () => { if (document.visibilityState === 'visible') load() }
    window.addEventListener('focus', refresh)
    document.addEventListener('visibilitychange', refresh)
    return () => { mounted.current = false; window.removeEventListener('focus', refresh); document.removeEventListener('visibilitychange', refresh) }
  }, [load, fetchTasks])

  async function mutate(changes) {
    if (locked.current || !ready || loading) return false
    locked.current = true; ++generation.current; setSaving(true); setError(''); setMessage('')
    try {
      const data = await api('study/tasks/save', changes)
      if (mounted.current) { setTasks(data.tasks); setMessage('Study tasks saved to your account.') }
      return data
    } catch (err) { if (mounted.current) setError(err.message); return false }
    finally { locked.current = false; if (mounted.current) setSaving(false) }
  }
  async function save(next) {
    const previous = new Map(tasks.map(item => [item.id, item]))
    const ids = new Set(next.map(item => item.id))
    const editable = ['title', 'subjectId', 'date', 'time', 'minutes', 'priority']
    const update = next.flatMap(item => {
      const prior = previous.get(item.id)
      if (!prior) return []
      const changed = editable.some(key => item[key] !== prior[key])
      const completion = item.done !== prior.done
      return changed || completion ? [{ id: item.id, ...(changed && { edit: item }), ...(completion && { done: item.done }) }] : []
    })
    const changes = {
      create: next.filter(item => !previous.has(item.id)),
      update,
      delete: tasks.filter(item => !ids.has(item.id)).map(item => item.id),
    }
    if (!changes.create.length && !changes.update.length && !changes.delete.length) return true
    return Boolean(await mutate(changes))
  }
  async function importLocal() {
    // Import at most 50 per click; keep the originals if the server rejects them.
    const batch = localTasks.slice(0, 50)
    const today = new Date()
    const day = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(today.getDate()).padStart(2, '0')}`
    const result = await mutate({ import: true, create: batch.map(item => ({ ...item, date: item.date || day, time: item.time || '09:00', minutes: Number(item.minutes) || 30 })) })
    if (!result) return
    const remaining = localTasks.slice(batch.length)
    setLocalTasks(remaining)
    try { if (remaining.length) localStorage.setItem(key, JSON.stringify(remaining)); else localStorage.removeItem(key) } catch { /* Server import is complete; originals remain safe if storage is unavailable. */ }
    setMessage(`Imported ${result.inserted} tasks; skipped ${result.skipped} matching tasks. Subjects outside the catalog are kept in the task title.`)
  }
  return { tasks, subjects, loading, saving, ready, error, message, clearMessage: () => setMessage(''), save, load, localTasks, importLocal }
}
