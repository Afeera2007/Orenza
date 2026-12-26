import { useEffect, useState } from 'react'
import { Icon, Loading } from '../Interface.jsx'
import { QuestionActions, QuestionBody } from './QuestionContent.jsx'
import { examDate, plural, semesterName } from './format.js'
import { useExamData, useQuestionToggles } from './useExamData.js'

// One university question paper, laid out like the printed paper: header, parts, numbered questions and marks.
export default function PaperViewer({ paperId, focus, onClose, onOpen, onError, onSaved }) {
  const state = useExamData(`exam-preparation/papers/${encodeURIComponent(paperId)}`)
  const toggles = useQuestionToggles({ onError, onSaved })
  const [collapsed, setCollapsed] = useState([])
  const paper = state.data?.paper

  useEffect(() => {
    if (!paper) return
    const target = focus && document.getElementById(`exam-q-${focus}`)
    if (target) target.scrollIntoView({ block: 'center' })
    else document.getElementById('exam-viewer')?.scrollIntoView({ block: 'start' })
  }, [paper, focus])

  const toolbar = <div className="exam-viewer-toolbar exam-no-print">
    <button type="button" onClick={onClose}><Icon name="arrow" size={16}/>All papers</button>
    {paper && <div>
      <button type="button" disabled={!paper.previous} onClick={() => onOpen(paper.previous)}>Previous paper</button>
      <button type="button" disabled={!paper.next} onClick={() => onOpen(paper.next)}>Next paper</button>
      <button type="button" onClick={() => window.print()}><Icon name="print" size={16}/>Print</button>
    </div>}
  </div>
  if (!paper) return <div className="exam-viewer" id="exam-viewer">{toolbar}
    {state.error ? <p className="exam-help" role="alert">{state.error} <button type="button" onClick={state.reload}>Try again</button></p> : <Loading>Opening question paper…</Loading>}
  </div>

  return <article className="exam-viewer" id="exam-viewer" aria-labelledby="exam-sheet-title">
    {toolbar}
    <div className="exam-sheet">
      <header className="exam-sheet-head">
        {paper.heading && <p className="exam-sheet-heading">{paper.heading}</p>}
        <h3 id="exam-sheet-title">{paper.title}</h3>
        {paper.scheme && !paper.title.includes(paper.scheme) && <p className="exam-sheet-code">({paper.scheme})</p>}
        {paper.paperCode && <p className="exam-sheet-code">{paper.paperCode}</p>}
        <div className="exam-sheet-rule"><span>Time: {paper.duration}</span><span>Max. Marks: {paper.maxMarks}</span></div>
        {paper.instructions && <p className="exam-sheet-instruction">Instruction: {paper.instructions}</p>}
        <ul className="exam-chips" aria-label="Paper details">
          <li>{paper.subject}</li><li>{semesterName(paper.semester)}</li><li>{paper.examType}</li><li>{examDate(paper)}</li><li>{plural(paper.questions, 'question')}</li>
        </ul>
        {(paper.review || paper.semesterNote) && <p className="exam-sheet-note">{[paper.review, paper.semesterNote].filter(Boolean).join(' ')}</p>}
      </header>
      {paper.sections.map(section => {
        const closed = collapsed.includes(section.key)
        return <section className="exam-sheet-section" key={section.key} aria-labelledby={`exam-part-${section.key}`}>
          <h4 id={`exam-part-${section.key}`}><button type="button" className="exam-part-toggle" aria-expanded={!closed}
            onClick={() => setCollapsed(closed ? collapsed.filter(key => key !== section.key) : [...collapsed, section.key])}>
            <span>{section.title}</span><small>{plural(section.questions.length, 'question')}{section.marks ? ` · ${section.marks} marks each` : ''}</small>
            <i aria-hidden="true">{closed ? '+' : '−'}</i></button></h4>
          <div className="exam-part-content" hidden={closed}>
            <div className="exam-part-instruction">
              <div>{section.label && <b>{section.label}</b>} <span>{section.instruction}</span>{section.note && <em>{section.note}</em>}</div>
              {section.scheme && <strong>{section.scheme}</strong>}
            </div>
            <ol className="exam-sheet-questions">{section.questions.map(item => {
              const question = toggles.apply(item)
              return <li key={question.id} id={`exam-q-${question.id}`} className={focus === question.id ? 'is-focus' : undefined}>
                <span className="exam-sheet-number">{question.number}.</span>
                <div className="exam-sheet-body"><QuestionBody question={question}/>
                  <QuestionActions question={question} toggles={toggles} compact/></div>
                <span className="exam-sheet-marks" aria-label={`${question.marks} marks`}>{question.split || question.marks}</span>
              </li>
            })}</ol>
          </div>
        </section>
      })}
      <p className="exam-sheet-source">Source: {paper.source}</p>
    </div>
  </article>
}
