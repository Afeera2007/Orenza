import { Component, useLayoutEffect, useRef } from 'react'

const paths = {
  quest: 'M3 6l6-3 6 3 6-3v15l-6 3-6-3-6 3z M9 3v15 M15 6v15',
  visual: 'M12 6v5 M5 15v-4h14v4 M9 3h6v4H9z M2 15h6v5H2z M16 15h6v5h-6z',
  search:'M16 10a6 6 0 1 1-12 0 6 6 0 1 1 12 0Zm-1 5 6 6', chevron:'m6 9 6 6 6-6',
  dashboard: 'M3 3h7v8H3z M14 3h7v5h-7z M3 15h7v6H3z M14 12h7v9h-7z',
  tutor: 'M12 2c0 6-4 10-10 10 6 0 10 4 10 10 0-6 4-10 10-10-6 0-10-4-10-10Z',
  book: 'M12 6c-3-2-6-2-10-2v15c4 0 7 0 10 2 3-2 6-2 10-2V4c-4 0-7 0-10 2Zm0 0v15',
  calendar: 'M3 6h18v15H3z M3 10h18 M7 3v5m10-5v5 M7 14h3m4 0h3',
  exam: 'M5 3h11l3 3v15H5z M15 3v5h4 M8 12h8m-8 4h6',
  group: 'M3 20v-2a5 5 0 0 1 10 0v2 M16 14a5 5 0 0 1 5 5 M12 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0Zm4-3a4 4 0 0 1 0 8',
  chart: 'M3 3v17h18 M7 16v-5m5 5V6m5 10V9',
  settings: 'M3 7h8m5 0h5 M3 17h3m5 0h10 M16 7a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0ZM11 17a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0Z',
  bell: 'M4 17c2-2 2-4 2-7a6 6 0 0 1 12 0c0 3 0 5 2 7H4Zm5 3a3 3 0 0 0 6 0',
  arrow: 'M4 12h15m-6-6 6 6-6 6', down: 'M12 3v16m-6-6 6 6 6-6',
  attach: 'm7 13 7-7a3 3 0 0 1 4 4l-8 8a5 5 0 0 1-7-7l9-9',
  camera: 'M3 7h4l2-3h6l2 3h4v13H3z M16 13a4 4 0 1 1-8 0 4 4 0 1 1 8 0Z',
  mic: 'M9 6a3 3 0 0 1 6 0v6a3 3 0 0 1-6 0z M5 11a7 7 0 0 0 14 0 M12 18v3m-4 0h8',
  menu: 'M3 6h18M3 12h18M3 18h18', close: 'm5 5 14 14M19 5 5 19',
  clock: 'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM12 6v6l4 2',
  check: 'm4 12 5 5L20 6',
  shield: 'M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z M9 12l2 2 4-4',
  megaphone: 'M3 10v4h4l7 4V6l-7 4H3z M17 9a4 4 0 0 1 0 6',
  bookmark: 'M6 3h12v18l-6-4-6 4z',
  print: 'M7 9V3h10v6 M7 17H4v-7h16v7h-3 M7 14h10v7H7z',
  star: 'M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1-4.4-4.3 6.1-.9z',
}
export function Icon({ name, size = 20 }) {
  return <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"><path d={paths[name]}/></svg>
}
export function Brand() {
  // Keep the full wordmark separate from the SVG fragment views used on account screens.
  return <img className="wordmark" src="/orenza-brand.svg?view=wordmark" alt="Orenza AI Tutor" width="116" height="40"/>
}
export function EntryBrand() {
  return <span className="entry-brand" role="img" aria-label="Orenza AI Tutor">
    <img className="entry-brand-mark" src="/orenza-brand.svg#mark" width="76" height="76" alt=""/>
    <img className="entry-brand-name" src="/orenza-brand.svg#name" width="100" height="42" alt=""/>
  </span>
}
export function StudyIntro({ imageSrc }) {
  return <aside className="entry-study-intro">
    <h2>Open a subject.<br/><em>Try a question.</em></h2>
    <p>Explore courses in My Learning and practise with examples and model answers.</p>
    {imageSrc && <img src={imageSrc} width="720" height="360" alt="" loading="lazy"/>}
  </aside>
}
export function PageHeading({ title, children, icon }) {
  return <header className="page-heading"><span className="heading-symbol"><Icon name={icon} size={26}/></span><div><h1>{title}</h1><p>{children}</p></div></header>
}
export function Loading({ children = 'Opening your workspace…' }) {
  return <div className="load-state" role="status"><i aria-hidden="true"/>{children}</div>
}
export class ErrorBoundary extends Component {
  state = { failed: false }
  static getDerivedStateFromError() { return { failed: true } }
  render() {
    if (this.state.failed) return <section className="recovery"><h1>This page couldn’t open.</h1><p>Reload to return to your workspace.</p><button className="studio-button" onClick={() => location.reload()}>Reload page</button></section>
    return this.props.children
  }
}

export function Dialog({ className, labelId, close, children }) {
  const ref = useRef(null)
  useLayoutEffect(() => {
    const node = ref.current
    const previous = document.activeElement
    node.showModal()
    return () => { node.close(); if (previous?.isConnected) previous.focus() }
  }, [])
  return <dialog ref={ref} className={className} aria-labelledby={labelId}
    onCancel={event => { event.preventDefault(); close() }}
    onClick={event => { if (event.target !== ref.current) return
      const box = ref.current.getBoundingClientRect()
      if (event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom) close()
    }}>{children}</dialog>
}
