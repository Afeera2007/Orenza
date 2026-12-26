import { Dialog, PageHeading } from './Interface.jsx'
import { useEffect, useRef, useState } from 'react'
import { api } from './lib/api.js'
import CourseCover from './CourseCover.jsx'
import './MyLearning.css'

// One request per topic, shared by every view: a lesson that is not stored yet is written once by the AI.
const lessonRequests = new Map()
function requestLesson(courseId, number) {
  const key = `${courseId}:${number}`
  if (!lessonRequests.has(key)) {
    const path = `learning/courses/${courseId}/lessons/${number}`
    const request = api(path).then(({ lesson }) => lesson || api(`${path}/generate`, {}).then(data => data.lesson))
    request.catch(() => lessonRequests.delete(key))
    lessonRequests.set(key, request)
  }
  return lessonRequests.get(key)
}

const paragraphs = value => value.split(/\n\s*\n/).map(part => part.trim()).filter(Boolean)
const courseDays = course => course.phases?.at(-1)?.days.split(/[–-]/).at(-1)

function Syllabus({ course, completed, nextTopic, onSelect, busy }) {
  return <ol className="syllabus">{course.phases.map(phase => {
    const topics = course.modules.filter(module => module.phase === phase.number)
    const done = topics.filter(module => completed.has(module.number)).length
    return <li key={phase.number} className="syllabus-phase">
      <details open={!nextTopic || nextTopic.phase === phase.number}>
        <summary>
          <span className="syllabus-phase-title"><span>Phase {phase.number}</span><strong>{phase.title}</strong></span>
          <span className="syllabus-phase-meta">Days {phase.days} · {phase.level}</span>
          <span className="syllabus-phase-progress" aria-label={`${done} of ${topics.length} topics complete`}>{done}/{topics.length}</span>
        </summary>
        <ol className="syllabus-topics">{topics.map(module => {
          const finished = completed.has(module.number)
          return <li key={module.number}>
            <button type="button" disabled={busy} className={finished ? 'is-complete' : module === nextTopic ? 'is-next' : ''}
              onClick={event => onSelect(event, module)}>
              <span className="syllabus-index" aria-hidden="true">{finished ? '✓' : course.modules.indexOf(module) + 1}</span>
              <strong>{module.title}</strong>
              {finished ? <span>Completed</span> : module === nextTopic && <span>Up next</span>}
            </button>
          </li>
        })}</ol>
      </details>
    </li>
  })}</ol>
}

function CheckQuestion({ check }) {
  const [chosen, setChosen] = useState(null)
  const answered = chosen !== null
  return <section className="lesson-check">
    <h3>Check your understanding</h3>
    <p>{check.question}</p>
    <div className="lesson-check-options">{check.options.map((option, index) => <button key={option} type="button" disabled={answered}
      aria-pressed={chosen === index} className={answered && index === check.answer ? 'is-correct' : chosen === index ? 'is-wrong' : ''}
      onClick={() => setChosen(index)}>{option}</button>)}</div>
    {answered && <div role="status">
      <p><strong>{chosen === check.answer ? 'Correct.' : `Not quite. The answer is “${check.options[check.answer]}”.`}</strong> {check.explanation}</p>
      {chosen !== check.answer && <button type="button" className="lesson-check-retry" onClick={() => setChosen(null)}>Try again</button>}
    </div>}
  </section>
}

