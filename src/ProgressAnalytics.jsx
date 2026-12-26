import { PageHeading } from './Interface.jsx'
import { useState } from 'react'
import StudyActivity from './StudyActivity.jsx'
import './ProgressAnalytics.css'

const dayKey = date => `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`
function Badge({ type = 'chart' }) {
  return <span className="pa-badge" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">{type === 'clock' ? <><circle cx="12" cy="12" r="8"/><path d="M12 7v5l3 2"/></> : type === 'score' ? <><circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4"/><path d="m10 12 2 2 4-5"/></> : type === 'computer' ? <><rect x="3" y="4" width="18" height="13" rx="2"/><path d="M8 21h8M12 17v4M6 14h12"/></> : type === 'book' ? <><path d="M12 5v15M3 4h5a4 4 0 0 1 4 2 4 4 0 0 1 4-2h5v15h-5a4 4 0 0 0-4 2 4 4 0 0 0-4-2H3Z"/></> : <><rect x="4" y="4" width="16" height="16" rx="2"/><path d="M8 16V9M12 16V7M16 16v-5"/></>}</svg></span>
}
export default function ProgressAnalytics({ tasks, learning, courses, open, error, retry }) {
  const [today] = useState(() => new Date())
  const attempts = learning?.progress.reduce((sum, item) => sum + item.attempts, 0)
  const correct = learning?.progress.reduce((sum, item) => sum + item.correct, 0)
  const modulesCompleted = learning?.lessons?.filter(item => item.completed).length ?? 0
  const quizResults = (learning?.progress || []).map(item => ({
    ...item, percent: Math.round(item.correct * 100 / item.attempts),
    title: courses.find(course => course.id === item.id)?.title || item.id,
  })).sort((a, b) => a.percent - b.percent)
  const monday = new Date(today.getFullYear(), today.getMonth(), today.getDate() - (today.getDay() + 6) % 7)
  const days = Array.from({ length: 7 }, (_, index) => { const date = new Date(monday); date.setDate(date.getDate() + index); return date })
  const completed = tasks.filter(task => task.done)
  const hours = days.map(date => completed.filter(task => task.date === dayKey(date)).reduce((sum, task) => sum + (Number(task.minutes) || 30), 0) / 60)
  const subjects = [...new Set(tasks.map(task => task.subject || 'General Study'))].map(subject => { const matching = tasks.filter(task => (task.subject || 'General Study') === subject); return [subject, Math.round(matching.filter(task => task.done).length / matching.length * 100)] })
  const percent = tasks.length ? Math.round(completed.length / tasks.length * 100) : 0
  return <div className="pa-page">
    <PageHeading icon="chart" title="Progress & Analytics">Explore your study time, subject progress and saved quiz results.</PageHeading>
    {error && <div className="dash-notice" role="alert">{error}<button onClick={retry}>Retry quiz results</button></div>}
    <div className="pa-summary">
      <section className="pa-stat"><Badge type="book"/><div><h2>Tasks Completed</h2><strong>{completed.length} / {tasks.length}</strong><p>{percent}% completed</p></div></section>
      <section className="pa-stat"><Badge type="clock"/><div><h2>Study Time</h2><strong>{hours.reduce((sum, value) => sum + value, 0).toFixed(1)} h</strong><p>Completed this week</p></div></section>
      <section className="pa-stat"><Badge type="score"/><div><h2>Average Score</h2><strong>{attempts ? Math.round(correct * 100 / attempts) + '%' : '—'}</strong><p>{attempts ? correct + ' correct from ' + attempts + ' attempts' : learning ? 'No scored quizzes yet' : 'Awaiting quiz results'}</p></div></section>
      <section className="pa-stat"><Badge type="book"/><div><h2>Topics completed</h2><strong>{learning ? modulesCompleted : '—'}</strong><p>My Learning syllabus</p></div></section>
    </div>
    <StudyActivity tasks={tasks}/>
    <section className="pa-panel pa-subjects">
      <div className="pa-heading"><h2>Course quiz performance</h2></div>
      {quizResults.length ? quizResults.map(item => <div className="pa-subject" key={item.id}>
        <span className="pa-subject-name">{item.title}</span><div className="pa-track" role="progressbar"
          aria-label={`${item.title} quiz accuracy`} aria-valuenow={item.percent} aria-valuemin={0} aria-valuemax={100}>
          <span style={{ width: `${item.percent}%` }}/></div><strong>{item.percent}%</strong>
        <button className="pa-review" onClick={() => open('Quiz', item.id, { subject: item.id })}>{item.percent < 100 ? 'Review subject' : 'Practise again'}</button>
      </div>) : <p>Submit a practice quiz to see which courses could use more practice.</p>}
    </section>
    <section className="pa-panel pa-subjects"><div className="pa-heading"><h2>Subject-wise Progress</h2></div>{subjects.length ? subjects.map(([subject, progress], index) => <div className="pa-subject" key={subject}><Badge type={index === 0 ? 'computer' : index === 1 ? 'chart' : 'book'}/><span className="pa-subject-name">{subject}</span><div className="pa-track" role="progressbar" aria-label={`${subject} task completion`} aria-valuenow={progress} aria-valuemin={0} aria-valuemax={100}><span style={{ width: `${progress}%` }}/></div><strong>{progress}%</strong></div>) : <p className="pa-empty">Add subjects in Study Planner to start tracking your progress.</p>}</section>
    <p className="pa-caption">Based on your saved study tasks, quiz results and course progress. Study time uses each completed task’s planned duration.</p>
  </div>
}
