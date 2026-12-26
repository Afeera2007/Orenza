import { useState } from 'react'
import { Loading } from '../Interface.jsx'
import { QuestionActions, QuestionBody } from './QuestionContent.jsx'
import { plural } from './format.js'
import { useExamData, useQuestionToggles } from './useExamData.js'

// Practise one question at a time from a chosen paper and part, marking each as completed or bookmarking it.
export default function PracticeMode({ subject, papers, onOpenPaper, onError, onSaved }) {
  const [paper, setPaper] = useState('')
  const [section, setSection] = useState('')
  const [remaining, setRemaining] = useState(false)
  const [index, setIndex] = useState(0)
  const params = new URLSearchParams({ course: subject.id, ...(paper && { paper }) })
  const state = useExamData(`exam-preparation/questions?${params}`)
  const toggles = useQuestionToggles({ onError, onSaved })
  const loaded = state.data?.questions ?? []
  // Parts are filtered here so the Section list keeps every part of the chosen paper(s).
  const sections = [...new Set(loaded.map(item => item.section))]
  const all = loaded.filter(item => !section || item.section === section).map(toggles.apply)
  // While "only questions not completed" is on, a question stays in the list until the student moves on.
  const [kept, setKept] = useState(null)
  const list = remaining ? all.filter(item => !item.completed || item.id === kept) : all
  const position = Math.min(index, Math.max(0, list.length - 1))
  const question = list[position]
  const done = all.filter(item => item.completed).length

  function choose(change) { change(); setIndex(0); setKept(null) }
  function move(step) { setIndex(position + step); setKept(null) }

  if (state.data && !loaded.length && !paper) return <p className="exam-empty">There are no university papers to practise for {subject.title} yet.</p>
  return <div className="exam-practice">
    <div className="exam-practice-filters">
      <label>Question paper<select value={paper} onChange={event => choose(() => { setPaper(event.target.value); setSection('') })}>
        <option value="">All papers</option>{papers.map(item => <option key={item.id} value={item.id}>{item.title}</option>)}</select></label>
      <label>Section<select value={section} onChange={event => choose(() => setSection(event.target.value))}>
        <option value="">All parts</option>{sections.map(key => {
          const marks = [...new Set(loaded.filter(item => item.section === key).map(item => item.marks))]
          return <option key={key} value={key}>Part {key} ({marks.join(' / ')} marks)</option>
        })}</select></label>
      <label className="exam-check"><input type="checkbox" checked={remaining} onChange={event => choose(() => setRemaining(event.target.checked))}/>Only questions not completed</label>
    </div>
    {state.error && <p className="exam-help" role="alert">{state.error} <button type="button" onClick={state.reload}>Try again</button></p>}
    {state.loading && !state.data && <Loading>Loading questions…</Loading>}
    {state.data && <>
      <div className="exam-progress" role="group" aria-label="Practice progress">
        <span>{done} of {plural(all.length, 'question')} completed</span>
        <progress max={all.length || 1} value={done}>{done}</progress>
      </div>
      {!question && <p className="exam-empty">{remaining ? 'You have completed every question here. Turn off the filter to review them again.' : 'No questions match these choices.'}</p>}
      {question && <article className="exam-practice-card" aria-live="polite">
        <header><span>{question.paperTitle}</span><span>{question.sectionTitle}</span><strong>Question {question.number}</strong><span>{plural(question.marks, 'mark')}{question.split ? ` ${question.split}` : ''}</span></header>
        <QuestionBody question={question}/>
        <QuestionActions question={question} toggles={{ ...toggles, toggle: (item, field) => { if (field === 'completed') setKept(item.id); return toggles.toggle(item, field) } }}/>
        <footer>
          <button type="button" disabled={position === 0} onClick={() => move(-1)}>Previous</button>
          <span>{position + 1} of {list.length}</span>
          <button type="button" disabled={position >= list.length - 1} onClick={() => move(1)}>Next</button>
        </footer>
        <button type="button" className="exam-link" onClick={() => onOpenPaper(question.paperId, question.id)}>See this question in the full paper</button>
      </article>}
    </>}
  </div>
}