function LessonContent({ lesson }) {
  return <div className="course-module-content">
    {lesson.definition && <section className="lesson-definition"><h3>Definition</h3><p>{lesson.definition}</p></section>}
    {lesson.overview && <section><h3>Explanation</h3>{paragraphs(lesson.overview).map(text => <p key={text}>{text}</p>)}</section>}
    {lesson.keyPoints && <section><h3>Key points</h3><ul className="lesson-points">{lesson.keyPoints.map(point => <li key={point}>{point}</li>)}</ul></section>}
    {lesson.example && <section><h3>Worked example</h3><pre><code>{lesson.example}</code></pre>{lesson.exampleNote && <p>{lesson.exampleNote}</p>}</section>}
    {lesson.application && <section><h3>Where it is used</h3><p>{lesson.application}</p></section>}
    {lesson.commonMistake && <section><h3>Common mistake</h3><p>{lesson.commonMistake}</p></section>}
    {lesson.examPoints && <section><h3>Examination points</h3><p>{lesson.examPoints}</p></section>}
    {lesson.exercise && <section><h3>Try it</h3><p>{lesson.exercise.prompt}</p>
      {lesson.exercise.hint && <details><summary>Show hint</summary><p>{lesson.exercise.hint}</p></details>}
      <details><summary>Show solution</summary><p className="lesson-solution">{lesson.exercise.solution}</p></details>
    </section>}
    {lesson.check && <CheckQuestion check={lesson.check}/>}
    {lesson.assessment && <section className="lesson-assessment"><h3>Think about it</h3><p>{lesson.assessment.question}</p>
      <details><summary>Show answer</summary><p>{lesson.assessment.answer}</p></details>
    </section>}
    {lesson.summary && <section className="lesson-summary"><h3>Quick revision</h3><p>{lesson.summary}</p></section>}
    {lesson.questions && <section><h3>Practice questions</h3><div className="course-practice">
      {lesson.questions.map(({ marks, question, answer, example }) => <details key={question}>
        <summary>{question} <small>({marks} marks)</small></summary>
        <p><strong>Model answer</strong> {answer}</p>
        {example && <pre><code>{example}</code></pre>}
      </details>)}
    </div></section>}
  </div>
}

function Lesson({ courseId, topic }) {
  const [state, setState] = useState({ lesson: null, error: '' })
  const [attempt, setAttempt] = useState(0)
  // The parent keys this component by topic, so a new topic always starts from the loading state.
  useEffect(() => {
    let current = true
    requestLesson(courseId, topic.number)
      .then(lesson => { if (current) setState({ lesson, error: '' }) })
      .catch(error => { if (current) setState({ lesson: null, error: error.message }) })
    return () => { current = false }
  }, [courseId, topic.number, attempt])
  if (state.error) return <div className="lesson-status" role="alert"><p>{state.error}</p>
    <button type="button" onClick={() => { setState({ lesson: null, error: '' }); setAttempt(value => value + 1) }}>Try again</button></div>
  if (!state.lesson) return <div className="lesson-status" role="status"><i aria-hidden="true"/>
    <p>Preparing this lesson… The first time anyone opens a topic, Orenza writes the lesson. This can take up to a minute.</p></div>
  return <LessonContent lesson={state.lesson}/>
}

