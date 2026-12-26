import { Dialog, PageHeading } from './Interface.jsx'
import { useEffect, useState } from 'react'
import { api } from './lib/api.js'
import './GroupStudies.css'

function Icon({ type = 'books' }) {
  return <span className={`gs-icon gs-icon-${type}`} aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">{type === 'plus' ? <path d="M12 5v14M5 12h14"/> : type === 'link' ? <><path d="m10 14 4-4M9 7l3-3a5 5 0 0 1 7 7l-3 3M15 17l-3 3a5 5 0 0 1-7-7l3-3"/></> : type === 'search' ? <><circle cx="10" cy="10" r="6"/><path d="m15 15 5 5"/></> : type === 'chat' ? <><path d="M20 11a8 8 0 0 1-8 8H5l-3 2 1-7a8 8 0 1 1 17-3Z"/><path d="M8 8h7M8 12h5"/></> : type === 'people' ? <><circle cx="8" cy="7" r="3"/><circle cx="17" cy="7" r="3"/><path d="M2 21v-5a5 5 0 0 1 10 0v5M15 12a5 5 0 0 1 7 4v5"/></> : <><path d="M4 4h5v15H4zM10 6h5v15h-5zM16 3h4v15h-4z"/><path d="M5 7h3M11 9h3M17 6h2"/></>}</svg></span>
}
export default function GroupStudies() {
  const [{ groups, catalog, sessions }, setGroups] = useState({ groups: [], catalog: [], sessions: [] })
  const [busy, setBusy] = useState(false)
  const [loadAttempt, setLoadAttempt] = useState(0)
  const [modal, setModal] = useState(null)
  const [message, setMessage] = useState('')
  const [query, setQuery] = useState('')
  const [browsing, setBrowsing] = useState(false)
  const [detail, setDetail] = useState(null)
  const [resources, setResources] = useState(null)
  const [sharing, setSharing] = useState(false)
  const [resourceError, setResourceError] = useState('')
  const groupId = detail?.id
  useEffect(() => {
    let current = true
    api('groups').then(data => { if (current) setGroups(data) })
      .catch(error => { if (current) setMessage(error.message) })
    return () => { current = false }
  }, [loadAttempt])

  useEffect(() => {
    if (!groupId) return
    let active = true
    api(`groups/${groupId}/resources`).then(result => { if (active) setResources(result) })
      .catch(error => { if (active) setResourceError(error.message) })
    return () => { active = false }
  }, [groupId])

  async function updateGroup(path, values) {
    setSharing(true)
    setResourceError('')
    try {
      setResources(await api(`groups/${groupId}/${path}`, values))
      return true
    } catch (error) {
      setResourceError(error.message)
      return false
    } finally { setSharing(false) }
  }

  async function share(event) {
    event.preventDefault()
    const form = event.currentTarget
    if (await updateGroup('resources', Object.fromEntries(new FormData(form)))) form.reset()
  }

  async function save(action, values) {
    if (busy) return
    setBusy(true)
    setMessage('')
    try {
      setGroups(await api('groups/' + action, values))
      setModal(null)
      setDetail(null)
      setMessage({create: 'Study group created.', join: 'Study group joined.', session: 'Session scheduled.'}[action])
    } catch (error) {
      setMessage(error.message)
    } finally {
      setBusy(false)
    }
  }

  function submit(event) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    if (modal === 'create') save('create', { name: form.get('name'), subject: form.get('subject'), public: form.has('public') })
    else save('join', { code: form.get('code') })
  }
  function schedule(event) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const startsAt = new Date(form.get('startsAt'))
    if (!Number.isFinite(startsAt.getTime())) {
      setMessage('Choose a valid start time.')
      return
    }
    save('session', { id: detail.id, title: form.get('title'), startsAt: startsAt.toISOString() })
  }
  const visible = catalog.filter(group => `${group.name} ${group.subject}`.toLowerCase().includes(query.toLowerCase()))
  return <div className="gs-page">
    <PageHeading icon="group" title="Group Studies">Create a group, invite classmates and schedule a study session.</PageHeading>
    <div className="gs-actions">{[['plus', 'Create New Group', 'Start your own study group', () => { setMessage(''); setModal('create') }], ['link', 'Join with Code', 'Enter a group invitation code', () => { setMessage(''); setModal('join') }], ['search', 'Browse Groups', 'Find groups that interest you', () => setBrowsing(value => !value)]].map(([icon, title, caption, action]) => <button key={title} onClick={action}><Icon type={icon}/><span><strong>{title}</strong><small>{caption}</small></span></button>)}</div>
    {message && <div className="gs-message" role="status">{message}<button onClick={() => setMessage('')} aria-label="Dismiss message">×</button></div>}
    <section className="gs-popular"><div className="gs-heading"><div><h2>Popular Study Groups</h2><p>Join students learning together</p></div><button onClick={() => setBrowsing(value => !value)}>{browsing ? 'Close browse' : 'View All →'}</button></div>
      {browsing && <label className="gs-search">Find your next study group<input autoFocus type="search" value={query} onChange={event => setQuery(event.target.value)} placeholder="Search by name or subject…"/></label>}
      <div className="gs-grid">{visible.map(group => <article className="gs-card" key={group.id}><div className="gs-card-top"><Icon/><span className="gs-active">Active</span></div><h3>{group.name}</h3><p className="gs-subject">{group.subject}</p><p className="gs-members">♙ {group.members} members</p><button className="gs-primary" disabled={busy || groups.some(item => item.id === group.id)} onClick={() => save('join', { id: group.id })}>{groups.some(item => item.id === group.id) ? 'Joined ✓' : 'Join Group'}</button></article>)}</div>{!visible.length && <p className="gs-empty">{query ? 'No matching groups.' : 'No public groups yet.'}</p>}
    </section>
    <div className="gs-bottom"><section className="gs-panel"><div className="gs-heading"><div><h2>My Groups</h2><p>Groups you are currently part of</p></div><button onClick={() => { setMessage(''); setModal('create') }}>Create group →</button></div><div className="gs-list">{groups.length === 0 && <p>Join or create a group to get started.</p>}{groups.map(group => <button className="gs-row" key={group.id} onClick={() => { setResourceError(''); setResources(null); setDetail(group) }}><Icon type={group.icon}/><span className="gs-row-info"><strong>{group.name}</strong><small>{group.members} members</small></span><span className="gs-tags">{[group.subject, ...(group.tags || [])].map(tag => <span key={tag}>{tag}</span>)}</span><span className="gs-arrow">›</span></button>)}</div></section>
      <section className="gs-panel"><div className="gs-heading"><h2>Upcoming Study Sessions</h2></div>
        {sessions.length ? <ul>{sessions.map(session => <li key={session.id}><strong>{session.title}</strong> · {session.groupName} · <time dateTime={session.startsAt}>{new Date(session.startsAt).toLocaleString()}</time></li>)}</ul> : <p>Open one of your groups to schedule a session.</p>}
      </section>
    </div>
    <button className="gs-primary" type="button" onClick={() => setLoadAttempt(value => value + 1)}>Refresh groups</button>
    {(modal || detail) && <Dialog className="gs-dialog" labelId="gs-dialog-title" close={() => { setModal(null); setDetail(null) }}><button className="gs-close" aria-label="Close dialog" onClick={() => { setModal(null); setDetail(null) }}>×</button><div onClick={event => event.stopPropagation()}><h2 id="gs-dialog-title">{detail ? detail.name : modal === 'create' ? 'Create New Group' : 'Join with Code'}</h2>{detail ? <><p>{detail.subject} · {detail.members} members</p><p>Invitation code: <strong>{detail.code}</strong></p><form onSubmit={schedule}><label>Session title<input name="title" required maxLength={100}/></label><label>Start time<input name="startsAt" type="datetime-local" required/></label>{message && <p role="status">{message}</p>}<button className="gs-primary" disabled={busy}>Schedule session</button></form>
      <section className="group-resources"><h3>Members</h3>
        {resourceError && <p role="alert">{resourceError}</p>}
        {resources && <ul>{resources.members.map(member => <li key={member.id}>{member.name}{member.owner ? ' · Owner' : detail.owner && <button type="button" disabled={sharing} onClick={() => { if (window.confirm('Remove this member from the group?')) updateGroup('members/remove', { userId: member.id }) }}>Remove</button>}</li>)}</ul>}
        <h3>Shared links</h3>{resources?.links.length ? <ul>{resources.links.map(link => <li key={link.id}><a href={link.url} target="_blank" rel="noreferrer">{link.title}</a></li>)}</ul> : <p>No shared links yet.</p>}
        <form onSubmit={share}><label>Link title<input name="title" required maxLength={100}/></label><label>HTTPS link<input name="url" type="url" required maxLength={700}/></label><button className="gs-primary" disabled={sharing}>Share link</button></form>
      </section></> : <form onSubmit={submit}>{modal === 'create' ? <><label>Group name<input name="name" autoFocus required maxLength={80} placeholder="e.g. Weekend Study Club"/></label><label>Subject<input name="subject" required maxLength={40} placeholder="e.g. Computer Science"/></label><label><span><input type="checkbox" name="public" style={{ width: "auto" }}/> List in public groups</span></label></> : <><label>Invitation code<input name="code" autoFocus required maxLength={16} placeholder="Enter group code"/></label></>}{message && <p role="status">{message}</p>}<button className="gs-primary" disabled={busy}>{modal === 'create' ? 'Create Group' : 'Join Group'}</button></form>}</div></Dialog>}
  </div>
}
