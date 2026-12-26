import { Brand, Icon, StudyIntro } from './Interface.jsx'
import './Landing.css'

const features = [
  ['🤖', 'AI Tutor', 'Ask questions and get answers.'],
  ['📚', 'My Learning', 'Work through courses at your pace.'],
  ['📈', 'Track Progress', 'See your study time and quiz results.'],
  ['👥', 'Group Studies', 'Study together and share links.'],
]

export default function Landing({ navigate }) {
  return <>
    <a className="skip" href="#welcome-heading">Skip to content</a>
    <section className="welcome-stage entry-backdrop entry-split" aria-labelledby="welcome-heading">
      <StudyIntro imageSrc="/orenza-welcome-robot.jpg"/>
      <div className="welcome-content">
        <Brand/>
        <h1 id="welcome-heading" tabIndex={-1}>Learn Smarter.<br/>Stay Consistent.<br/><span>Achieve More.</span></h1>
        <p className="welcome-description">Your AI study companion that helps you learn, practise, and grow every day.</p>
        <ul className="welcome-features" aria-label="Orenza features">
          {features.map(([emoji, title, description]) => <li key={title}>
            <span className="welcome-feature-emoji" aria-hidden="true">{emoji}</span>
            <div><h2>{title}</h2><p>{description}</p></div>
          </li>)}
        </ul>
        <div className="welcome-actions">
          <button className="welcome-start lime-button" onClick={() => navigate('signup')}>
            <span>Get Started</span><Icon name="arrow" size={18}/>
          </button>
          <button className="welcome-sign-in" onClick={() => navigate('login')}>I already have an account</button>
        </div>
      </div>
    </section>
  </>
}
