import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { api } from './lib/api.js'

import { Icon, Loading, PageHeading } from './Interface.jsx'
import './Tutor.css'
const TutorAnswer = lazy(() => import('./TutorAnswer.jsx'))
const suggestions = ['What is normalization?', 'Difference between TCP and UDP', 'Explain polymorphism for 5 marks', 'Write a program to check palindrome']
const HISTORY_LIMIT = 10

export default function SearchPanel({ active, seed, courses = [] }) {
  const [pending, setPending] = useState(false)
  const [question, setQuestion] = useState('')
  const [listening, setListening] = useState(false)
  const [scan, setScan] = useState(null)
  const [notice, onNotice] = useState('')
  const [messages, setMessages] = useState([])
  const [style, setStyle] = useState('auto')
  const [subject, setSubject] = useState('')
  const [remember, setRemember] = useState(false)
  const [historyOpen, setHistoryOpen] = useState(false)
  const [history, setHistory] = useState([])
  const scanInput = useRef(null)
  const questionInput = useRef(null)
  const recognition = useRef(null)
  const thread = useRef(null)
  useEffect(() => { if (!active) recognition.current?.abort() }, [active])
  const [appliedSeed, setAppliedSeed] = useState(null)
  if (seed !== appliedSeed) {
    setAppliedSeed(seed)
    if (seed?.topic) setQuestion([`Help me understand ${seed.topic}.`, seed.source].filter(Boolean).join('\n\n').slice(0, 2000))
    if (seed?.subject) setSubject(seed.subject)
  }
  const fileInput = useRef(null)
  useEffect(() => () => { recognition.current?.abort() }, [])
  useEffect(() => () => { if (scan) URL.revokeObjectURL(scan.url) }, [scan])
  // Bring a new reply into view: in a long conversation it arrives below the composer.
  useEffect(() => { if (messages.length) thread.current?.lastElementChild?.scrollIntoView?.({ behavior: 'smooth', block: 'nearest' }) }, [messages.length])

  function toggleMic() {
    if (recognition.current) { recognition.current.stop(); return }
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition
    if (!SpeechRecognition) { onNotice('Voice input is unavailable in this browser. You can type your question instead.'); return }
    const session = new SpeechRecognition()
    session.lang = navigator.language || 'en-IN'
    session.interimResults = false
    session.onstart = () => { setListening(true); onNotice('Listening… Speak your question, then tap the microphone to stop.') }
    session.onresult = event => { const text = event.results[0][0].transcript; setQuestion(previous => `${previous} ${text}`.trim().slice(0, 2000)); onNotice('Voice input added to your question.') }
    session.onerror = event => onNotice(event.error === 'not-allowed' ? 'Microphone access was denied. Allow microphone access in your browser to use voice input.' : 'Voice input could not finish. Please try again or type your question.')
    session.onend = () => { setListening(false); recognition.current = null }
    recognition.current = session
    try { session.start() } catch { recognition.current = null; setListening(false); onNotice('Could not start voice input. Please try again.') }
  }
  function selectImage(event) {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file) return
    if (!['image/png', 'image/jpeg', 'image/webp', 'image/gif'].includes(file.type)) { onNotice('Choose a PNG, JPEG, WebP, or GIF image.'); return }
    if (file.size > 10 * 1024 * 1024) { onNotice('Choose an image smaller than 10 MB.'); return }
    setScan({ url: URL.createObjectURL(file), name: file.name, file })
    onNotice('Image ready. Select Ask Tutor to submit it.')
  }
  async function askTutor(regenerate = false) {
    if (pending) return
    const earlier = regenerate ? messages.slice(0, -2) : messages
    const previous = regenerate ? messages.at(-2) : null
    const prompt = previous?.question ?? question.trim()
    const file = regenerate ? previous?.file : scan?.file
    if (!prompt && !file) {
      onNotice('Enter a question or attach an image.')
      return
    }
    const body = new FormData()
    body.set('question', prompt)
    body.set('style', style)
    body.set('subject', courses.find(course => course.id === subject)?.title || '')
    body.set('save', remember ? 'yes' : 'no')
    if (regenerate && messages.at(-1)?.turnId) body.set('replaceTurn', messages.at(-1).turnId)
    if (file) body.set('image', file)
    body.set('history', JSON.stringify(earlier.slice(-HISTORY_LIMIT).map(({role,text}) => ({role,text:text.slice(0,2000)}))))
    setPending(true)
    onNotice('')
    try {
      const { answer, turnId, subject: detected, label } = await api('tutor/ask', body)
      setMessages([...earlier, {role:'user',text:prompt || 'Explain the attached study question.', question:prompt, attachment:file?.name, file},
        {role:'assistant',text:answer,turnId,meta:[detected, label].filter(Boolean).join(' · ')}])
      if (!regenerate) { setQuestion(''); setScan(null) }
    } catch (error) {
      onNotice(error.message)
    } finally {
      setPending(false)
    }
  }

  async function showHistory() {
    if (historyOpen) { setHistoryOpen(false); return }
    try {
      const { turns } = await api('tutor/history')
      setHistory(turns)
      setHistoryOpen(true)
    } catch (error) { onNotice(error.message) }
  }

  async function clearHistory() {
    if (!window.confirm('Clear your saved tutor replies?')) return
    try {
      await api('tutor/history/clear', {})
      setHistory([])
      setMessages(items => items.map(item => ({ ...item, turnId: null })))
      onNotice('Saved tutor history cleared.')
    } catch (error) { onNotice(error.message) }
  }
  return <div className="tutor-page"><PageHeading title="AI Tutor" icon="tutor">Ask a study question, work through a problem, or attach a photo.</PageHeading>
    <div className="tutor-controls"><label>Subject<select value={subject} onChange={event => setSubject(event.target.value)}><option value="">Detect automatically</option>{courses.map(course => <option value={course.id} key={course.id}>{course.title}</option>)}</select></label>
      <label>Explanation style<select value={style} onChange={event => setStyle(event.target.value)}><option value="auto">Automatic</option><option value="step-by-step">Step-by-step</option><option value="simple">Simple</option><option value="detailed">Detailed</option><option value="socratic">Hints and questions</option></select></label>
      <button type="button" aria-expanded={historyOpen} disabled={pending} onClick={showHistory}>{historyOpen ? 'Hide saved replies' : 'Saved replies'}</button>
      <button type="button" disabled={pending || !messages.length} onClick={() => { setMessages([]); setHistoryOpen(false) }}>New conversation</button>
    </div>
    {historyOpen && <section className="tutor-history" aria-label="Saved replies">
      {history.length ? <>{[...history].reverse().map(turn => <details key={turn.id}><summary>{turn.question}</summary><Suspense fallback={<p>{turn.answer}</p>}><TutorAnswer text={turn.answer}/></Suspense>
        <button type="button" disabled={pending} onClick={() => {
          setMessages([{ role:'user', text:turn.question, question:turn.question }, { role:'assistant', text:turn.answer, turnId:turn.id }])
          setStyle(['auto', 'step-by-step', 'simple', 'detailed', 'socratic'].includes(turn.style) ? turn.style : 'auto'); setSubject(courses.find(course => course.title === turn.subject)?.id || ''); setHistoryOpen(false)
        }}>Continue from reply</button></details>)}<button type="button" disabled={pending} onClick={clearHistory}>Clear saved replies</button></> :
        <p>Saved replies appear here when you opt in before sending a question.</p>}
    </section>}
    {!messages.length && <><div className="tutor-intro"><img src="/orenza-study-robot-720.jpg" alt=""/><div><h2>What are you working on?</h2><p>Start with a question or choose a prompt below.</p></div></div>
    <div className="prompt-list">{suggestions.map(prompt => <button key={prompt} disabled={pending} onClick={() => { setQuestion(prompt); questionInput.current?.focus() }}>{prompt}</button>)}</div></>}
    <form className="composer" onSubmit={event => { event.preventDefault(); askTutor() }}><label className="dash-sr" htmlFor="study-question">Your study question</label><textarea ref={questionInput} id="study-question" maxLength={2000} disabled={pending} placeholder={listening ? 'Listening…' : 'Type your study question… (Enter to ask, Shift+Enter for a new line)'} value={question} onChange={e => setQuestion(e.target.value)}
      onKeyDown={event => {
        // Enter asks the question; Shift+Enter adds a line. Keep Enter for input-method composition.
        if (event.key !== 'Enter' || event.shiftKey || event.nativeEvent.isComposing) return
        event.preventDefault()
        event.currentTarget.form.requestSubmit()
      }}/>
    {scan && <div className="tutor-attached"><img src={scan.url} alt="Attached question"/><span>{scan.name}</span><button type="button" aria-label="Remove attachment" disabled={pending} onClick={() => { setScan(null); onNotice('') }}>×</button></div>}
    <div className="compose-tools"><button type="button" aria-label="Attach image" disabled={pending} onClick={() => fileInput.current.click()}><Icon name="attach"/><span>Attach</span></button><button type="button" aria-label="Use camera" disabled={pending} onClick={() => scanInput.current.click()}><Icon name="camera"/><span>Camera</span></button><button type="button" aria-pressed={listening} aria-label={listening ? 'Stop voice input' : 'Start voice input'} disabled={pending} onClick={toggleMic}><Icon name="mic"/><span>{listening ? 'Stop' : 'Voice'}</span></button><button className="studio-button" type="submit" disabled={pending || (!question.trim() && !scan)}>Ask Tutor <Icon name="arrow" size={17}/></button></div>
    <input hidden ref={fileInput} type="file" aria-label="Choose question image" accept="image/png,image/jpeg,image/webp,image/gif" onChange={selectImage}/><input hidden ref={scanInput} type="file" aria-label="Capture question image" accept="image/*" capture="environment" onChange={selectImage}/></form>
    <label className="tutor-remember"><input type="checkbox" checked={remember} disabled={pending} onChange={event => setRemember(event.target.checked)}/> Save new replies to my account</label>
    {pending && <Loading>Orenza is thinking…</Loading>}{notice && <p className="dash-notice" role="status">{notice}</p>}
    <div className="tutor-thread" ref={thread} role="log" aria-label="Tutor conversation">{messages.map(({role,text,attachment,meta},index) => <article key={index} className={'tutor-message '+role}><strong>{role === 'user' ? 'You' : 'Orenza'}</strong>{meta && <span className="tutor-message-meta">{meta}</span>}{role === 'assistant' ? <>
      <Suspense fallback={<p>{text}</p>}><TutorAnswer text={text}/></Suspense>
      <div className="tutor-controls"><button type="button" onClick={async () => {
        try { await navigator.clipboard.writeText(text); onNotice('Reply copied.') } catch { onNotice('Clipboard unavailable. You can select and copy the reply.') }
      }}>Copy reply</button>{index === messages.length - 1 && <button type="button" disabled={pending} onClick={() => askTutor(true)}>Regenerate</button>}</div>
    </> : <p>{text}{attachment && <small> · {attachment}</small>}</p>}</article>)}</div>
    <p className="tutor-foot">Groq processes submitted questions and attachments. Saved replies include the question and answer text. Images aren’t saved to your Orenza account.</p>
  </div>
}
