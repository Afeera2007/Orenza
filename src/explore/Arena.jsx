import { useEffect, useRef, useState } from 'react'
import { difficultyOptions } from './config.js'
import { ExplorePage, SelectField, SubjectField } from './shared.jsx'
import { exploreApi, linkSession, useAction } from './data.js'

const modes = ['Solo challenge', '1v1 challenge', 'Group arena', 'Team battle']

export default function Arena({ seed, courses, accountId }) {
  const [config, setConfig] = useState({ mode: 'Solo challenge', subject: seed?.subject || '', topic: seed?.topic || '',
    difficulty: seed?.difficulty || 'Mixed', count: 3, seconds: 20, origin: seed?.topic ? 'ai' : 'catalog' })
  const [room, setRoom] = useState(null)
  const [code, setCode] = useState('')
  const [history, setHistory] = useState([])
  const [historyMatch, setHistoryMatch] = useState(null)
  const [network, setNetwork] = useState('')
  const [clock, setClock] = useState(Date.now)
  const [offset, setOffset] = useState(0)
  const [pollCode, setPollCode] = useState(() => sessionStorage.getItem(`orenza-arena-${accountId}`) || '')
  const latest = useRef(0)
  const linked = useRef('')
  const action = useAction()

  function receive(next) {
    if (next.now < latest.current) return
    latest.current = next.now
    setRoom(next)
    setClock(Date.now())
    setOffset(next.now - Date.now())
    setNetwork('')
  }

  function refreshHistory() {
    return exploreApi('arena').then(data => setHistory(data.rooms)).catch(error => setNetwork(error.message))
  }

  useEffect(() => {
    let live = true
    exploreApi('arena').then(data => {
      if (!live) return
      setHistory(data.rooms)
      const saved = data.rooms.find(item => item.id === seed?.resource)
      if (saved) { setHistoryMatch(saved.id); setPollCode(saved.code) }
    }).catch(error => { if (live) setNetwork(error.message) })
    return () => { live = false }
  }, [seed?.resource])

  useEffect(() => {
    if (!pollCode) return
    let live = true
    let timer
    async function sync() {
      try {
        const { room: next } = await exploreApi(`arena/${pollCode}/sync`, historyMatch ? { match: historyMatch } : {})
        if (live) receive(next)
      } catch (error) {
        if (live) setNetwork(error.message + ' Reconnecting…')
      } finally {
        if (live) timer = setTimeout(sync, 1200)
      }
    }
    sync()
    const interval = setInterval(() => setClock(Date.now()), 250)
    return () => { live = false; clearInterval(interval); clearTimeout(timer) }
  }, [pollCode, historyMatch])

  useEffect(() => {
    if (room?.stage === 'finished' && room.participating && linked.current !== room.match) {
      linked.current = room.match
      refreshHistory()
      linkSession(seed, 'Knowledge Arena', room.match).catch(error => setNetwork(error.message))
    }
  }, [room?.stage, room?.match, room?.participating, seed])

  function enter(next) {
    latest.current = 0
    setHistoryMatch(null)
    setPollCode(next.code)
    sessionStorage.setItem(`orenza-arena-${accountId}`, next.code)
    receive(next)
  }

  function act(operation, data = {}) {
    action.run(async () => receive((await exploreApi(`arena/${room.code}/${operation}`, data)).room))
  }

  function leave() {
    setPollCode('')
    setRoom(null)
    setHistoryMatch(null)
    setNetwork('')
    sessionStorage.removeItem(`orenza-arena-${accountId}`)
  }

  const update = (key, value) => setConfig(previous => ({ ...previous, [key]: value }))
  const seconds = Math.max(0, Math.ceil(((room?.deadline || room?.start || 0) - clock - offset) / 1000))
  return <ExplorePage title="Knowledge Arena" icon="group" description="Play a solo quiz against a computer opponent, or share a private room code with classmates." action={action}>
    {network && <p className="ex-status" role="status">{network}</p>}
    {!pollCode && <div className="ex-split">
      <form className="ex-panel ex-stack" onSubmit={event => {
        event.preventDefault()
        action.run(async () => enter((await exploreApi('arena/join', { code })).room))
      }}><h2>Join a private room</h2><label>Room code<input required maxLength={10} value={code} onChange={event => setCode(event.target.value.toUpperCase())}/></label>
        <button className="ex-primary" disabled={action.busy || code.length !== 10}>Join room</button></form>
      <form className="ex-panel ex-form" onSubmit={event => {
        event.preventDefault()
        action.run(async () => enter((await exploreApi('arena/create', config)).room))
      }}>
        <h2 className="wide">Create a challenge</h2>
        <SelectField label="Arena mode" value={config.mode} options={modes} onChange={value => update('mode', value)}/>
        <SubjectField value={config.subject} courses={courses} onChange={value => update('subject', value)}/>
        <label>Topic<input maxLength={160} value={config.topic} onChange={event => update('topic', event.target.value)}/></label>
        <SelectField label="Difficulty" value={config.difficulty} options={difficultyOptions} onChange={value => update('difficulty', value)}/>
        <SelectField label="Question source" value={config.origin} options={[[ 'catalog', 'Course question bank' ], [ 'ai', 'AI generation' ]]} onChange={value => update('origin', value)}/>
        <label>Number of questions<input type="number" min="1" max="10" required value={config.count} onChange={event => update('count', Number(event.target.value))}/></label>
        <label>Seconds per round<input type="number" min="8" max="90" required value={config.seconds} onChange={event => update('seconds', Number(event.target.value))}/></label>
        <button className="ex-primary wide" disabled={action.busy || !config.subject}>Create arena</button>
      </form>
    </div>}
    {pollCode && !room && <div className="ex-panel ex-row"><p role="status">Connecting to the room…</p><button onClick={leave}>Back to arena</button></div>}
    {room && <section className="ex-panel ex-stack">
      <div className="ex-row"><h2>{room.title}</h2><span className="ex-badge">{room.mode}</span></div>
      {room.mode !== 'Solo challenge' && <p>Private room code <strong>{room.code}</strong></p>}
      <ul className="ex-list">{room.players.map(player => <li key={player.name}>{player.name}{player.mine ? ' (you)' : ''}{player.host ? ' · Host' : ''} · {player.online ? (player.ready ? 'Ready' : 'Connected') : 'Away'}</li>)}</ul>
      <div className="ex-row">
        <button onClick={leave}>Back to arena</button>
        {historyMatch && <button onClick={() => setHistoryMatch(null)}>Return to current room</button>}
        {['lobby', 'finished'].includes(room.stage) && !historyMatch && <>
          {!room.host && <button disabled={action.busy} aria-pressed={room.players.find(item => item.mine)?.ready}
            onClick={() => act('ready', { ready: !room.players.find(item => item.mine)?.ready })}>Toggle ready</button>}
          {room.host && <button className="ex-primary" disabled={action.busy} onClick={() => act('start')}>{room.stage === 'lobby' ? 'Start match' : 'Start rematch'}</button>}
          {!room.host && room.canTakeOver && <button disabled={action.busy} onClick={() => act('host')}>Take over as host</button>}
        </>}
      </div>
      {room.stage === 'starting' && <p role="status">Match starts in {seconds} seconds.</p>}
      {room.stage === 'playing' && <>
        <div className="ex-row"><p>Round {room.index + 1} of {room.count}</p><span className="ex-clock">{seconds}s</span></div>
        <h3>{room.question.prompt}</h3>
        <div className="ex-row">{room.question.options.map((option, index) => <button key={index}
          aria-pressed={room.chosen === index} disabled={action.busy || !room.participating || room.chosen != null || seconds === 0}
          onClick={() => act('answer', { match: room.match, index: room.index, answer: index })}>{option}</button>)}</div>
        {!room.participating && <p>You’re observing this match. Ready up when the next match is available.</p>}
        {room.chosen != null && <p role="status">Answer locked in.</p>}
      </>}
      {room.scores && <div className="ex-stack"><h3>{room.stage === 'finished' ? 'Final scores' : 'Scores after completed rounds'}</h3>
        {room.scores.map(score => <p key={score.name}>{score.name}{score.mine ? ' (you)' : ''}{score.team ? ' · ' + score.team : ''} · {score.points} points</p>)}
        {room.teams && <p>Violet {room.teams.Violet} · Blue {room.teams.Blue}</p>}</div>}
      {room.results && <div className="ex-stack"><h3>Round review</h3>{room.participating && <p>Match XP earned: {room.earnedXp}</p>}
        {room.results.map((item, index) => <details key={index}><summary>{item.prompt}</summary>
          <p>Your answer: {item.options[item.answer] || 'Unanswered'}</p><p>Correct answer: {item.options[item.correct]}</p><p>Review topic: {item.topic}</p></details>)}</div>}
    </section>}
    <section className="ex-panel ex-stack"><h2>Private match history</h2>
      {!history.length && <p>Rooms you join or create appear here.</p>}
      <div className="ex-row">{history.map(item => <button key={item.id || item.code} onClick={() => {
        latest.current = 0
        setRoom(null)
        setHistoryMatch(item.id)
        setPollCode(item.code)
      }}>{item.title}{item.started ? ' · ' + new Date(item.started).toLocaleDateString() : ' · Lobby'}</button>)}</div>
    </section>
  </ExplorePage>
}
