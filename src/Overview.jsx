import { useEffect, useState } from 'react'
import { Icon, Loading } from './Interface.jsx'
import { api } from './lib/api.js'
import CourseCover from './CourseCover.jsx'
import './Overview.css'

const shortcuts = [
  ['tutor','AI Tutor','AI Tutor'],
  ['check','Quiz','Quiz'],
  ['calendar','Study Planner','Study Planner'],
]
function SectionTitle({children, action, onClick}) {
  return <div className="hub-section-title"><h2>{children}</h2>{action && <button onClick={onClick}>{action}<Icon name="arrow" size={15}/></button>}</div>
}
// Notices posted by an administrator; the dashboard works the same when there are none or they fail to load.
function Announcements() {
  const [items, setItems] = useState([])
  useEffect(() => {
    let current = true
    api('announcements').then(data => { if (current) setItems(data.announcements) }).catch(() => {})
    return () => { current = false }
  }, [])
  if (!items.length) return null
  return <section className="announcements" aria-label="Announcements">
    {items.map(item => <article key={item.id}><Icon name="megaphone" size={20}/><div>
      <strong>{item.title}</strong><p>{item.body}</p>
      <small>{new Date(item.created).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })}</small>
    </div></article>)}
  </section>
}

export default function Overview({ user, planner, courses, learning, error, retry, open }) {
  const completed = planner.tasks.filter(task => task.done)
  const next = planner.tasks.filter(task => !task.done).sort((a,b) => a.date.localeCompare(b.date) || a.time.localeCompare(b.time)).slice(0,3)
  const percent = planner.tasks.length ? Math.round(completed.length * 100 / planner.tasks.length) : 0
  const attempts = learning?.progress.reduce((sum,item) => sum + item.attempts,0)
  const courseName = id => courses.find(c => c.id === id)?.title || id
  const recentCourse = courses.find(c => c.id === learning?.recent?.[0]?.courseId)
  const enrolledCourse = courses.find(c => learning?.enrolled.includes(c.id))
  const resumedModule = learning?.lessons?.[0]
  const nextCourse = courses.find(course => course.id === resumedModule?.courseId) || recentCourse || enrolledCourse || courses[0]
  const nextModule = resumedModule?.courseId === nextCourse?.id ? resumedModule?.number : undefined
  const quizRecord = learning?.progress.find(item => item.id === nextCourse?.id)
  return <div className="overview">
    <section className="campus-hero"><img className="campus-hero-image" src="/orenza-study-robot-1440.jpg"
      srcSet="/orenza-study-robot-720.jpg 720w, /orenza-study-robot-1440.jpg 1440w" sizes="(max-width: 650px) 100vw, 73vw"
      width="1440" height="720" alt="" fetchPriority="high"/>
      <div className="campus-hero-copy"><p className="hero-greeting">Welcome back, {user.name.split(' ')[0]}</p>
        <h1>Your study<br/><em>workspace.</em></h1>
        <p>{next.length ? `Next up: ${next[0].title}` : 'Start with a course, a question, or a topic you want to understand.'}</p>
        <div className="hero-actions"><button className="lime-button" onClick={() => open('My Learning', nextCourse?.id, { module: nextModule })}>Continue learning</button></div>
      </div>
    </section>
    {error && <div className="dash-notice" role="alert">{error}<button onClick={retry}>Retry learning data</button></div>}
    <Announcements/>
    <div className="hub-shortcuts">{shortcuts.map(([icon,title,page]) => <button key={page} onClick={() => open(page)}>
      <Icon name={icon} size={23}/><strong>{title}</strong></button>)}</div>
    <div className="hub-columns"><div className="course-lane">
      <section><SectionTitle action="View all" onClick={() => open('My Learning')}>Featured courses</SectionTitle>
        <div className="featured-grid">{courses.slice(0,3).map(course => <button key={course.id} className="catalog-tile" onClick={() => open('My Learning',course.id)}>
          <CourseCover courseId={course.id} eager/>
          <span className="tile-copy"><strong>{course.title}</strong><small>{course.description}</small><span className="tile-link"><span>{learning?.enrolled.includes(course.id) ? 'Enrolled' : 'Open course'}</span><i><Icon name="arrow" size={16}/></i></span></span>
        </button>)}</div>{!courses.length && !error && <Loading>Loading courses…</Loading>}
      </section>
      {nextCourse && <section><SectionTitle action="My learning" onClick={() => open('My Learning')}>{resumedModule || recentCourse || enrolledCourse ? 'Continue learning' : 'Start your first course'}</SectionTitle>
        <div className="continue-course"><CourseCover courseId={nextCourse.id}/><div><h3>{nextCourse.title}</h3><p>{quizRecord ? quizRecord.correct + ' correct out of ' + quizRecord.attempts + ' quiz attempts' : 'Basic to advanced modules'}</p></div><button className="violet-button" onClick={() => open('My Learning',nextCourse.id, { module: nextModule })}>Open course <Icon name="arrow" size={15}/></button></div>
      </section>}
      <section className="hub-panel"><SectionTitle action="Analytics" onClick={() => open('Progress & Analytics')}>Recent activity</SectionTitle>
        {learning?.recent?.length ? <ul className="hub-list">{learning.recent.map((item,index) => <li key={index}><Icon name="exam"/><div><strong>{courseName(item.courseId)}</strong><small>Practice quiz · {item.correct ? 'Correct answer' : 'Attempt saved'} · {item.date}</small></div></li>)}</ul>
          : learning && <p>Your quiz attempts appear here when you finish a practice question.</p>}
        {completed.length > 0 && <p className="activity-summary">Completed tasks · {completed.slice(-3).map(task => task.title).join(' · ')}</p>}
      </section>
    </div><aside className="insight-lane" aria-label="Your study overview">
      <section className="hub-panel progress-panel"><h2>Your progress</h2><div className="task-ring" style={{'--progress':percent + '%'}}><div><strong>{planner.ready ? percent+'%' : '—'}</strong><small>Tasks complete</small></div></div>
        <ul className="progress-key">{[['check','Completed tasks',planner.ready ? completed.length : '—'],['book','Enrolled courses',learning?.enrolled.length ?? '—'],['chart','Quiz attempts',attempts ?? '—']].map(([icon,label,value]) => <li key={label}><span><Icon name={icon} size={15}/></span>{label}<strong>{value}</strong></li>)}</ul>
        <button className="progress-link" onClick={() => open('Progress & Analytics')}>View learning analytics</button>
      </section>
      <section className="hub-panel"><SectionTitle action="Planner" onClick={() => open('Study Planner')}>Upcoming tasks</SectionTitle>
        {!planner.ready ? <p>Waiting for your study plan.</p> : next.length ? <ul className="hub-list">{next.map(task => <li key={task.id}><Icon name="calendar"/><div><strong>{task.title}</strong><small>{task.date} · {task.time}</small></div></li>)}</ul> : <p>Add a task in your planner to see it here.</p>}
      </section>
    </aside></div>
  </div>
}
