import { Icon, PageHeading } from '../Interface.jsx'
import { features } from './config.js'
import './explore.css'

export function ExplorePage({ title, icon, description, action, children }) {
  return <div className="explore-page">
    <PageHeading title={title} icon={icon}>{description}</PageHeading>
    {action?.busy && <p className="ex-status" role="status">Working…</p>}
    {action?.error && <p className="ex-error" role="alert">{action.error}</p>}
    {children}
  </div>
}

export function SelectField({ label, value, options, onChange, ...props }) {
  return <label>{label}<select aria-label={label} value={value} onChange={event => onChange(event.target.value)} {...props}>
    {options.map(option => {
      const [value, title] = typeof option === 'string' ? [option, option] : option
      return <option key={value} value={value}>{title}</option>
    })}
  </select></label>
}

export function SubjectField({ value, onChange, courses, optional = false }) {
  return <SelectField label="Subject" value={value} onChange={onChange} required={!optional}
    options={[[ '', optional ? 'Any subject' : 'Choose a subject' ], ...courses.map(course => [course.id, course.title])]}/>
}

export function ResourceList({ title, list, selected, onOpen, onNew, onRemove, busy }) {
  return <aside className="ex-panel ex-stack">
    <h2>{title}</h2>
    {onNew && <button type="button" onClick={onNew}>New</button>}
    {list.error && <p role="alert">{list.error} <button onClick={list.refresh}>Retry</button></p>}
    {list.loading ? <p role="status">Loading saved items…</p> : list.items.length === 0 && <p>No saved items.</p>}
    <ul className="ex-list">{list.items.map(item => <li key={item.id} className={onRemove ? 'ex-removable' : undefined}>
      <button type="button" aria-pressed={selected === item.id} onClick={() => onOpen(item.id)}>{item.title}</button>
      {onRemove && <button type="button" className="ex-remove" disabled={busy} aria-label={`Remove ${item.title}`} title="Remove"
        onClick={() => onRemove(item)}>×</button>}</li>)}</ul>
    {(list.page > 0 || list.more) && <div className="ex-row">
      <button disabled={list.page === 0} onClick={() => list.setPage(list.page - 1)}>Back</button>
      <button disabled={!list.more} onClick={() => list.setPage(list.page + 1)}>More</button>
    </div>}
  </aside>
}

export function ExploreCards({ open, activity }) {
  return <section className="explore-page ex-panel ex-stack ex-showcase" aria-labelledby="orenza-showcase">
    <h2 id="orenza-showcase">Explore Orenza AI</h2>
    <div className="ex-card-grid">{features.map(([name, icon, detail, type]) => {
      const recent = activity?.activity.find(item => item.kind === type)
      return <button className={`ex-feature ex-feature-${type}`} key={name} onClick={() => open(name)}>
        <span className="ex-art"><Icon name={icon} size={30}/></span>
        <strong>{name}</strong><span>{detail}</span>
        {recent && <small>Recent · {recent.title}</small>}
        <span className="ex-card-link">Open {name} <Icon name="arrow" size={16}/></span>
      </button>
    })}</div>
  </section>
}

export function ExploreActivity({ activity, open }) {
  if (!activity) return null
  const entries = activity.activity.flatMap(item => {
    const feature = features.find(feature => feature[3] === item.kind)
    return feature ? [{ item, feature }] : []
  })
  return <section className="explore-page ex-panel ex-stack">
    <h2>Explore activity</h2>
    {entries.length ? <ul className="ex-list">{entries.map(({ item, feature: [name, icon] }) => {
      return <li key={item.kind + item.id}><button className="ex-history-button" onClick={() => open(name, null, { resource: item.id })}>
        <Icon name={icon} size={18}/><span>{item.title}<small>{name} · {new Date(item.updated).toLocaleDateString()}</small></span>
      </button></li>
    })}</ul> : <p>Omni journeys and Arena activity will appear here.</p>}
  </section>
}
