import { useCallback, useEffect, useState } from 'react'
import { Icon, Loading, PageHeading } from './Interface.jsx'
import { api } from './lib/api.js'
import './AdminPanel.css'

const tabs = [
  ['Overview', 'dashboard'],
  ['Students', 'group'],
  ['Exam content', 'exam'],
  ['AI lessons', 'book'],
  ['Announcements', 'megaphone'],
]
const day = value =>
  value
    ? new Date(value).toLocaleDateString(undefined, {
        day: 'numeric',
        month: 'short',
        year: 'numeric',
      })
    : '—'
const label = key =>
  key.replace(/([A-Z])/g, ' $1').replace(/^./, letter => letter.toUpperCase())

// Loads one admin endpoint; reload() fetches it again after a change.
function useAdminData(path) {
  const [state, setState] = useState({ data: null, error: '', loading: true })
  const [revision, setRevision] = useState(0)
  useEffect(() => {
    let current = true
    api(path)
      .then(data => {
        if (current) setState({ data, error: '', loading: false })
      })
      .catch(error => {
        if (current)
          setState(previous => ({ ...previous, error: error.message, loading: false }))
      })
    return () => {
      current = false
    }
  }, [path, revision])
  return { ...state, reload: useCallback(() => setRevision(value => value + 1), []) }
}

function Status({ state, retry }) {
  if (state.loading && !state.data) return <Loading>Loading…</Loading>
  if (state.error)
    return (
      <p className="admin-error" role="alert">
        {state.error}{' '}
        <button type="button" onClick={retry}>
          Try again
        </button>
      </p>
    )
  return null
}

function Overview() {
  const state = useAdminData('admin/overview')
  const data = state.data
  if (!data) return <Status state={state} retry={state.reload} />
  const stats = [
    ['Students', data.students, 'group'],
    ['New this week', data.newThisWeek ?? '—', 'calendar'],
    ['Enrollments', data.enrollments, 'book'],
    ['Quiz attempts', data.quizAttempts, 'check'],
    ['Active streaks', data.activeStreaks, 'clock'],
    ['Saved AI lessons', data.aiLessons, 'tutor'],
    ['Blocked accounts', data.blocked, 'shield'],
    ['Administrators', data.admins, 'shield'],
  ]
  const peak = Math.max(1, ...(data.weekly || []).map(week => week.count))
  const popular = Math.max(1, ...data.popularCourses.map(course => course.count))
  return (
    <>
      <div className="admin-stats">
        {stats.map(([name, value, icon]) => (
          <div key={name}>
            <Icon name={icon} size={20} />
            <strong>{value}</strong>
            <span>{name}</span>
          </div>
        ))}
      </div>
      <div className="admin-columns">
        <section className="admin-card">
          <h2>New sign-ups per week</h2>
          {data.weekly ? (
            <div
              className="admin-bars"
              role="img"
              aria-label={data.weekly
                .map(week => `Week of ${week.label}: ${week.count}`)
                .join(', ')}
            >
              {data.weekly.map(week => (
                <div key={week.label}>
                  <span>{week.count}</span>
                  <i style={{ height: `${Math.max(4, (week.count * 100) / peak)}%` }} />
                  <small>{week.label}</small>
                </div>
              ))}
            </div>
          ) : (
            <p className="admin-muted">Join dates are not recorded in this database.</p>
          )}
        </section>
        <section className="admin-card">
          <h2>Most enrolled courses</h2>
          {data.popularCourses.length ? (
            <ul className="admin-ranking">
              {data.popularCourses.map(course => (
                <li key={course.title}>
                  <span>{course.title}</span>
                  <strong>{course.count}</strong>
                  <i style={{ width: `${(course.count * 100) / popular}%` }} />
                </li>
              ))}
            </ul>
          ) : (
            <p className="admin-muted">No enrollments yet.</p>
          )}
        </section>
      </div>
    </>
  )
}

