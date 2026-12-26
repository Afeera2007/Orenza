import TutorAnswer from '../TutorAnswer.jsx'
import { Icon } from '../Interface.jsx'

// Question text exactly as stored: line breaks are kept and $...$ is rendered as mathematics (matrices, formulas).
export function QuestionText({ text }) {
  return text ? <div className="exam-q-text"><TutorAnswer text={text}/></div> : null
}

function Figure({ src, alt }) {
  return <figure className="exam-figure"><img src={src} alt={alt || 'Diagram from the original question paper'}/></figure>
}

export function ReviewNote({ note }) {
  return note ? <p className="exam-review-note"><strong>Requires manual verification:</strong> {note}</p> : null
}

// Model answer, hidden until the student asks for it so they can try the question first.
export function ModelAnswer({ answer }) {
  return answer ? <details className="exam-answer">
    <summary>Show model answer</summary>
    <div className="exam-answer-body"><TutorAnswer text={answer}/></div>
    <p className="exam-answer-note">Model answer written for practice. Check it with your teacher or textbook before the exam.</p>
  </details> : null
}

// The full question: its text, every sub-question with its marks, diagrams and verification notes.
export function QuestionBody({ question }) {
  return <>
    <QuestionText text={question.text}/>
    {question.parts?.length > 0 && <ol className="exam-parts">{question.parts.map(part => <li key={part.label}>
      <span className="exam-part-label">{part.label}</span>
      <div className="exam-part-body"><QuestionText text={part.text}/>{part.figure && <Figure src={part.figure} alt={part.figureAlt}/>}<ReviewNote note={part.review}/></div>
      {part.marks ? <span className="exam-part-marks" aria-label={`${part.marks} marks`}>{part.marks}</span> : null}
    </li>)}</ol>}
    {question.figure && <Figure src={question.figure} alt={question.figureAlt}/>}
    <ReviewNote note={question.review}/>
    <ModelAnswer answer={question.answer}/>
  </>
}

// Bookmark and completed switches. `question` already includes the student's latest changes.
export function QuestionActions({ question, toggles, compact = false }) {
  const { toggle, busy } = toggles
  return <div className={'exam-q-actions' + (compact ? ' is-compact' : '')}>
    <button type="button" aria-pressed={question.bookmarked} disabled={busy === question.id + 'bookmarked'} onClick={() => toggle(question, 'bookmarked')}>
      <Icon name="bookmark" size={16}/>{question.bookmarked ? 'Bookmarked' : 'Bookmark'}</button>
    <button type="button" aria-pressed={question.completed} disabled={busy === question.id + 'completed'} onClick={() => toggle(question, 'completed')}>
      <Icon name="check" size={16}/>{question.completed ? 'Completed' : 'Mark as completed'}</button>
  </div>
}
