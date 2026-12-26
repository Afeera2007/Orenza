import { useEffect, useRef, useState } from 'react'
import { api } from '../lib/api.js'

export async function exploreApi(path, data) {
  const response = await api('explore/' + path, data, { headers: data ? { Prefer: 'respond-async' } : {} })
  if (!response.job) return response
  const deadline = Date.now() + 150000
  while (Date.now() < deadline) {
    await new Promise(resolve => setTimeout(resolve, 700))
    const status = await api('explore/jobs/' + response.job)
    if (status.state === 'done') return status.result
  }
  throw new Error('The background request is taking too long. Check your saved work before retrying.')
}

export function useAction() {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const locked = useRef(false)
  async function run(action) {
    if (locked.current) return
    locked.current = true
    setBusy(true)
    setError('')
    try {
      return await action()
    } catch (error) {
      setError(error.message)
    } finally {
      locked.current = false
      setBusy(false)
    }
  }
  return { busy, error, run }
}

export function useResourceList(kind) {
  const [page, setPage] = useState(0)
  const [state, setState] = useState({ items: [], more: false, error: '', loading: true })
  const [revision, setRevision] = useState(0)
  useEffect(() => {
    let active = true
    exploreApi(`resources/${kind}?page=${page}`).then(data => {
      if (active) setState({ ...data, loading: false, error: '' })
    }).catch(error => {
      if (active) setState({ items: [], more: false, loading: false, error: error.message })
    })
    return () => { active = false }
  }, [kind, page, revision])
  return { ...state, page, setPage, refresh: () => setRevision(value => value + 1) }
}

export async function linkSession(seed, mode, reference) {
  if (seed?.session) await exploreApi(`omni/${seed.session}/activity`, { mode, reference })
}

export function useExploreActivity(enabled) {
  const [data, setData] = useState(null)
  useEffect(() => {
    if (!enabled) return
    let active = true
    exploreApi('activity').then(result => { if (active) setData(result) }).catch(() => { if (active) setData(null) })
    return () => { active = false }
  }, [enabled])
  return data
}

