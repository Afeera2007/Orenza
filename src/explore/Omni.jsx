import { useEffect, useRef, useState } from 'react'
import { Icon } from '../Interface.jsx'
import { difficultyOptions } from './config.js'
import { ExplorePage, ResourceList, SelectField, SubjectField } from './shared.jsx'
import { exploreApi, useAction, useResourceList } from './data.js'
import { algorithmNames, runAlgorithm } from './algorithms.js'
import DiagramGraph from './DiagramGraph.jsx'

const modes = [
  ['Learn', 'Build a structured explanation.'], ['Ask', 'Discuss your topic with AI Tutor.', 'AI Tutor'],
  ['Visualize', 'Build and save a diagram for this topic.'],
  ['Knowledge Arena', 'Play a quiz on this topic.', 'Knowledge Arena'],
  ['Listen', 'Hear the explanation aloud.'], ['Revise', 'Review using evidence from your journey.'],
  ['Practise Viva', 'Answer an oral-exam question.'],
  ['Study Plan', 'Schedule a study session in the planner.', 'Study Planner'],
]
const arrayAlgorithms = ['Binary search', 'Linear search', 'Bubble sort', 'Selection sort', 'Insertion sort']
const empty = seed => ({ id: null, title: seed?.topic || '', source: seed?.source || '', subject: seed?.subject || '',
  difficulty: seed?.difficulty || 'Mixed', objective: '', activities: {} })

function speak(text) {
  if (!('speechSynthesis' in window)) throw new Error('Read aloud is unavailable in this browser.')
  window.speechSynthesis.cancel()
  window.speechSynthesis.speak(new SpeechSynthesisUtterance(text.slice(0, 6000)))
}

function offlineDiagram(topic, format, source) {
  const details = (source || topic).split(/[.!?\n]+/).map(value => value.trim()).filter(Boolean)
  const kind = format === 'Auto' ? 'Mind map' : format
  const templates = {
    'Mind map': {
      labels: [topic, 'Core idea', 'How it works', 'Example', 'Where it is used'],
      descriptions: [`Central topic: ${topic}.`, 'The main principle or definition.', 'The important steps or parts.', 'A practical example that applies the idea.', 'Common uses and related topics.'],
      edges: [[0, 1], [0, 2], [0, 3], [0, 4]],
    },
    Flowchart: {
      labels: ['Start', 'Read input', 'Apply the process', 'Check the result', 'Finish', 'Adjust and repeat'],
      descriptions: [`Begin working on ${topic}.`, 'Identify the data or question to work with.', 'Follow the rule or steps for the topic.', 'Is the expected condition satisfied?', 'Return or show the result.', 'Change the input or step, then check again.'],
      edges: [[0, 1], [1, 2], [2, 3], [3, 4], [3, 5], [5, 2]],
    },
    Layers: {
      labels: ['Presentation layer', 'Application layer', 'Service layer', 'Data layer', 'Infrastructure layer'],
      descriptions: ['The user-facing part of the system.', `Handles the ${topic} workflow and rules.`, 'Provides reusable operations to other layers.', 'Stores and retrieves the required information.', 'Supplies the runtime, network, and hardware.'],
      edges: [[0, 1], [1, 2], [2, 3], [3, 4]],
    },
    'Entity relationships': {
      labels: ['Learner entity', 'Enrollment relationship', 'Course entity'],
      descriptions: ['A learner has a unique learner ID and profile details.', 'Enrollment connects a learner to a course and stores the join date.', 'A course has a unique course ID, title, and level.'],
      edges: [[0, 1], [1, 2]],
    },
    Architecture: {
      labels: ['Client', 'Web application', 'API', 'AI service', 'Database'],
      descriptions: [`The learner uses the ${topic} interface here.`, 'Displays screens and collects input.', 'Validates requests and coordinates the workflow.', 'Processes the request and returns a result.', 'Stores accounts and saved learning data.'],
      edges: [[0, 1], [1, 2], [2, 3], [2, 4]],
    },
  }
  const template = templates[kind] || templates['Mind map']
  const nodes = template.labels.map((label, index) => ({
    label,
    detail: kind === 'Mind map' && index === 1 && details[0] && details[0].toLowerCase() !== topic.toLowerCase()
      ? details[0] : template.descriptions[index],
    example: kind === 'Entity relationships' && index === 1 ? 'One learner can enroll in multiple courses.' : '',
  }))
  return { format: kind, nodes, edges: template.edges }
}