function Students({ notify }) {
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState({ q: '', page: 0 })
  const state = useAdminData(
    `admin/students?q=${encodeURIComponent(filter.q)}&page=${filter.page}`
  )
  const [busy, setBusy] = useState(false)
  async function act(student, action) {
    if (
      action === 'delete' &&
      !window.confirm(
        `Permanently delete ${student.name} (${student.email}) and all their study data? This cannot be undone.`
      )
    )
      return
    if (
      action === 'block' &&
      !student.blocked &&
      !window.confirm(
        `Block ${student.name}? They will be signed out and cannot log in until unblocked.`
      )
    )
      return
    setBusy(true)
    try {
      if (action === 'delete') await api(`admin/students/${student.id}/delete`, {})
      else await api(`admin/students/${student.id}/block`, { blocked: !student.blocked })
      notify(
        action === 'delete'
          ? `${student.name}'s account was deleted.`
          : `${student.name} was ${student.blocked ? 'unblocked' : 'blocked'}.`
      )
      state.reload()
    } catch (error) {
      notify(error.message, true)
    } finally {
      setBusy(false)
    }
  }
  const data = state.data
  return (
    <>
      <form
        className="admin-toolbar"
        role="search"
        onSubmit={event => {
          event.preventDefault()
          setFilter({ q: search.trim(), page: 0 })
        }}
      >
        <label className="admin-grow">
          Search students
          <input
            type="search"
            value={search}
            maxLength={100}
            placeholder="Name or email"
            onChange={event => setSearch(event.target.value)}
          />
        </label>
        <button type="submit">Search</button>
      </form>
      <Status state={state} retry={state.reload} />
      {data && (
        <>
          <p className="admin-muted">
            {data.total} {data.total === 1 ? 'account' : 'accounts'}
            {filter.q && ` matching “${filter.q}”`}
          </p>
          <div className="admin-table" tabIndex={0} role="region" aria-label="Students">
            <table>
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Email</th>
                  <th>Joined</th>
                  <th>Courses</th>
                  <th>Quizzes</th>
                  <th>Last studied</th>
                  <th>Status</th>
                  <th>
                    <span className="dash-sr">Actions</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {data.students.map(student => (
                  <tr key={student.id}>
                    <td>{student.name}</td>
                    <td>{student.email}</td>
                    <td>{day(student.joined)}</td>
                    <td>{student.courses}</td>
                    <td>{student.quizzes}</td>
                    <td>{day(student.lastStudied)}</td>
                    <td>
                      <span
                        className={
                          'admin-badge ' +
                          (student.isAdmin
                            ? 'is-admin'
                            : student.blocked
                              ? 'is-blocked'
                              : '')
                        }
                      >
                        {student.isAdmin
                          ? 'Admin'
                          : student.blocked
                            ? 'Blocked'
                            : 'Active'}
                      </span>
                    </td>
                    <td>
                      {!student.isAdmin && (
                        <div className="admin-actions">
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() => act(student, 'block')}
                          >
                            {student.blocked ? 'Unblock' : 'Block'}
                          </button>
                          <button
                            type="button"
                            className="admin-danger"
                            disabled={busy}
                            onClick={() => act(student, 'delete')}
                          >
                            Delete
                          </button>
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {!data.students.length && (
              <p className="admin-muted admin-empty">No accounts found.</p>
            )}
          </div>
          {(filter.page > 0 || data.more) && (
            <div className="admin-toolbar">
              <button
                type="button"
                disabled={filter.page === 0}
                onClick={() =>
                  setFilter(previous => ({ ...previous, page: previous.page - 1 }))
                }
              >
                Previous
              </button>
              <button
                type="button"
                disabled={!data.more}
                onClick={() =>
                  setFilter(previous => ({ ...previous, page: previous.page + 1 }))
                }
              >
                Next
              </button>
            </div>
          )}
        </>
      )}
    </>
  )
}

// Questions from the university papers in exam_papers.json. The admin can mark any of them as important.
function PaperQuestions({ course, notify }) {
  const state = useAdminData(`admin/exam/paper-questions?course=${course}`)
  const [busy, setBusy] = useState('')
  async function mark(item) {
    setBusy(item.id)
    try {
      await api(`admin/exam/paper-questions/${item.id}/important`, {
        important: !item.important,
      })
      notify(
        item.important
          ? `Q${item.number} is no longer marked important.`
          : `Q${item.number} marked important. Students see it under Important Questions.`
      )
      state.reload()
    } catch (error) {
      notify(error.message, true)
    } finally {
      setBusy('')
    }
  }
  const questions = state.data?.questions
  if (!questions) return <Status state={state} retry={state.reload} />
  const papers = [
    ...new Map(questions.map(item => [item.paperId, item.paperTitle])).entries(),
  ]
  return (
    <section className="admin-card admin-paper-questions">
      <h2>
        University question papers <small>({papers.length})</small>
      </h2>
      <p className="admin-muted">
        Transcribed word for word from the original papers (backend/exam_papers.json).
        Mark the questions students should prioritise.
      </p>
      {!papers.length && (
        <p className="admin-muted">
          No university papers have been added for this course.
        </p>
      )}
      {papers.map(([paperId, title]) => (
        <details key={paperId}>
          <summary>
            {title}{' '}
            <small>
              ({questions.filter(item => item.paperId === paperId).length} questions)
            </small>
          </summary>
          <ol className="admin-list">
            {questions
              .filter(item => item.paperId === paperId)
              .map(item => (
                <li key={item.id}>
                  <div>
                    <strong>
                      Q{item.number} · {item.sectionTitle} · {item.marks} marks
                    </strong>
                    <small>
                      {[
                        item.text,
                        ...item.parts.map(part => `${part.label} ${part.text}`),
                      ]
                        .filter(Boolean)
                        .join(' ')
                        .replace(/\s+/g, ' ')}
                    </small>
                  </div>
                  <span className="admin-actions">
                    <button
                      type="button"
                      aria-pressed={item.important}
                      disabled={busy === item.id}
                      onClick={() => mark(item)}
                    >
                      <Icon name="star" size={16} />
                      {item.important ? 'Important' : 'Mark important'}
                    </button>
                  </span>
                </li>
              ))}
          </ol>
        </details>
      ))}
    </section>
  )
}

const blankQuestion = {
  id: null,
  chapter: '',
  question: '',
  marks: 2,
  importance: 'High',
}
const blankPaper = { id: null, title: '', year: '', content: '' }

function ExamContent({ notify }) {
  const [course, setCourse] = useState('')
  const state = useAdminData(`admin/exam${course ? `?course=${course}` : ''}`)
  const [question, setQuestion] = useState(blankQuestion)
  const [paper, setPaper] = useState(blankPaper)
  const [busy, setBusy] = useState(false)
  const data = state.data
  const selected = course || data?.course || ''
  async function run(work, message) {
    setBusy(true)
    try {
      await work()
      notify(message)
      state.reload()
      return true
    } catch (error) {
      notify(error.message, true)
      return false
    } finally {
      setBusy(false)
    }
  }
  function saveQuestion(event) {
    event.preventDefault()
    run(
      () =>
        api('admin/exam/questions/save', {
          ...question,
          course: selected,
          marks: Number(question.marks),
        }),
      question.id ? 'Question updated.' : 'Question added.'
    ).then(saved => {
      if (saved) setQuestion(blankQuestion)
    })
  }
  function savePaper(event) {
    event.preventDefault()
    run(
      () =>
        api('admin/exam/papers/save', {
          ...paper,
          course: selected,
          year: paper.year ? Number(paper.year) : null,
        }),
      paper.id ? 'Model paper updated.' : 'Model paper added.'
    ).then(saved => {
      if (saved) setPaper(blankPaper)
    })
  }
  function remove(kind, item) {
    if (
      !window.confirm(
        `Delete this ${kind === 'questions' ? 'question' : 'model paper'}? Students will no longer see it.`
      )
    )
      return
    run(
      () => api(`admin/exam/${kind}/${item.id}/delete`, {}),
      kind === 'questions' ? 'Question deleted.' : 'Model paper deleted.'
    )
  }
  if (!data) return <Status state={state} retry={state.reload} />
  const semesters = [...new Set(data.courses.map(item => item.semester))]
  return (
    <>
      <div className="admin-toolbar">
        <label className="admin-grow">
          Course
          <select
            value={selected}
            onChange={event => {
              setCourse(event.target.value)
              setQuestion(blankQuestion)
              setPaper(blankPaper)
            }}
          >
            {semesters.map(semester => (
              <optgroup
                key={semester ?? 'extra'}
                label={semester ? `Semester ${semester}` : 'Other courses'}
              >
                {data.courses
                  .filter(item => item.semester === semester)
                  .map(item => (
                    <option key={item.id} value={item.id}>
                      {item.title}
                    </option>
                  ))}
              </optgroup>
            ))}
          </select>
        </label>
      </div>
      <p className="admin-muted">
        Students see these in Exam Preparation: questions under Important Questions, model
        papers under Question Papers.
      </p>
      <Status state={state} retry={state.reload} />
      {selected && <PaperQuestions key={selected} course={selected} notify={notify} />}
      <div className="admin-columns">
        <section className="admin-card">
          <h2>
            Important questions <small>({data.questions.length})</small>
          </h2>
          <form className="admin-form" onSubmit={saveQuestion}>
            <label>
              Question
              <textarea
                required
                maxLength={2000}
                rows={3}
                value={question.question}
                onChange={event =>
                  setQuestion({ ...question, question: event.target.value })
                }
              />
            </label>
            <label>
              Chapter (optional)
              <input
                maxLength={150}
                value={question.chapter ?? ''}
                onChange={event =>
                  setQuestion({ ...question, chapter: event.target.value })
                }
              />
            </label>
            <div className="admin-pair">
              <label>
                Marks
                <select
                  value={question.marks}
                  onChange={event =>
                    setQuestion({ ...question, marks: Number(event.target.value) })
                  }
                >
                  {[2, 5, 10].map(value => (
                    <option key={value}>{value}</option>
                  ))}
                </select>
              </label>
              <label>
                Importance
                <select
                  value={question.importance}
                  onChange={event =>
                    setQuestion({ ...question, importance: event.target.value })
                  }
                >
                  {['High', 'Medium', 'Low'].map(value => (
                    <option key={value}>{value}</option>
                  ))}
                </select>
              </label>
            </div>
            <div className="admin-toolbar">
              <button className="admin-primary" disabled={busy}>
                {question.id ? 'Save changes' : 'Add question'}
              </button>
              {question.id && (
                <button type="button" onClick={() => setQuestion(blankQuestion)}>
                  Cancel
                </button>
              )}
            </div>
          </form>
          <ol className="admin-list">
            {data.questions.map(item => (
              <li key={item.id}>
                <div>
                  <strong>{item.question}</strong>
                  <small>
                    {[item.chapter, item.marks && `${item.marks} marks`, item.importance]
                      .filter(Boolean)
                      .join(' · ')}
                  </small>
                </div>
                <span className="admin-actions">
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() =>
                      setQuestion({
                        ...blankQuestion,
                        ...item,
                        chapter: item.chapter ?? '',
                        marks: item.marks || 2,
                        importance: item.importance || 'High',
                      })
                    }
                  >
                    Edit
                  </button>
                  <button
                    type="button"
                    className="admin-danger"
                    disabled={busy}
                    onClick={() => remove('questions', item)}
                  >
                    Delete
                  </button>
                </span>
              </li>
            ))}
          </ol>
          {!data.questions.length && (
            <p className="admin-muted">No questions yet for this course.</p>
          )}
        </section>
        <section className="admin-card">
          <h2>
            Model papers <small>({data.papers.length})</small>
          </h2>
          <form className="admin-form" onSubmit={savePaper}>
            <div className="admin-pair">
              <label>
                Title
                <input
                  required
                  maxLength={150}
                  value={paper.title ?? ''}
                  onChange={event => setPaper({ ...paper, title: event.target.value })}
                />
              </label>
              <label>
                Year
                <input
                  type="number"
                  min={2000}
                  max={2100}
                  value={paper.year ?? ''}
                  onChange={event => setPaper({ ...paper, year: event.target.value })}
                />
              </label>
            </div>
            <label>
              Paper content
              <textarea
                required
                maxLength={20000}
                rows={8}
                value={paper.content ?? ''}
                placeholder={'Section A (2 marks)\n1. ...\n\nSection B (5 marks)\n1. ...'}
                onChange={event => setPaper({ ...paper, content: event.target.value })}
              />
            </label>
            <div className="admin-toolbar">
              <button className="admin-primary" disabled={busy}>
                {paper.id ? 'Save changes' : 'Add model paper'}
              </button>
              {paper.id && (
                <button type="button" onClick={() => setPaper(blankPaper)}>
                  Cancel
                </button>
              )}
            </div>
          </form>
          <ul className="admin-list">
            {data.papers.map(item => (
              <li key={item.id}>
                <div>
                  <strong>{item.title || 'Untitled paper'}</strong>
                  <small>
                    {[
                      item.year,
                      item.content?.trim()
                        ? `${item.content.trim().split('\n').length} lines`
                        : 'No content yet: hidden from students',
                    ]
                      .filter(Boolean)
                      .join(' · ')}
                  </small>
                </div>
                <span className="admin-actions">
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() =>
                      setPaper({
                        ...item,
                        year: item.year ?? '',
                        content: item.content ?? '',
                      })
                    }
                  >
                    Edit
                  </button>
                  <button
                    type="button"
                    className="admin-danger"
                    disabled={busy}
                    onClick={() => remove('papers', item)}
                  >
                    Delete
                  </button>
                </span>
              </li>
            ))}
          </ul>
          {!data.papers.length && (
            <p className="admin-muted">No model papers yet for this course.</p>
          )}
        </section>
      </div>
    </>
  )
}

function LessonContent({ content }) {
  return (
    <dl className="admin-lesson">
      {Object.entries(content).map(([key, value]) => (
        <div key={key}>
          <dt>{label(key)}</dt>
          <dd>
            {Array.isArray(value) ? (
              <ul>
                {value.map((item, index) => (
                  <li key={index}>
                    {typeof item === 'string' ? item : JSON.stringify(item)}
                  </li>
                ))}
              </ul>
            ) : value && typeof value === 'object' ? (
              Object.entries(value).map(([part, text]) => (
                <p key={part}>
                  <b>{label(part)}:</b>{' '}
                  {Array.isArray(text) ? text.join(' · ') : String(text)}
                </p>
              ))
            ) : (
              <p className={key === 'example' ? 'admin-code' : undefined}>
                {String(value)}
              </p>
            )}
          </dd>
        </div>
      ))}
    </dl>
  )
}

function Lessons({ notify }) {
  const [course, setCourse] = useState('python')
  const state = useAdminData(`admin/lessons?course=${course}`)
  const [open, setOpen] = useState(null)
  const [busy, setBusy] = useState(false)
  async function view(item) {
    if (open?.number === item.number) {
      setOpen(null)
      return
    }
    try {
      setOpen((await api(`admin/lessons/${item.course}/${item.number}`)).lesson)
    } catch (error) {
      notify(error.message, true)
    }
  }
  async function remove(item) {
    if (
      !window.confirm(
        `Delete the saved lesson “${item.title}”? The AI writes it again the next time a student opens this topic.`
      )
    )
      return
    setBusy(true)
    try {
      await api(`admin/lessons/${item.course}/${item.number}/delete`, {})
      notify('Lesson deleted. It will be generated again when next opened.')
      setOpen(null)
      state.reload()
    } catch (error) {
      notify(error.message, true)
    } finally {
      setBusy(false)
    }
  }
  const data = state.data
  return (
    <>
      <div className="admin-toolbar">
        <label className="admin-grow">
          Course
          <select
            value={course}
            onChange={event => {
              setCourse(event.target.value)
              setOpen(null)
            }}
          >
            {(
              data?.courses ?? [
                { id: course, title: 'Python Programming', saved: 0, topics: 0 },
              ]
            ).map(item => (
              <option key={item.id} value={item.id}>
                {item.title} ({item.saved} of {item.topics} saved)
              </option>
            ))}
          </select>
        </label>
      </div>
      <p className="admin-muted">
        Lessons are written by the AI the first time a student opens a topic, then saved
        for everyone. Delete a wrong one and it is written again.
      </p>
      <Status state={state} retry={state.reload} />
      {data && (
        <ul className="admin-list">
          {data.lessons.map(item => (
            <li key={item.number} className="admin-lesson-row">
              <div>
                <strong>
                  Topic {item.number - 100}: {item.title}
                </strong>
                <small>Saved {day(item.created)}</small>
                {open?.number === item.number && <LessonContent content={open.content} />}
              </div>
              <span className="admin-actions">
                <button
                  type="button"
                  aria-expanded={open?.number === item.number}
                  onClick={() => view(item)}
                >
                  {open?.number === item.number ? 'Hide' : 'View'}
                </button>
                <button
                  type="button"
                  className="admin-danger"
                  disabled={busy}
                  onClick={() => remove(item)}
                >
                  Delete
                </button>
              </span>
            </li>
          ))}
        </ul>
      )}
      {data && !data.lessons.length && (
        <p className="admin-muted">No saved lessons for this course yet.</p>
      )}
    </>
  )
}

function Announcements({ notify }) {
  const state = useAdminData('admin/announcements')
  const [draft, setDraft] = useState({ id: null, title: '', body: '' })
  const [busy, setBusy] = useState(false)
  async function run(work, message) {
    setBusy(true)
    try {
      await work()
      notify(message)
      state.reload()
      return true
    } catch (error) {
      notify(error.message, true)
      return false
    } finally {
      setBusy(false)
    }
  }
  function save(event) {
    event.preventDefault()
    run(
      () => api('admin/announcements/save', draft),
      draft.id ? 'Announcement updated.' : 'Announcement posted.'
    ).then(saved => {
      if (saved) setDraft({ id: null, title: '', body: '' })
    })
  }
  return (
    <div className="admin-columns">
      <section className="admin-card">
        <h2>{draft.id ? 'Edit announcement' : 'Post an announcement'}</h2>
        <form className="admin-form" onSubmit={save}>
          <label>
            Title
            <input
              required
              maxLength={120}
              value={draft.title}
              placeholder="Semester exams"
              onChange={event => setDraft({ ...draft, title: event.target.value })}
            />
          </label>
          <label>
            Message
            <textarea
              required
              maxLength={2000}
              rows={5}
              value={draft.body}
              placeholder="Semester exams start on 10 January."
              onChange={event => setDraft({ ...draft, body: event.target.value })}
            />
          </label>
          <div className="admin-toolbar">
            <button className="admin-primary" disabled={busy}>
              {draft.id ? 'Save changes' : 'Post announcement'}
            </button>
            {draft.id && (
              <button
                type="button"
                onClick={() => setDraft({ id: null, title: '', body: '' })}
              >
                Cancel
              </button>
            )}
          </div>
        </form>
        <p className="admin-muted">
          Students see the three newest announcements at the top of their dashboard.
        </p>
      </section>
      <section className="admin-card">
        <h2>Posted</h2>
        <Status state={state} retry={state.reload} />
        {state.data &&
          (state.data.announcements.length ? (
            <ul className="admin-list">
              {state.data.announcements.map((item, index) => (
                <li key={item.id}>
                  <div>
                    <strong>{item.title}</strong>
                    <p>{item.body}</p>
                    <small>
                      {day(item.created)}
                      {index < 3 ? ' · visible to students' : ' · older, not shown'}
                    </small>
                  </div>
                  <span className="admin-actions">
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() =>
                        setDraft({ id: item.id, title: item.title, body: item.body })
                      }
                    >
                      Edit
                    </button>
                    <button
                      type="button"
                      className="admin-danger"
                      disabled={busy}
                      onClick={() => {
                        if (window.confirm('Delete this announcement?'))
                          run(
                            () => api(`admin/announcements/${item.id}/delete`, {}),
                            'Announcement deleted.'
                          )
                      }}
                    >
                      Delete
                    </button>
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="admin-muted">Nothing posted yet.</p>
          ))}
      </section>
    </div>
  )
}

export default function AdminPanel() {
  const [active, setActive] = useState('Overview')
  const [notice, setNotice] = useState(null)
  const notify = useCallback((text, error = false) => setNotice({ text, error }), [])
  const panels = {
    Overview,
    Students,
    'Exam content': ExamContent,
    'AI lessons': Lessons,
    Announcements,
  }
  const Panel = panels[active]
  return (
    <div className="admin-page">
      <PageHeading icon="shield" title="Admin">
        Manage students, exam content, saved AI lessons and announcements.
      </PageHeading>
      <div className="admin-tabs" role="tablist" aria-label="Admin sections">
        {tabs.map(([name, icon]) => (
          <button
            key={name}
            role="tab"
            id={`admin-tab-${name}`}
            aria-selected={active === name}
            aria-controls="admin-panel"
            onClick={() => {
              setActive(name)
              setNotice(null)
            }}
          >
            <Icon name={icon} size={17} />
            {name}
          </button>
        ))}
      </div>
      {notice && (
        <p
          className={notice.error ? 'admin-error' : 'admin-notice'}
          role={notice.error ? 'alert' : 'status'}
        >
          {notice.text}
          <button
            type="button"
            aria-label="Dismiss message"
            onClick={() => setNotice(null)}
          >
            ×
          </button>
        </p>
      )}
      <div id="admin-panel" role="tabpanel" aria-labelledby={`admin-tab-${active}`}>
        <Panel notify={notify} />
      </div>
    </div>
  )
}
