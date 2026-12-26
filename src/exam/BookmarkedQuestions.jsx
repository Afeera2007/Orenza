import { Loading } from '../Interface.jsx'
import { QuestionActions, QuestionBody } from './QuestionContent.jsx'
import { plural } from './format.js'
import { useExamData, useQuestionToggles } from './useExamData.js'

// Questions the student bookmarked for revision in this subject, newest first.
export default function BookmarkedQuestions({ subject, onOpenPaper, onError, onSaved }) {
  const state = useExamData(`exam-preparation/bookmarks?course=${subject.id}`)
  const toggles = useQuestionToggles({ onError, onSaved })
  if (!state.data) return state.error ? <p className="exam-help" role="alert">{state.error} <button type="button" onClick={state.reload}>Try again</button></p> : <Loading>Loading bookmarks…</Loading>
  // A question stays visible after its bookmark is removed, so it can be bookmarked again straight away.
  const questions = state.data.questions.map(toggles.apply)
  if (!questions.length) return <p className="exam-empty">No bookmarks yet. Use Bookmark on any question in a paper or in Practice to save it here for revision.</p>
  return <ol className="exam-plain-list">{questions.map(question => <li key={question.id}>
    <div className="exam-occurrence-meta"><strong>{question.paperTitle}</strong><span>{question.sectionTitle} · Q{question.number} · {plural(question.marks, 'mark')}</span>
      <button type="button" onClick={() => onOpenPaper(question.paperId, question.id)}>Open in paper</button></div>
    <QuestionBody question={question}/>
    <QuestionActions question={question} toggles={toggles} compact/>
  </li>)}</ol>
}
