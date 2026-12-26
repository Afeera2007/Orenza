import { useCallback, useEffect, useState } from 'react'
import { difficultyOptions } from './config.js'
import { ExplorePage, SelectField, SubjectField } from './shared.jsx'
import { exploreApi, useAction } from './data.js'

export default function Quiz({ courses, seed, accountId }) {
  const [config, setConfig] = useState(() => ({
    subject: seed?.subject || '', topic: seed?.topic || '', source: seed?.source || '',
    origin: seed?.origin || (seed?.topic ? 'ai' : 'catalog'), difficulty: seed?.difficulty || 'Mixed',
    count: seed?.origin === 'catalog' && seed?.topic ? 1 : 3,
  }))
  const [quiz, setQuiz] = useState(null)
  const [answers, setAnswers] = useState({})
  const [history, setHistory] = useState([])
  const [historyError, setHistoryError] = useState('')
  const [fileName, setFileName] = useState('')
  const action = useAction()
  const storageKey = `orenza-practice-quiz-${accountId}`
  const draftKey = useCallback(id => `${storageKey}-draft-${id}`, [storageKey])
  const update = (key, value) => setConfig(previous => ({ ...previous, [key]: value }))

  const display = useCallback(value => {
    setQuiz(value)
    setAnswers(value.answers)
    try {
      sessionStorage.setItem(storageKey, value.id)
      if (value.submitted) sessionStorage.removeItem(draftKey(value.id))
      else {
        const draft = JSON.parse(sessionStorage.getItem(draftKey(value.id)))
        if (draft) setAnswers(draft)
      }
    } catch {
      // Saved server answers are still available when browser storage is unavailable.
    }
  }, [draftKey, storageKey])

  async function refreshHistory() {
    try {
      const { quizzes } = await exploreApi('quizzes')
      setHistory(quizzes)
      setHistoryError('')
    } catch (error) { setHistoryError(error.message) }
  }

  useEffect(() => {
    let current = true
    exploreApi('quizzes').then(({ quizzes }) => { if (current) setHistory(quizzes) })
      .catch(error => { if (current) setHistoryError(error.message) })
    let id
    try { if (!seed?.topic) id = sessionStorage.getItem(storageKey) } catch { /* History remains available. */ }
    if (id) exploreApi('quizzes/' + id).then(({ quiz }) => { if (current) display(quiz) })
      .catch(error => { if (current) setHistoryError(error.message) })
    return () => { current = false }
  }, [display, seed?.topic, storageKey])

  function select(index, answer) {
    const next = { ...answers, [index]: answer }
    setAnswers(next)
    try { sessionStorage.setItem(draftKey(quiz.id), JSON.stringify(next)) } catch { /* Save progress is still available. */ }
  }

  function save(submit) {
    action.run(async () => {
      const { quiz: updated } = await exploreApi(`quizzes/${quiz.id}/save`, { answers, submit })
      try { sessionStorage.removeItem(draftKey(quiz.id)) } catch { /* Use the saved answers. */ }
      display(updated)
      if (updated.submitted) await refreshHistory()
    })
  }

  const score = quiz?.submitted && quiz.questions.filter((question, index) => answers[index] === question.correct).length
  return <ExplorePage title="Quiz" icon="check" description="Build a multiple-choice quiz and review the explanations after submitting." action={action}>
    <div className="ex-split">
      <aside className="ex-panel ex-stack"><h2>Practice history</h2>
        {historyError && <p role="alert">{historyError} <button onClick={refreshHistory}>Retry</button></p>}
        {!history.length && !historyError && <p>No saved quizzes yet.</p>}
        <ul className="ex-list">{history.map(item => <li key={item.id}><button disabled={action.busy} aria-pressed={item.id === quiz?.id}
          onClick={() => action.run(async () => display((await exploreApi('quizzes/' + item.id)).quiz))}>
          {item.title}<small>{item.submitted ? 'Submitted' : 'In progress'}</small></button></li>)}</ul>
        {quiz && <button disabled={action.busy} onClick={() => {
          setQuiz(null)
          try { sessionStorage.removeItem(storageKey) } catch { /* A new quiz can still be generated. */ }
        }}>Configure another quiz</button>}
      </aside>
      {!quiz ? <form className="ex-panel ex-form" onSubmit={event => {
        event.preventDefault()
        action.run(async () => {
          display((await exploreApi('quizzes/generate', config)).quiz)
          await refreshHistory()
        })
      }}>
        <h2 className="wide">Configure practice</h2>
        <SubjectField value={config.subject} courses={courses} onChange={value => update('subject', value)}/>
        <label>Chapter or selected topics<input maxLength={160} placeholder="Leave blank for the full subject" value={config.topic} onChange={event => update('topic', event.target.value)}/></label>
        <SelectField label="Difficulty" value={config.difficulty} options={difficultyOptions} onChange={value => update('difficulty', value)}/>
        <SelectField label="Question source" value={config.origin} options={[[ 'catalog', 'Course question bank' ], [ 'ai', 'AI generation' ]]} onChange={value => update('origin', value)}/>
        <label>Questions<input type="number" required min={1} max={12} value={config.count} onChange={event => update('count', Number(event.target.value))}/></label>
        {config.origin === 'ai' && <>
          <label className="wide">Import study material<input type="file" accept=".txt,.md,.pdf,.docx" disabled={action.busy} onChange={event => {
            const file = event.currentTarget.files[0]
            if (file) action.run(async () => {
              const { importStudyMaterial } = await import('../lib/importStudyMaterial.js')
              const result = await importStudyMaterial(file)
              update('source', result.text)
              setFileName(file.name + (result.partial ? ' (first section)' : ''))
            })
          }}/>{fileName && <small>Imported {fileName}</small>}</label>
          <label className="wide">Source text<textarea rows="3" maxLength={10000} value={config.source} onChange={event => update('source', event.target.value)}/></label>
        </>}
        <div className="wide"><button className="ex-primary" disabled={action.busy || !config.subject}>Generate quiz</button></div>
      </form> : <section className="ex-panel ex-stack">
        <h2>{quiz.title}</h2>
        {quiz.submitted && <p role="status">{score} of {quiz.questions.length} correct.</p>}
        {quiz.questions.map((question, index) => <fieldset className="ex-options" key={index} disabled={Boolean(quiz.submitted) || action.busy}>
          <legend>{index + 1}. {question.prompt}</legend>
          {question.options.map((option, choice) => <label className="ex-option" key={option}>
            <input type="radio" name={`quiz-answer-${index}`} checked={answers[index] === choice} onChange={() => select(index, choice)}/>{option}</label>)}
          {quiz.submitted && <p>{answers[index] === question.correct ? 'Correct.' : `Answer: ${question.options[question.correct]}.`} {question.model}</p>}
        </fieldset>)}
        <div className="ex-row">{quiz.submitted ? <button disabled={action.busy} onClick={() => action.run(async () => {
          display((await exploreApi(`quizzes/${quiz.id}/retry`, {})).quiz)
          await refreshHistory()
        })}>Retry this quiz</button> : <>
          <button disabled={action.busy} onClick={() => save(false)}>Save progress</button>
          <button className="ex-primary" disabled={action.busy || !Object.keys(answers).length} onClick={() => save(true)}>Submit quiz</button>
        </>}</div>
      </section>}
    </div>
  </ExplorePage>
}
