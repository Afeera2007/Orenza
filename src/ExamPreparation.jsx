import { useState } from 'react'
import { Icon, Loading, PageHeading } from './Interface.jsx'
import BookmarkedQuestions from './exam/BookmarkedQuestions.jsx'
import ImportantQuestions from './exam/ImportantQuestions.jsx'
import PaperViewer from './exam/PaperViewer.jsx'
import PracticeMode from './exam/PracticeMode.jsx'
import { examDate, plural, semesterName, semesterShort } from './exam/format.js'
import { useExamData } from './exam/useExamData.js'
import './ExamPreparation.css'

const tabs = ['Question Papers', 'Important Questions', 'Practice', 'Bookmarks']

function PaperList({ subject, state, adminPapers, onOpen }) {
  const papers = state.data?.papers ?? []
  if (state.error) return <p className="exam-help" role="alert">{state.error} <button type="button" onClick={state.reload}>Try again</button></p>
  if (!state.data) return <Loading>Loading question papers…</Loading>
  return <>
    {papers.length > 0 && <div className="exam-paper-grid">{papers.map(paper => <article className="exam-paper-card" key={paper.id}>
      <span className="exam-paper-type">{paper.examType}</span>
      <h3>{paper.title}</h3>
      {paper.heading && <p>{paper.heading}</p>}
      <dl>
        <div><dt>Examination</dt><dd>{examDate(paper)}</dd></div>
        <div><dt>Semester</dt><dd>{semesterShort(paper.semester)}</dd></div>
        <div><dt>Questions</dt><dd>{paper.questions}</dd></div>
      </dl>
      <button type="button" className="exam-primary" onClick={() => onOpen(paper.id)}>View question paper</button>
    </article>)}</div>}
    {!papers.length && !adminPapers.length && <p className="exam-empty">No university question papers have been added for {subject.title} yet.</p>}
    {adminPapers.length > 0 && <>
      <h3 className="exam-list-title">Model papers added by your administrator</h3>
      {adminPapers.map(paper => <div className="exam-paper" key={paper.id}><div><h3>{paper.title}</h3>{paper.year && <span>{paper.year}</span>}</div>
        <p className="exam-paper-content">{paper.content}</p></div>)}
    </>}
  </>
}

export default function ExamPreparation({ open }) {
  const subjects = useExamData('exam-preparation/subjects')
  const legacy = useExamData('learning/exam')         // questions and papers typed in the admin panel
  const [semester, setSemester] = useState(1)
  const [chosen, setChosen] = useState('')
  const [tab, setTab] = useState(tabs[0])
  const [viewer, setViewer] = useState(null)
  const [notice, setNotice] = useState('')
  const list = subjects.data?.subjects ?? []
  const semesters = [...new Set(list.map(item => item.semester))]
  const inSemester = list.filter(item => item.semester === semester)
  const subject = inSemester.find(item => item.id === chosen) ?? inSemester.find(item => item.papers) ?? inSemester[0]
  const papers = useExamData(subject ? `exam-preparation/papers?course=${subject.id}` : null)
  const official = subject && legacy.data?.materials?.[subject.title]?.official
  const shared = { subject, onError: setNotice, onSaved: field => { if (field === 'completed') subjects.reload() } }

  function pick(id) {
    setChosen(id)
    setViewer(null)
    setNotice('')
    document.getElementById('exam-workspace')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }
  function openPaper(paperId, focus = null) { setViewer({ paperId, focus }); setNotice('') }
  function keyboard(event, index) {
    const target = { ArrowRight: (index + 1) % tabs.length, ArrowLeft: (index + tabs.length - 1) % tabs.length, Home: 0, End: tabs.length - 1 }[event.key]
    if (target === undefined) return
    event.preventDefault()
    setTab(tabs[target])
    document.getElementById(`exam-tab-${target}`)?.focus()
  }

  return <div className="exam-page">
    <PageHeading icon="exam" title="Exam Preparation">Read previous university question papers, find repeated questions and practise them.</PageHeading>
    {!subjects.data && (subjects.error
      ? <div className="exam-help" role="alert">{subjects.error} <button type="button" onClick={subjects.reload}>Reload</button></div>
      : <Loading>Loading exam materials…</Loading>)}
    {subjects.data && <>
      <section aria-labelledby="exam-subjects-title">
        <div className="exam-section-heading exam-subjects-heading">
          <div><h2 id="exam-subjects-title">Select your subject</h2><p>Question papers for each BCA subject.</p></div>
          <label className="exam-semester">Semester<select value={semester} onChange={event => { setSemester(Number(event.target.value)); setChosen(''); setViewer(null) }}>
            {semesters.map(number => <option key={number} value={number}>{semesterShort(number)}</option>)}</select></label>
        </div>
        <div className="exam-subject-grid">{inSemester.map(item => <button type="button" key={item.id} className="exam-subject-card" aria-pressed={item.id === subject?.id} onClick={() => pick(item.id)}>
          <span className="exam-subject-icon"><Icon name="exam" size={22}/></span>
          <strong>{item.title}</strong>
          <span className="exam-subject-semester">{semesterName(item.semester)}</span>
          <dl><div><dt>Question papers</dt><dd>{item.papers}</dd></div></dl>
          {item.questions > 0 && <span className="exam-subject-progress">{item.completed} of {plural(item.questions, 'question')} practised</span>}
          <span className="exam-subject-cta">{item.papers ? 'View papers' : 'No papers yet'}</span>
        </button>)}</div>
      </section>

      {subject && <section id="exam-workspace" className="exam-workspace" aria-labelledby="exam-workspace-title">
        <div className="exam-workspace-head">
          <div><p className="exam-kicker">{semesterName(subject.semester)}</p><h2 id="exam-workspace-title">{subject.title}</h2></div>
          <button type="button" className="exam-secondary" onClick={() => open('Quiz', null, { topic: subject.title, origin: 'ai' })}>Generate AI practice quiz</button>
        </div>
        {notice && <p className="exam-help" role="alert">{notice} <button type="button" onClick={() => setNotice('')}>Dismiss</button></p>}
        {viewer
          ? <PaperViewer key={viewer.paperId} paperId={viewer.paperId} focus={viewer.focus} onClose={() => setViewer(null)} onOpen={id => openPaper(id)} {...shared}/>
          : <>
            <div className="exam-tabs" role="tablist" aria-label={`${subject.title} preparation`}>{tabs.map((name, index) =>
              <button key={name} id={`exam-tab-${index}`} type="button" role="tab" aria-selected={tab === name} aria-controls="exam-tool-panel"
                tabIndex={tab === name ? 0 : -1} onKeyDown={event => keyboard(event, index)} onClick={() => setTab(name)}>{name}</button>)}</div>
            <div className="exam-tool-panel" id="exam-tool-panel" role="tabpanel" aria-labelledby={`exam-tab-${tabs.indexOf(tab)}`}>
              {tab === 'Question Papers' && <PaperList subject={subject} state={papers} adminPapers={official?.papers ?? []} onOpen={openPaper}/>}
              {tab === 'Important Questions' && <ImportantQuestions key={subject.id} subject={subject} adminQuestions={official?.questions ?? []} onOpenPaper={openPaper}/>}
              {tab === 'Practice' && <PracticeMode key={subject.id} papers={papers.data?.papers ?? []} onOpenPaper={openPaper} {...shared}/>}
              {tab === 'Bookmarks' && <BookmarkedQuestions key={subject.id} onOpenPaper={openPaper} {...shared}/>}
            </div>
          </>}
      </section>}
    </>}
  </div>
}