export default function Omni({ seed, courses, open }) {
  const [session, setSession] = useState(() => empty(seed))
  const [resource, setResource] = useState(null)
  const [tool, setTool] = useState('Learn')
  const [viva, setViva] = useState('')
  const [listening, setListening] = useState(false)
  const [path, setPath] = useState([])
  const [brief, setBrief] = useState(null)
  const [visual, setVisual] = useState(null)
  const [answers, setAnswers] = useState({})
  const [graded, setGraded] = useState(false)
  const [loadError, setLoadError] = useState('')
  const [visualView, setVisualView] = useState({ selected: 0, scale: 1 })
  const visualSvg = useRef(null)
  const visualViewport = useRef(null)
  const action = useAction()
  const list = useResourceList('omni')
  const valid = Boolean(session.title.trim())
  const completed = modes.filter(([mode]) => session.activities[mode]?.completed).length
  const next = ['Learn', 'Visualize', 'Revise']
    .find(mode => !session.activities[mode]?.completed)

  useEffect(() => () => window.speechSynthesis?.cancel(), [])

  async function load(id) {
    const { item } = await exploreApi('resources/omni/' + id)
    setSession(item)
    setResource(null)
    setVisual(null)
    setPath([])
    setBrief(null)
  }

  function startNew() {
    setSession(empty())
    setResource(null)
    setVisual(null)
    setPath([])
    setBrief(null)
  }

  async function remove(item) {
    if (!window.confirm(`Remove "${item.title}" from your recent journeys?`)) return
    await exploreApi(`resources/omni/${item.id}/delete`, {})
    if (session.id === item.id) startNew()
    // Removing the only item on a later page moves back a page; otherwise reload the current page.
    if (list.items.length === 1 && list.page > 0) list.setPage(list.page - 1)
    else list.refresh()
  }

  useEffect(() => {
    const id = seed?.resource || seed?.session
    if (!id) return
    let active = true
    exploreApi('resources/omni/' + id).then(({ item }) => {
      if (active) setSession(item)
    }).catch(error => { if (active) setLoadError(error.message) })
    return () => { active = false }
  }, [seed?.resource, seed?.session])

  async function save(current = session) {
    const { id, updated, title, subject, difficulty, objective, source } = current
    const { item } = await exploreApi('resources/omni/save', { id, updated, title, content: { subject, difficulty, objective, source } })
    setSession(item)
    list.refresh()
    return item
  }

  async function record(id, mode, reference) {
    const { activities } = await exploreApi(`omni/${id}/activity`, { mode, reference })
    setSession(previous => ({ ...previous, activities }))
  }

  async function generate(current, mode, answer = '') {
    const output = await exploreApi(`omni/${current.id}/generate`, { mode, answer: answer.slice(0, 600) })
    setResource(output)
    return output
  }

  function launch(mode) {
    action.run(async () => {
      const current = await save()
      if (mode === 'Visualize') {
        await record(current.id, mode)
        setResource(null)
        setVisual({ topic: current.title, format: 'Auto', algorithm: algorithmNames[0], values: '8, 3, 6, 1, 9', target: '9', diagram: null, steps: null, stepIndex: 0, saved: false, notice: '' })
        return
      }
      const target = modes.find(item => item[0] === mode)[2]
      await record(current.id, mode)
      if (target) {
        const entry = current.activities[mode]
        const canOpen = mode === 'Knowledge Arena'
        open(target, current.subject, { session: current.id, mode, topic: current.title, subject: current.subject,
          source: current.source, difficulty: current.difficulty, resource: canOpen ? entry?.reference : null })
      } else {
        const studyMode = mode === 'Listen' ? 'Learn' : mode
        const saved = mode !== 'Practise Viva' && current.activities[studyMode]?.completed
          ? await exploreApi(`omni/${current.id}/responses/${encodeURIComponent(studyMode)}`) : null
        const value = saved?.body ? saved : await generate(current, studyMode)
        setTool(studyMode)
        setResource(value)
        if (mode === 'Listen') { speak(value.body); setListening(true) }
      }
    })
  }

  function buildVisualization() {
    action.run(async () => {
      const current = await save()
      if (visual.format === 'Algorithm') {
        const values = visual.values.split(',').map(value => Number(value.trim()))
        const rawValues = visual.values.split(',').map(value => value.trim())
        if (values.length < 2 || values.length > 12 || rawValues.some(value => !value) || values.some(value => !Number.isFinite(value))) {
          setVisual(previous => ({ ...previous, notice: 'Enter 2 to 12 numbers separated by commas.' }))
          return
        }
        const target = Number(visual.target)
        if (['Binary search', 'Linear search'].includes(visual.algorithm) && (!visual.target.trim() || !Number.isFinite(target))) {
          setVisual(previous => ({ ...previous, notice: 'Enter a numeric value to search for.' }))
          return
        }
        const steps = runAlgorithm(visual.algorithm, values, target)
        setVisual(previous => ({ ...previous, topic: current.title, steps, stepIndex: 0,
          diagram: { format: 'Algorithm', algorithm: visual.algorithm }, saved: false, notice: '' }))
        return
      }
      let diagram
      let notice = ''
      try {
        diagram = await exploreApi('visuals/generate', {
          topic: current.title,
          source: [current.objective, current.source].filter(Boolean).join('\n\n'),
          format: visual.format,
        })
      } catch (error) {
        diagram = offlineDiagram(current.title, visual.format, [current.objective, current.source].filter(Boolean).join('. '))
        notice = `AI diagram service is unavailable: ${error.message} Showing a type-specific example diagram.`
      }
      setVisual(previous => ({ ...previous, topic: current.title, diagram, steps: null, saved: false, notice }))
      setVisualView({ selected: 0, scale: 1 })
    })
  }

  function saveVisualization() {
    action.run(async () => {
      const current = await save()
      const { item } = await exploreApi('resources/visual/save', {
        title: visual.topic,
        content: visual.format === 'Algorithm'
          ? { format: 'Algorithm', algorithm: visual.algorithm }
          : visual.diagram,
      })
      await record(current.id, 'Visualize', item.id)
      setVisual(previous => ({ ...previous, saved: true }))
    })
  }

  function generateBrief() {
    action.run(async () => {
      const current = await save()
      const result = await exploreApi(`omni/${current.id}/brief`, {})
      setBrief({ ...result, title: current.title, sessionId: current.id })
      setAnswers({})
      setGraded(false)
    })
  }

  function update(patch) {
    setSession(previous => ({ ...previous, ...patch }))
    if ('title' in patch || 'source' in patch || 'objective' in patch) setVisual(null)
  }

  return <ExplorePage title="Omni Mode" icon="tutor" description="Explore a topic with explanations, diagrams, and practice." action={action}>
    {loadError && <p role="alert">{loadError}</p>}
    <div className="ex-split">
      <ResourceList title="Recent journeys" list={list} selected={session.id} onOpen={id => action.run(() => load(id))}
        onNew={startNew} onRemove={item => action.run(() => remove(item))} busy={action.busy}/>
      <form className="ex-panel ex-form ex-core" onSubmit={event => { event.preventDefault(); action.run(() => save()) }}>
        <div className="ex-row wide"><span className="glass-icon"><Icon name="tutor" size={24}/></span><h2>Choose a topic to master</h2></div>
        <label className="wide">Learning topic<input required maxLength={160} value={session.title} onChange={event => update({ title: event.target.value })} placeholder="What do you want to master today?"/></label>
        <SubjectField optional value={session.subject} courses={courses} onChange={value => update({ subject: value })}/>
        <SelectField label="Difficulty" value={session.difficulty} options={difficultyOptions} onChange={value => update({ difficulty: value })}/>
        <details className="wide omni-material">
          <summary>Add an objective or source</summary>
          <div className="ex-row omni-course-topics">{courses.map(course => <button key={course.id} type="button"
            onClick={() => update({ title: course.title, subject: course.id })}>{course.title}</button>)}</div>
          <label>Learning objective<input maxLength={300} value={session.objective} onChange={event => update({ objective: event.target.value })}/></label>
          <label>Optional source<textarea rows="3" maxLength={10000} value={session.source} onChange={event => update({ source: event.target.value })}/></label>
          <label>Import learning material<input type="file" accept=".txt,.md,.pdf,.docx" disabled={action.busy} onChange={event => {
          const file = event.currentTarget.files[0]
          if (file) action.run(async () => {
            const { importStudyMaterial } = await import('../lib/importStudyMaterial.js')
            const imported = await importStudyMaterial(file)
            update({ source: imported.text, title: session.title || file.name.replace(/\.[^.]+$/, '').slice(0, 160) })
          })
          }}/></label>
        </details>
        <div className="ex-row wide">
          <button type="button" className="ex-primary" disabled={action.busy || !valid} onClick={generateBrief}>Generate study brief</button>
          <button disabled={action.busy || !valid}>{session.id ? 'Save journey' : 'Save new journey'}</button>
          {session.id && <button type="button" disabled={action.busy} onClick={() => {
            if (!window.confirm('Delete this journey and its saved responses?')) return
            action.run(async () => {
              await exploreApi(`resources/omni/${session.id}/delete`, {})
              setSession(empty()); setResource(null); setVisual(null); setPath([]); setBrief(null); list.refresh()
            })
          }}>Delete journey</button>}</div>
      </form>
    </div>
    {brief && <section className="ex-panel ex-stack omni-brief">
      <h2>{brief.title} · Study brief</h2><p className="ex-result">{brief.explanation}</p>
      <div className="ex-card-grid">
        <article className="ex-panel ex-stack"><h3>Key concepts</h3><ul>{brief.concepts.map((idea, index) => <li key={index}>{idea}</li>)}</ul></article>
        <article className="ex-panel ex-stack"><h3>Revision notes</h3><p>{brief.notes}</p></article>
        <article className="ex-panel ex-stack"><h3>Study plan</h3><ol>{brief.plan.map((step, index) => <li key={index}>{step}</li>)}</ol>
          <button onClick={() => open('Study Planner', null, { topic: brief.title, session: brief.sessionId })}>Open study planner</button></article>
      </div>
      <h3>Practice quiz</h3>
      {brief.questions.map((question, index) => <fieldset className="ex-panel ex-options" key={index} disabled={graded}>
        <legend>{question.prompt}</legend>
        {question.options.map((option, value) => <label key={option} className="ex-option"><input type="radio" name={`brief-${index}`} checked={answers[index] === value}
          onChange={() => setAnswers(previous => ({ ...previous, [index]: value }))}/>{option}</label>)}
        {graded && <p>{answers[index] === question.correct ? 'Correct.' : `Answer: ${question.options[question.correct]}.`} {question.model}</p>}
      </fieldset>)}
      {graded ? <p role="status">{brief.questions.filter((question, index) => answers[index] === question.correct).length} of {brief.questions.length} correct.</p> :
        <button className="ex-primary" disabled={Object.keys(answers).length !== brief.questions.length} onClick={() => setGraded(true)}>Check quiz answers</button>}
    </section>}
    {visual && <section className="ex-panel ex-stack omni-visualizer">
      <h2>Visualize: {visual.topic}</h2>
      <p>Build a concept diagram or step through an algorithm. Algorithm demonstrations work offline.</p>
      <SelectField label="Diagram type" value={visual.format} options={['Auto', 'Mind map', 'Flowchart', 'Layers', 'Entity relationships', 'Architecture', 'Algorithm']}
        onChange={format => setVisual(previous => ({ ...previous, format, diagram: null, steps: null, notice: '', saved: false }))}/>
        {visual.format === 'Algorithm' && <>
        <SelectField label="Algorithm" value={visual.algorithm} options={algorithmNames}
          onChange={algorithm => setVisual(previous => ({ ...previous, algorithm, steps: null, diagram: null, saved: false }))}/>
        {arrayAlgorithms.includes(visual.algorithm) && <label>Input values<input aria-label="Input values" value={visual.values} onChange={event => setVisual(previous => ({ ...previous, values: event.target.value, steps: null, saved: false }))}/></label>}
        {['Binary search', 'Linear search'].includes(visual.algorithm) && <label>Search value<input aria-label="Search value" type="number" value={visual.target}
          onChange={event => setVisual(previous => ({ ...previous, target: event.target.value, steps: null, saved: false }))}/></label>}
      </>}
      <button className="ex-primary" disabled={action.busy} onClick={buildVisualization}>Build visualization</button>
      {visual.notice && <p role="status">{visual.notice}</p>}
      {visual.steps && <div className="ex-algorithm-simulation" aria-live="polite">
        <p><strong>Step {visual.stepIndex + 1} of {visual.steps.length}</strong></p>
        <p className="ex-result">{visual.steps[visual.stepIndex]}</p>
        <div className="ex-row">
          <button disabled={visual.stepIndex === 0} onClick={() => setVisual(previous => ({ ...previous, stepIndex: previous.stepIndex - 1 }))}>Previous step</button>
          <button disabled={visual.stepIndex >= visual.steps.length - 1} onClick={() => setVisual(previous => ({ ...previous, stepIndex: previous.stepIndex + 1 }))}>Next step</button>
          <button onClick={() => setVisual(previous => ({ ...previous, stepIndex: 0 }))}>Reset</button>
        </div>
      </div>}
      {visual.diagram && <>
        <p className="ex-badge">{visual.diagram.format}</p>
        {visual.format !== 'Algorithm' && <>
          <div className="ex-diagram" ref={visualViewport} tabIndex={0} aria-label="Scrollable concept diagram">
            <DiagramGraph graph={visual.diagram} svg={visualSvg} scale={visualView.scale} selected={visualView.selected} semantic
              onSelect={selected => setVisualView(previous => ({ ...previous, selected }))}/>
          </div>
          <div className="ex-row">
            <button disabled={visualView.scale <= .5} onClick={() => setVisualView(previous => ({ ...previous, scale: previous.scale - .25 }))}>Zoom out</button>
            <button disabled={visualView.scale >= 2} onClick={() => setVisualView(previous => ({ ...previous, scale: previous.scale + .25 }))}>Zoom in</button>
            <button onClick={() => { setVisualView({ selected: 0, scale: 1 }); visualViewport.current?.scrollTo(0, 0) }}>Reset view</button>
            <button onClick={() => action.run(() => visualViewport.current?.requestFullscreen())}>Fullscreen</button>
          </div>
          <h3>{visual.diagram.nodes[visualView.selected]?.label}</h3>
          <p>{visual.diagram.nodes[visualView.selected]?.detail}</p>
          {visual.diagram.nodes[visualView.selected]?.example && <p>Example: {visual.diagram.nodes[visualView.selected].example}</p>}
        </>}
        <button disabled={action.busy || visual.saved} onClick={saveVisualization}>{visual.saved ? 'Saved to this journey' : 'Save visualization to journey'}</button>
      </>}
    </section>}
    <section className="ex-panel ex-stack">
      <h2>Learning modes</h2>
      {!valid && <p>Enter a topic to start a learning activity.</p>}
      {session.id && <><p>{completed} saved or completed activities in this journey.</p>
        <progress className="ex-progress" aria-label="Journey activities completed" max={modes.length} value={completed}/>
        <div className="ex-row">
          {next && <button className="ex-primary" disabled={action.busy || !valid} onClick={() => launch(next)}>Continue with {next}</button>}
          <button disabled={action.busy} onClick={() => action.run(async () =>
            setPath((await exploreApi(`omni/${session.id}/path`, {})).path))}>Suggest a learning path</button>
        </div></>}
      {path.length > 0 && <ol>{path.map(({ mode, reason }) => <li key={mode}><button disabled={action.busy || !valid} onClick={() => launch(mode)}>{mode}</button> {reason}</li>)}</ol>}
      <div className="ex-mode-grid">{modes.map(([mode, detail]) => <button key={mode} disabled={!valid || action.busy} onClick={() => launch(mode)}>
        <strong>{mode}</strong><br/><small>{detail}</small>
        {session.activities[mode] && <><br/><small>{session.activities[mode].completed ? 'Completed or saved' : 'Opened'}</small></>}
      </button>)}</div>
      {listening && <button onClick={() => { window.speechSynthesis?.cancel(); setListening(false) }}>Stop reading aloud</button>}
    </section>
    {resource && <section className="ex-panel ex-stack">
      <h2>{tool} · {session.title}</h2><p className="ex-result">{resource.body}</p>
      {tool === 'Practise Viva' && <><label>Viva response<textarea maxLength={600} rows={4} value={viva} onChange={event => setViva(event.target.value)}/></label>
        <button disabled={action.busy || !viva.trim()} onClick={() => action.run(() => generate(session, tool, (resource.body + '\nResponse: ' + viva).slice(-600)))}>Check viva response</button></>}
      <button className="ex-primary" disabled={action.busy || !session.id} onClick={() => action.run(async () => {
        const { activities } = await exploreApi(`omni/${session.id}/responses/${encodeURIComponent(tool)}`, { body: resource.body })
        setSession(previous => ({ ...previous, activities }))
        list.refresh()
      })}>Save response to journey</button>
    </section>}
  </ExplorePage>
}
