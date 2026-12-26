import { useState } from 'react'
import { Loading } from '../Interface.jsx'
import { QuestionBody, QuestionText } from './QuestionContent.jsx'
import { plural, questionLabel } from './format.js'
import { useExamData } from './useExamData.js'

function Occurrence({ item, onOpenPaper }) {
  return <li className="exam-occurrence">
    <div className="exam-occurrence-meta"><strong>{item.paperTitle}</strong><span>{questionLabel(item)} · {plural(item.marks, 'mark')}</span>
      <button type="button" onClick={() => onOpenPaper(item.paperId, item.questionId)}>Open in paper</button></div>
    <QuestionText text={item.text}/>
    {item.figure && <figure className="exam-figure"><img src={item.figure} alt={item.figureAlt || 'Diagram from the original question paper'}/></figure>}
  </li>
}

// Questions that repeat across the subject's papers, questions an administrator marked, and questions seen once.
export default function ImportantQuestions({ subject, adminQuestions = [], onOpenPaper }) {
  const state = useExamData(`exam-preparation/important-questions?course=${subject.id}`)
  const [showSingle, setShowSingle] = useState(false)
  const data = state.data
  if (!data) return state.error ? <p className="exam-help" role="alert">{state.error} <button type="button" onClick={state.reload}>Try again</button></p> : <Loading>Comparing question papers…</Loading>
  const marked = data.marked
  // Questions typed in the admin panel; the copy from learning/exam also carries answer-length guidance.
  const typed = adminQuestions.length ? adminQuestions : data.adminQuestions
  return <div className="exam-important">
    <ul className="exam-legend" aria-label="Summary">
      <li className="is-repeated"><strong>{data.repeated.length}</strong> repeated across papers</li>
      <li className="is-marked"><strong>{marked.length + typed.length}</strong> marked by your administrator</li>
      <li><strong>{data.single.length}</strong> appeared once</li>
    </ul>
    <p className="exam-disclaimer">Orenza compares the wording and topic of every question across {plural(data.papers, 'paper')} for {subject.title}.
      “Same question” means the wording matches; “Similar question” means the same kind of question with different values. Repeats show what has been asked before, not what will be asked.</p>

    <h3 className="exam-list-title">Repeated across papers</h3>
    {data.papers < 2 && <p className="exam-empty">Repeats can be found once two or more papers are added for this subject.</p>}
    {data.papers >= 2 && !data.repeated.length && <p className="exam-empty">No question appears in more than one paper yet.</p>}
    <div className="exam-groups">{data.repeated.map((group, index) => <article className="exam-group" key={index}>
      <header><span className={'exam-match ' + (group.match === 'same' ? 'is-same' : '')}>{group.match === 'same' ? 'Same question' : 'Similar question'}</span>
        <span>In {group.papers} of {data.papers} papers</span><span>{group.marks.join(' / ')} marks</span></header>
      <ol>{group.questions.map(item => <Occurrence key={item.questionId + (item.part || '')} item={item} onOpenPaper={onOpenPaper}/>)}</ol>
    </article>)}</div>

    <h3 className="exam-list-title">Marked important by your administrator</h3>
    {!marked.length && !typed.length && <p className="exam-empty">Your administrator has not marked any questions for this subject.</p>}
    <ol className="exam-plain-list">{marked.map(question => <li key={question.id}>
      <div className="exam-occurrence-meta"><strong>{question.paperTitle}</strong><span>Q{question.number} · {plural(question.marks, 'mark')}</span>
        <button type="button" onClick={() => onOpenPaper(question.paperId, question.id)}>Open in paper</button></div>
      <QuestionBody question={question}/></li>)}
      {typed.map(item => <li key={'admin-' + item.id}>
        <div className="exam-occurrence-meta"><strong>Added by your administrator</strong><span>{[item.chapter, item.marks && `${item.marks} marks`, item.importance && `${item.importance} importance`].filter(Boolean).join(' · ')}</span></div>
        <QuestionText text={item.question}/>{item.guidance && <p className="exam-guidance">{item.guidance}</p>}</li>)}</ol>

    <h3 className="exam-list-title">Appeared once</h3>
    {data.single.length > 0 && <button type="button" className="exam-link" aria-expanded={showSingle} onClick={() => setShowSingle(!showSingle)}>
      {showSingle ? 'Hide' : 'Show'} {plural(data.single.length, 'question')}</button>}
    {showSingle && <ol className="exam-plain-list">{data.single.map(item => <Occurrence key={item.paperId + item.label} item={item} onOpenPaper={onOpenPaper}/>)}</ol>}
    {!data.single.length && <p className="exam-empty">No questions yet.</p>}
  </div>
}