export default function MyLearning({ initialCourse, open }) {
  const [enrolled, setEnrolled] = useState(null)
  const [moduleProgress, setModuleProgress] = useState([])
  const [moduleError, setModuleError] = useState('')
  const [savingModule, setSavingModule] = useState(false)
  const [courses, setCourses] = useState([])
  const [loading, setLoading] = useState(true)
  const [loadAttempt, setLoadAttempt] = useState(0)
  const [requestBusy, setRequestBusy] = useState(false)
  const operation = useRef(0)
  const dialogHeading = useRef(null)
  const [guide, setGuide] = useState(null)
  const [activeModule, setActiveModule] = useState(null)
  const [enrolledOnly, setEnrolledOnly] = useState(false)
  const [semester, setSemester] = useState('all')
  const [search, setSearch] = useState('')
  const [message, setMessage] = useState('')
  useEffect(() => {
    let current = true
    api('learning/courses').then(data => {
      if (current) setCourses(data.courses)
    }).catch(error => {
      if (current) setMessage(error.message)
    }).finally(() => {
      if (current) setLoading(false)
    })
    api('learning/progress').then(data => {
      if (current) { setEnrolled(data.enrolled); setModuleProgress(data.lessons) }
    }).catch(error => { if (current) setMessage(error.message) })
    return () => { current = false }
  }, [loadAttempt])

  useEffect(() => {
    if (!initialCourse) return
    let current = true
    api('learning/courses/' + initialCourse.id).then(({course}) => {
      if (current) {
        setGuide(course)
        setActiveModule(course.modules.find(module => module.number === initialCourse.module) || null)
      }
    })
      .catch(err => { if (current) setMessage(err.message) })
    return () => { current = false }
  }, [initialCourse])

  useEffect(() => {
    if (guide) dialogHeading.current?.focus({ preventScroll: true })
  }, [guide, activeModule])

  function closeLearning() {
    operation.current += 1
    setGuide(null)
    setActiveModule(null)
    setModuleError('')
    setRequestBusy(false)
  }

  async function openCourse(id) {
    const request = ++operation.current
    setRequestBusy(true)
    setMessage('')
    try {
      const { course } = await api(`learning/courses/${id}`)
      if (request !== operation.current) return
      setActiveModule(null)
      setGuide(course)
    } catch (error) {
      if (request === operation.current) setMessage(error.message)
    } finally {
      if (request === operation.current) setRequestBusy(false)
    }
  }

  function navigateModule(event, module) {
    event.currentTarget.closest('.learning-dialog').scrollTop = 0
    setActiveModule(module)
    setModuleError('')
    if (module) saveModule(module, {})
  }

  async function saveModule(module, update) {
    if (savingModule || !guide) return false
    setSavingModule(true)
    setModuleError('')
    try {
      const { lesson: saved } = await api(`learning/courses/${guide.id}/lessons/${module.number}`, update)
      setModuleProgress(previous => [saved, ...previous.filter(item => item.courseId !== saved.courseId || item.number !== saved.number)])
      return true
    } catch (error) {
      setModuleError(error.message)
      return false
    } finally {
      setSavingModule(false)
    }
  }

  async function completeAndContinue(event, next) {
    const dialog = event.currentTarget.closest('.learning-dialog')
    if (!await saveModule(activeModule, { completed: true })) return
    dialog.scrollTop = 0
    setActiveModule(next)
    if (next) saveModule(next, {})
  }

  async function enroll(courseId) {
    setRequestBusy(true)
    try {
      await api(`learning/courses/${courseId}/enroll`, {})
      setEnrolled(previous => [...previous, courseId])
      setMessage('Course added to your enrollments.')
    } catch (error) {
      setMessage(error.message)
    } finally {
      setRequestBusy(false)
    }
  }

  const completedIn = courseId => new Set(moduleProgress.filter(item => item.courseId === courseId && item.completed).map(item => item.number))
  const guideCompleted = guide ? completedIn(guide.id) : new Set()
  const nextTopic = guide?.modules.find(module => !guideCompleted.has(module.number)) || null
  const moduleState = activeModule && moduleProgress.find(item => item.courseId === guide?.id && item.number === activeModule.number)
  const activeIndex = activeModule ? guide.modules.indexOf(activeModule) : -1
  const activePhase = activeModule ? guide.phases.find(phase => phase.number === activeModule.phase) : null
  const nextModule = activeIndex >= 0 ? guide.modules[activeIndex + 1] : null
  const previousModule = activeIndex > 0 ? guide.modules[activeIndex - 1] : null
  const bookmarks = moduleProgress.filter(item => item.bookmarked)
  const semesters = [...new Set(courses.map(course => course.semester).filter(Boolean))].sort((a, b) => a - b)
  const visibleCourses = courses.filter(course => (!enrolledOnly || enrolled?.includes(course.id)) &&
    (semester === 'all' || course.semester === Number(semester)) &&
    (course.title + ' ' + course.description).toLowerCase().includes(search.trim().toLowerCase()))
  const completedCount = moduleProgress.filter(item => item.completed).length
  const totalModules = courses.reduce((total, course) => total + course.modules.length, 0)
  const completionPercent = totalModules ? Math.round(completedCount * 100 / totalModules) : 0
  const guidePercent = guide?.modules.length ? Math.round(guideCompleted.size * 100 / guide.modules.length) : 0
  return <div className="learning-page">
    <PageHeading icon="book" title="My Learning">Choose a course and learn it one topic at a time, phase by phase, from basics to advanced.</PageHeading>
    <section className="learning-overview" aria-label="Learning overview">
      <div><span>Six semesters</span><strong>{courses.filter(course => course.semester).length} courses</strong></div>
      <div><span>Topics completed</span><strong>{completedCount}</strong></div>
      <div><span>Overall course progress</span><strong>{completionPercent}%</strong><progress max="100" value={completionPercent}>{completionPercent}%</progress></div>
    </section>
    <section aria-labelledby="learning-courses-title">
      <div className="learning-section-heading"><h2 id="learning-courses-title">Courses</h2>
        <button aria-pressed={enrolledOnly} onClick={() => setEnrolledOnly(!enrolledOnly)}>{enrolledOnly ? 'Show all courses' : 'Show enrolled only'}</button>
      </div>
      <div className="learning-filters">
        <label>Find a course<input type="search" value={search} onChange={event => setSearch(event.target.value)} placeholder="Search courses"/></label>
        <label>Semester<select value={semester} onChange={event => setSemester(event.target.value)}><option value="all">All semesters</option>{semesters.map(number => <option key={number} value={number}>Semester {number}</option>)}</select></label>
      </div>
      {loading && <p role="status">Loading courses…</p>}
      {!loading && !courses.length && <button type="button" className="learning-continue" onClick={() => {
        setLoading(true); setMessage(''); setLoadAttempt(value => value + 1)
      }}>Reload courses</button>}
      {semesters.map(number => {
        const semesterCourses = visibleCourses.filter(course => course.semester === number)
        if (!semesterCourses.length) return null
        return <section className="learning-semester" key={number} aria-labelledby={'semester-' + number}>
          <div className="learning-semester-heading"><div><span>Semester {number}</span><h3 id={'semester-' + number}>{semesterCourses[0].semesterTitle}</h3></div><span>{semesterCourses.length} courses</span></div>
          <div className="learning-course-grid">{semesterCourses.map(course => {
            const complete = completedIn(course.id).size
            const percent = course.modules.length ? Math.round(complete * 100 / course.modules.length) : 0
            return <article className="learning-course" key={course.id}>
              <div className="learning-course-top">
                <button className="cover-link" aria-label={`Open ${course.title} course`} disabled={requestBusy} onClick={() => openCourse(course.id)}>
                  <CourseCover courseId={course.id}/>
                </button>
              </div>
              <h3><button className="learning-course-link" type="button" disabled={requestBusy} onClick={() => openCourse(course.id)}>{course.title}</button></h3>
              <p>{course.description}</p>
              <div className="learning-course-progress" aria-label={`${percent}% complete`}><div><span style={{width: percent + '%'}}/></div><strong>{percent}%</strong></div>
              <p className="learning-prerequisite">Prerequisite: {course.prerequisite}</p>
              <p className="learning-prerequisite">{course.modules.length} topics · {course.phases.length} phases · {courseDays(course)} days · Beginner to Advanced</p>
              <button className="learning-enroll" type="button" disabled={requestBusy || !enrolled || enrolled.includes(course.id)} onClick={() => enroll(course.id)}>
                {enrolled?.includes(course.id) ? 'Enrolled' : 'Enroll'}
              </button>
            </article>
          })}</div>
        </section>
      })}
      {visibleCourses.some(course => !course.semester) && <div className="learning-course-grid">{visibleCourses.filter(course => !course.semester).map(course => <article className="learning-course" key={course.id}><h3><button className="learning-course-link" onClick={() => openCourse(course.id)}>{course.title}</button></h3><p>{course.description}</p><p className="learning-prerequisite">{course.modules.length} topics · {course.phases.length} phases</p><button className="learning-enroll" onClick={() => openCourse(course.id)}>Open course</button></article>)}</div>}
      {!loading && visibleCourses.length === 0 && <p className="learning-inline">No courses match these filters.</p>}
      {enrolledOnly && enrolled?.length === 0 && <p className="learning-inline">Choose “Show all courses” to find a course to enroll in.</p>}
    </section>
    {bookmarks.length > 0 && <section className="learning-panel"><h2>Bookmarked topics</h2><ul className="course-module-list">
      {bookmarks.map(({ courseId, number }) => {
        const course = courses.find(item => item.id === courseId)
        const module = course?.modules.find(item => item.number === number)
        return <li key={`${courseId}-${number}`}><button onClick={() => open('My Learning', courseId, { module: number })}>
          <strong>{module?.title || `Topic ${number}`}</strong><span>{course?.title || courseId}</span>
        </button></li>
      })}
    </ul></section>}
    {message && <div className="learning-inline" role="status">{message}<button onClick={() => setMessage('')} aria-label="Dismiss course information">×</button></div>}
    {guide && <Dialog className="learning-dialog" labelId="learning-dialog-title" close={closeLearning}>
      <button className="learning-dialog-close" autoFocus onClick={closeLearning} aria-label="Close learning panel">×</button>
      <p className="learning-dialog-kicker">{activeModule ? `${guide.title} · Phase ${activePhase.number}: ${activePhase.title}` : 'COMPLETE SYLLABUS'}</p>
      <h2 id="learning-dialog-title" ref={dialogHeading} tabIndex={-1}>{activeModule?.title || guide.title}</h2>
      {activeModule ? <>
        <div className="lesson-position">
          <span>Topic {activeIndex + 1} of {guide.modules.length}</span>
          <span>Days {activePhase.days} · {activePhase.level}</span>
          <progress max={guide.modules.length} value={activeIndex + 1} aria-label={`Topic ${activeIndex + 1} of ${guide.modules.length}`}/>
        </div>
        <div className="course-module-actions">
          <button type="button" disabled={savingModule} onClick={event => navigateModule(event, null)}>← Syllabus</button>
          <button type="button" aria-pressed={Boolean(moduleState?.bookmarked)} disabled={savingModule} onClick={() => saveModule(activeModule, { bookmarked: !moduleState?.bookmarked })}>{moduleState?.bookmarked ? 'Bookmarked' : 'Bookmark topic'}</button>
          <button type="button" aria-pressed={Boolean(moduleState?.completed)} disabled={savingModule} onClick={() => saveModule(activeModule, { completed: !moduleState?.completed })}>{moduleState?.completed ? 'Completed' : 'Mark complete'}</button>
        </div>
        {moduleError && <p role="alert">{moduleError}</p>}
        <Lesson key={activeModule.number} courseId={guide.id} topic={activeModule}/>
        <div className="course-module-actions">
          <button type="button" onClick={() => open('AI Tutor', guide.id, { topic: activeModule.title })}>Explain with AI Tutor</button>
          <button type="button" onClick={() => open('Quiz', guide.id, { topic: activeModule.title })}>Practise this topic</button>
          <button type="button" onClick={() => open('Study Planner', guide.id, { topic: `Study ${guide.title}: ${activeModule.title}` })}>Add to study plan</button>
        </div>
        <div className="lesson-navigation">
          {previousModule ? <button type="button" disabled={savingModule} onClick={event => navigateModule(event, previousModule)}>← Previous topic</button> : <span/>}
          <button type="button" className="lesson-next" disabled={savingModule} onClick={event => completeAndContinue(event, nextModule)}>
            {nextModule ? (moduleState?.completed ? 'Next topic →' : 'Complete & next topic →') : 'Complete course'}
          </button>
        </div>
      </> : <>
        <p>{guide.description}</p>
        <div className="course-overview-facts">
          <p><strong>Semester</strong>{guide.semester ? `Semester ${guide.semester}` : 'Supplementary course'}</p>
          <p><strong>Prerequisites</strong>{guide.prerequisite}</p>
          <p><strong>Syllabus</strong>{guide.phases.length} phases · {guide.modules.length} topics · {courseDays(guide)} days</p>
        </div>
        <div className="syllabus-progress">
          <span>{guideCompleted.size} of {guide.modules.length} topics complete</span>
          <progress max="100" value={guidePercent} aria-label={`${guidePercent}% of ${guide.title} complete`}/>
        </div>
        <div className="course-level-actions">
          <button type="button" disabled={savingModule || !guide.modules.length} onClick={event => navigateModule(event, nextTopic || guide.modules[0])}>
            {!guideCompleted.size ? 'Start learning' : nextTopic ? `Continue: ${nextTopic.title}` : 'Review from the start'}
          </button>
        </div>
        <Syllabus course={guide} completed={guideCompleted} nextTopic={nextTopic} onSelect={navigateModule} busy={savingModule}/>
      </>}
    </Dialog>}
  </div>
}
