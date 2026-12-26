import { PageHeading } from './Interface.jsx'
import { useState } from 'react'
import './StudyPlanner.css'
import { draftTaskId } from './lib/useStudyTasks.js'
import { api } from './lib/api.js'

function dateKey(date) { return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}` }
function duration(minutes) { return `${Math.floor(minutes / 60)}h ${String(minutes % 60).padStart(2, '0')}m` }
// Group planner courses by semester; courses without a semester come last.
function courseGroups(courses) {
  const groups = new Map()
  for (const course of courses) {
    const label = course.semester ? `Semester ${course.semester}` : 'Other courses'
    groups.set(label, [...(groups.get(label) || []), course])
  }
  return [...groups]
}
const subjects = { 'Computer Science': '</>', Mathematics: '∑', English: 'Aa', Science: '⚛', Other: '✦' }

export default function StudyPlanner({ tasks, subjects: availableSubjects = [], disabled = false, onSave, seed }) {
  const [today] = useState(() => new Date())
  const [selected, setSelected] = useState(() => dateKey(today))
  const [adding, setAdding] = useState(false)
  const [title, setTitle] = useState('')
  const [editing, setEditing] = useState(null)
  const [taskDate, setTaskDate] = useState('')
  const [priority, setPriority] = useState('Medium')
  const [goal, setGoal] = useState(seed?.topic || '')
  const [budget, setBudget] = useState(45)
  const [plan, setPlan] = useState([])
  const [planning, setPlanning] = useState(false)
  const [planError, setPlanError] = useState('')
  const [subject, setSubject] = useState('')
  const [time, setTime] = useState('09:00')
  const [minutes, setMinutes] = useState(30)
  const selectedDate = new Date(selected + 'T12:00:00')
  function moveWeek(offset) {
    const day = new Date(selectedDate)
    day.setDate(day.getDate() + 7 * offset)
    setSelected(dateKey(day))
  }
  const week = Array.from({ length: 7 }, (_, index) => { const day = new Date(selectedDate); day.setDate(day.getDate() - (day.getDay() + 6) % 7 + index); return day })
  const daily = tasks.filter(task => (task.date || dateKey(today)) === selected).sort((a, b) => (a.time || '09:00').localeCompare(b.time || '09:00'))
  const done = daily.filter(task => task.done)
  const planned = daily.reduce((total, task) => total + (Number(task.minutes) || 30), 0)
  const studied = done.reduce((total, task) => total + (Number(task.minutes) || 30), 0)
  const percent = daily.length ? Math.round(done.length / daily.length * 100) : 0
  const timePercent = planned ? Math.round(studied / planned * 100) : 0
  function openForm(task) {
    setEditing(task?.id || null)
    setTitle(task?.title || '')
    setSubject(task?.subjectId || '')
    setTaskDate(task?.date || selected)
    setTime(task?.time || '09:00')
    setMinutes(task?.minutes || 30)
    setPriority(task?.priority || 'Medium')
    setAdding(true)
  }
  async function generatePlan(event) {
    event.preventDefault()
    setPlanning(true)
    setPlanError('')
    setPlan([])
    try {
      const { tasks: suggestions } = await api('study/plan', { goal: goal.trim(), minutes: Number(budget) })
      setPlan(suggestions)
    } catch (error) { setPlanError(error.message) }
    finally { setPlanning(false) }
  }
  async function savePlan() {
    let start = 9 * 60
    const added = plan.map(task => {
      const plannedTime = String(Math.floor(start / 60)).padStart(2, '0') + ':' + String(start % 60).padStart(2, '0')
      start += task.minutes
      return { ...task, id: draftTaskId(), date: selected, time: plannedTime, done: false }
    })
    if (await onSave([...tasks, ...added])) setPlan([])
  }
  async function add(event) {
    event.preventDefault()
    if (!title.trim() || disabled) return
    const selectedSubject = availableSubjects.find(item => item.id === Number(subject))
    const fields = { title: title.trim(), subjectId: selectedSubject?.id ?? null, subject: selectedSubject?.name || 'General Study',
      time, minutes: Number(minutes), date: taskDate, priority }
    const next = editing ? tasks.map(task => task.id === editing ? { ...task, ...fields } : task) :
      [...tasks, { ...fields, id: draftTaskId(), done: false }]
    if (await onSave(next)) { setSelected(taskDate); setAdding(false) }
  }
  return <div className="planner-page">
    <PageHeading icon="calendar" title="Study Planner">Schedule study time and track the tasks you complete.</PageHeading>
    <div className="planner-summary">{[['▣', selected === dateKey(today) ? 'Today’s Tasks' : 'Selected Day’s Tasks', `${done.length}/${daily.length}`, 'Tasks completed'], ['◷', 'Study Time', duration(studied), planned ? `of ${duration(planned)} planned · tick tasks to count them` : 'No study time planned for this day'], ['◴', 'Daily Goal', `${percent}%`, 'Task completion']].map(([icon, label, value, caption]) => <section className="planner-summary-card" key={label}><span className="planner-icon" aria-hidden="true">{icon}</span><div><h2>{label}</h2><strong>{value}</strong><p>{caption}</p></div></section>)}</div>
    <section className="planner-panel"><div className="planner-section-heading"><h2>Weekly Schedule</h2><div className="week-controls"><button className="planner-week-reset" aria-label="Previous week" onClick={() => moveWeek(-1)}>←</button><button className="planner-week-reset" onClick={() => setSelected(dateKey(today))}>This week</button><button className="planner-week-reset" aria-label="Next week" onClick={() => moveWeek(1)}>→</button></div></div><p className="week-range">{week[0].toLocaleDateString(undefined,{month:"short",day:"numeric",year:"numeric"})} – {week[6].toLocaleDateString(undefined,{month:"short",day:"numeric"})}</p><div className="planner-week">{week.map(day => <button key={dateKey(day)} aria-label={day.toLocaleDateString(undefined, { weekday: 'long', month: 'long', day: 'numeric' })} aria-pressed={selected === dateKey(day)} className={selected === dateKey(day) ? 'selected-day' : ''} onClick={() => setSelected(dateKey(day))}><span>{day.toLocaleDateString(undefined, { weekday: 'short' })}</span><strong>{day.getDate()}</strong><i aria-hidden="true"/></button>)}</div></section>
    <section className="planner-panel"><div className="planner-section-heading"><h2>{selected === dateKey(today) ? 'Today’s Study Tasks' : new Date(`${selected}T12:00:00`).toLocaleDateString(undefined, { weekday: 'long', month: 'short', day: 'numeric' })}</h2><button className="planner-add" disabled={disabled} onClick={() => adding ? setAdding(false) : openForm()} aria-expanded={adding}>{adding ? 'Cancel' : '+ Add Task'}</button></div>
      {adding && <form className="planner-add-form" onSubmit={add}><label className="planner-title-field">Task name<input disabled={disabled} autoFocus value={title} onChange={event => setTitle(event.target.value)} maxLength={150} placeholder="e.g. Revise computer networks" required/></label><label>Course<select disabled={disabled} value={subject} onChange={event => setSubject(event.target.value)}><option value="">General Study</option>{courseGroups(availableSubjects).map(([label, items]) => <optgroup key={label} label={label}>{items.map(item => <option value={item.id} key={item.id}>{item.name}</option>)}</optgroup>)}</select></label><label>Date<input disabled={disabled} type="date" required value={taskDate} onChange={event => setTaskDate(event.target.value)}/></label><label>Priority<select disabled={disabled} value={priority} onChange={event => setPriority(event.target.value)}>{['Low', 'Medium', 'High'].map(value => <option key={value}>{value}</option>)}</select></label><label>Start time<input disabled={disabled} type="time" required value={time} onChange={event => setTime(event.target.value)}/></label><label>Duration (minutes)<input disabled={disabled} type="number" min="5" max="480" step="5" required value={minutes} onChange={event => setMinutes(event.target.value)}/></label><button className="planner-add" disabled={disabled}>{disabled ? 'Please wait…' : 'Save task'}</button></form>}
      <div className="planner-task-list">{daily.length ? daily.map(task => <article className={`planner-task ${task.done ? 'planner-task-complete' : ''}`} key={task.id}><label className="planner-checkbox"><span className="dash-sr">Mark {task.title} {task.done ? 'incomplete' : 'complete'}</span><input disabled={disabled} type="checkbox" checked={task.done} onChange={() => onSave(tasks.map(item => item.id === task.id ? { ...item, done: !item.done } : item))}/></label><span className="planner-icon task-subject-icon" aria-hidden="true">{subjects[task.subject] || '✦'}</span><div className="planner-task-detail"><span>{task.subject || 'General study'}</span><h3>{task.title}</h3><p>{new Date(`${selected}T${task.time || '09:00'}`).toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' })}<i/> {task.minutes || 30} min <i/> {task.priority} priority</p></div><span className={`planner-task-status ${task.done ? 'completed' : ''}`}>{task.done ? 'Completed' : 'Pending'}</span><button disabled={disabled} className="planner-edit" aria-label={`Edit ${task.title}`} onClick={() => openForm(task)}>Edit</button><button disabled={disabled} className="planner-delete" aria-label={`Delete ${task.title}`} onClick={() => onSave(tasks.filter(item => item.id !== task.id))}>×</button></article>) : <div className="planner-no-tasks"><span aria-hidden="true">▦</span><h3>A little planning goes a long way.</h3><p>No tasks scheduled for this day. Add a task to get started.</p></div>}</div>
    </section>
    <section className="planner-panel planner-daily-goal"><div className="planner-section-heading"><h2>Daily Study Goal</h2><strong>{timePercent}%</strong></div><div className="planner-goal-caption"><span>{duration(studied)} completed</span><span>{duration(planned)} planned</span></div><div className="planner-goal-track" role="progressbar" aria-label="Daily study time completed" aria-valuenow={timePercent} aria-valuemin={0} aria-valuemax={100}><span style={{ width: `${timePercent}%` }}/></div></section>
    <section className="planner-panel"><div className="planner-section-heading"><h2>AI study plan</h2></div>
      <form className="planner-add-form" onSubmit={generatePlan}><label className="planner-title-field">Study goal<input value={goal} maxLength={300} required onChange={event => setGoal(event.target.value)}/></label>
        <label>Available minutes<input type="number" min="15" max="240" step="5" value={budget} onChange={event => setBudget(event.target.value)} required/></label>
        <button className="planner-add" disabled={planning || !goal.trim()}>{planning ? 'Planning…' : 'Suggest tasks'}</button></form>
      {planError && <p role="alert">{planError}</p>}
      {plan.length > 0 && <div className="planner-proposal"><ul>{plan.map((task, index) => <li key={index}>{task.title} · {task.minutes} min · {task.priority} priority</li>)}</ul>
        <button className="planner-add" disabled={disabled || planning} onClick={savePlan}>Add to {selected} from 09:00</button></div>}
    </section>
    <p className="planner-storage-note">Saved to your account and available on your other devices. Study time is based on completed tasks’ planned durations.</p>
  </div>
}
