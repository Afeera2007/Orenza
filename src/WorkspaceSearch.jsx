import { useEffect, useRef, useState } from 'react'
import { Icon } from './Interface.jsx'

export default function WorkspaceSearch({ courses, pages, open }) {
  const [query, setQuery] = useState('')
  const [focused, setFocused] = useState(false)
  const input = useRef(null)
  const term = query.trim().toLowerCase()
  useEffect(() => {
    function shortcut(event) {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k' && !document.querySelector('dialog[open]')) {
        event.preventDefault()
        input.current?.focus()
      }
    }
    window.addEventListener('keydown', shortcut)
    return () => window.removeEventListener('keydown', shortcut)
  }, [])
  const results = [
    ...courses.map(c => ({name:c.title,detail:'Course',page:'My Learning',subject:c.id,icon:'book'})),
    ...pages.map(([page,icon]) => ({name:page,detail:'Workspace',page,icon})),
  ].filter(item => item.name.toLowerCase().includes(term))
  function select(item) {
    setQuery('')
    setFocused(false)
    input.current?.blur()
    open(item.page,item.subject)
  }
  return <form className="workspace-search" role="search" onSubmit={e => { e.preventDefault(); if (term && results[0]) select(results[0]) }}
    onBlur={e => { if (!e.currentTarget.contains(e.relatedTarget)) setFocused(false) }}
    onFocus={() => setFocused(true)} onKeyDown={e => { if(e.key === 'Escape') { setFocused(false); input.current?.focus() } }}>
    <Icon name="search" size={18}/><input ref={input} type="search" aria-label="Search courses and pages" aria-keyshortcuts="Control+K Meta+K" placeholder="Search courses and pages…" value={query} onChange={e => { setQuery(e.target.value); setFocused(true) }}/>
    <kbd aria-hidden="true">Ctrl K</kbd>
    {focused && term && <div className="search-results">{results.length ? results.map(item => <button type="button" key={item.detail+item.name} onClick={() => select(item)}><Icon name={item.icon} size={17}/><span>{item.name}</span><small>{item.detail}</small></button>) : <p role="status">No matching courses or pages.</p>}</div>}
  </form>
}
