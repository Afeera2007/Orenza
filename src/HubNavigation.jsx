import { useEffect, useRef, useState } from 'react'
import { Icon } from './Interface.jsx'

import { hubs as defaultHubs } from './lib/navigation.js'

export default function HubNavigation({ active, open, hubs = defaultHubs }) {
  const [expanded, setExpanded] = useState('')
  const nav = useRef(null)
  const triggers = useRef({})

  useEffect(() => {
    if (!expanded) return
    function outside(event) {
      if (!nav.current?.contains(event.target)) setExpanded('')
    }
    document.addEventListener('pointerdown', outside)
    return () => document.removeEventListener('pointerdown', outside)
  }, [expanded])

  function navigate(page) {
    setExpanded('')
    open(page)
    document.getElementById('workspace-content')?.focus({ preventScroll: true })
  }

  return <nav className="hub-nav" aria-label="Main navigation" ref={nav}
    onBlur={event => { if (!event.currentTarget.contains(event.relatedTarget)) setExpanded('') }}
    onKeyDown={event => {
      if (event.key === 'Escape' && expanded) {
        event.preventDefault()
        triggers.current[expanded]?.focus()
        setExpanded('')
      }
    }}>
    {hubs.map(([title, icon, pages], index) => {
      const selected = pages.some(([page]) => page === active)
      const grouped = pages.length > 1
      return <div className={'hub-nav-item' + (title === 'Omni Mode' ? ' hub-omni' : '')} key={title}>
        <button ref={node => { triggers.current[title] = node }} className={selected ? 'is-active' : ''}
          aria-current={!grouped && selected ? 'page' : undefined}
          aria-expanded={grouped ? expanded === title : undefined} aria-controls={grouped ? `hub-menu-${index}` : undefined}
          onClick={() => grouped ? setExpanded(expanded === title ? '' : title) : navigate(pages[0][0])}>
          <Icon name={icon} size={18}/><span>{title}</span>{grouped && <i><Icon name="chevron" size={12}/></i>}
        </button>
        {grouped && <div id={`hub-menu-${index}`} className="hub-menu" hidden={expanded !== title}>
          {pages.map(([page, itemIcon]) => <button key={page} aria-current={active === page ? 'page' : undefined}
            onClick={() => navigate(page)}><Icon name={itemIcon} size={17}/>{page}</button>)}
        </div>}
      </div>
    })}
  </nav>
}
