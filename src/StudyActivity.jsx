import { useEffect, useState } from 'react'
import { api } from './lib/api.js'
import './ProgressAnalytics.css'

const dayKey = date => `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
const hoursText = value => `${Number(value.toFixed(1))}h`
const weeks = [[0, 'This Week'], [-1, 'Last Week'], [-2, '2 Weeks Ago'], [-3, '3 Weeks Ago']]

const pad = value => String(value).padStart(2, '0')
function countdown(ms) {
  const seconds = Math.max(0, Math.floor(ms / 1000))
  return `${pad(Math.floor(seconds / 3600))}:${pad(Math.floor(seconds / 60) % 60)}:${pad(seconds % 60)}`
}

// Snapchat-style streak: it ends when 24 hours pass without a study activity.
function StreakCard() {
  const [streak, setStreak] = useState(null)
  const [error, setError] = useState('')
  const [skew, setSkew] = useState(0)
  const [clock, setClock] = useState(() => Date.now())
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    let current = true
    api('streak').then(data => {
      if (!current) return
      setSkew(data.streak.now - Date.now())
      setStreak(data.streak)
      setError('')
    }).catch(err => { if (current) setError(err.message) })
    return () => { current = false }
  }, [attempt])
  useEffect(() => {
    const timer = setInterval(() => setClock(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [])
  const left = streak?.deadline ? streak.deadline - (clock + skew) : null
  const expired = left !== null && left <= 0
  useEffect(() => {
    // When the timer runs out, ask the server for the ended streak.
    if (!expired) return
    const timer = setTimeout(() => setAttempt(value => value + 1), 1500)
    return () => clearTimeout(timer)
  }, [expired])
  const alive = left !== null && left > 0
  const urgent = alive && left < 3 * 60 * 60 * 1000
  const days = alive ? streak.current : 0
  const actions = 'Completing a My Learning topic, a planner task or a practice quiz counts.'
  return <section className={`pa-panel pa-streak${alive ? ' is-alive' : ''}${urgent ? ' is-urgent' : ''}`} aria-labelledby="streak-title">
    <h2 id="streak-title">Study Streak</h2>
    {error ? <p role="alert">{error} <button type="button" onClick={() => setAttempt(value => value + 1)}>Try again</button></p>
      : !streak ? <p role="status">Loading your streak…</p> : <>
        <div className="pa-streak-count">
          <span className="pa-streak-flame" aria-hidden="true">{alive ? '🔥' : '🩶'}</span>
          <strong>{days}</strong><span>{days === 1 ? 'day' : 'days'}</span>
        </div>
        {alive ? <div className="pa-streak-timer" role="timer" aria-live="off">
          <span aria-hidden="true">{urgent ? '⌛' : '⏳'}</span>
          <div><strong>{countdown(left)}</strong><span>{urgent ? 'Hurry! Study now or your streak breaks.' : 'left to keep your streak'}</span></div>
        </div> : null}
        <p>{alive ? `${streak.studiedToday ? 'You studied today. ' : ''}Study again before the timer ends. ${actions}`
          : streak.lost ? `Your ${streak.lost}-day streak ended after 24 hours without study. ${actions.replace('counts', 'starts a new one')}`
            : `Start your streak today. ${actions}`}</p>
        <p className="pa-streak-best">Best streak: {streak.best} {streak.best === 1 ? 'day' : 'days'}</p>
      </>}
  </section>
}

// Weekly planned-versus-completed study time and study streaks, from the learner's own tasks.
export default function StudyActivity({ tasks }) {
  const [today] = useState(() => new Date())
  const [weekOffset, setWeekOffset] = useState(0)
  const [selectedDay, setSelectedDay] = useState(null)
  const monday = new Date(today.getFullYear(), today.getMonth(), today.getDate() - (today.getDay() + 6) % 7 + weekOffset * 7)
  const days = Array.from({ length: 7 }, (_, index) => { const date = new Date(monday); date.setDate(date.getDate() + index); return date })
  const minutes = (date, onlyDone) => tasks.filter(task => task.date === dayKey(date) && (!onlyDone || task.done))
    .reduce((sum, task) => sum + (Number(task.minutes) || 30), 0) / 60
  const planned = days.map(date => minutes(date, false))
  const completed = days.map(date => minutes(date, true))
  // Leave headroom above the tallest bar so its label stays inside the chart.
  const max = Math.max(4, Math.ceil(Math.max(...planned) * 1.2 / 2) * 2)
  const totalPlanned = planned.reduce((sum, value) => sum + value, 0)
  const totalCompleted = completed.reduce((sum, value) => sum + value, 0)
  const weekLabel = weeks.find(([value]) => value === weekOffset)[1].toLowerCase()
  return <>
    <section className="pa-panel pa-activity">
      <div className="pa-heading"><h2>Weekly Learning Activity</h2>
        <label><span className="dash-sr">Select activity week</span><select value={weekOffset} onChange={event => { setWeekOffset(Number(event.target.value)); setSelectedDay(null) }}>
          {weeks.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select></label>
      </div>
      <p className="pa-activity-total"><strong>{hoursText(totalCompleted)}</strong> studied of <strong>{hoursText(totalPlanned)}</strong> planned {weekLabel}</p>
      <div className="pa-legend" aria-hidden="true"><span className="pa-legend-done">Completed</span><span className="pa-legend-planned">Planned</span></div>
      <div className="pa-chart" role="group" aria-label={`Study hours ${weekLabel}: ${days.map((day, index) => `${day.toLocaleDateString('en', { weekday: 'long' })} ${hoursText(completed[index])} completed of ${hoursText(planned[index])} planned`).join(', ')}`}>
        <div className="pa-axis" aria-hidden="true">{[max, max * .75, max * .5, max * .25, 0].map(value => <span key={value}>{Number(value.toFixed(1))}</span>)}</div>
        <div className="pa-plot"><div className="pa-gridlines" aria-hidden="true">{Array.from({ length: 5 }, (_, i) => <i key={i}/>)}</div>
          <div className="pa-columns">{days.map((date, index) => <button className="pa-column" key={dayKey(date)} aria-pressed={selectedDay === index}
            aria-label={`${date.toLocaleDateString(undefined, { weekday: 'long' })}: ${hoursText(completed[index])} completed of ${hoursText(planned[index])} planned`}
            onClick={() => setSelectedDay(index)}>
            <div className="pa-bar-space">
              {planned[index] > 0 && <div className="pa-bar-planned" style={{ height: `${planned[index] / max * 100}%` }}>
                <div className="pa-bar" style={{ height: `${completed[index] / planned[index] * 100}%` }}/>
                <span>{Number(completed[index].toFixed(1))}/{hoursText(planned[index])}</span>
              </div>}
            </div>
            <span className={`pa-day${dayKey(date) === dayKey(today) ? ' pa-today' : ''}`}>{date.toLocaleDateString('en', { weekday: 'short' })}</span>
          </button>)}</div>
        </div>
      </div>
      {selectedDay !== null && <p role="status">{days[selectedDay].toLocaleDateString(undefined, { weekday: 'long', month: 'short', day: 'numeric' })} · {Math.round(completed[selectedDay] * 60)} of {Math.round(planned[selectedDay] * 60)} planned minutes completed</p>}
      {!totalPlanned && <p className="pa-empty">No study tasks were scheduled {weekLabel}. Add tasks in Study Planner to fill this chart.</p>}
    </section>
    <StreakCard/>
  </>
}
