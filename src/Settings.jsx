import { PageHeading } from './Interface.jsx'
import { useEffect, useState } from 'react'
import { api } from './lib/api.js'
import './Settings.css'

const defaults = { notifications: true, reminders: false }
function Icon({ type = 'profile' }) {
  return (
    <svg
      className="settings-icon"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.6"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {type === 'profile' ? (
        <>
          <circle cx="12" cy="7" r="4" />
          <path d="M4 21v-2a8 8 0 0 1 16 0v2" />
        </>
      ) : type === 'bell' ? (
        <>
          <path d="M5 9a7 7 0 0 1 14 0c0 7 3 7 3 8H2c0-1 3-1 3-8ZM10 21h4" />
        </>
      ) : type === 'lock' ? (
        <>
          <rect x="4" y="10" width="16" height="11" rx="2" />
          <path d="M8 10V6a4 4 0 0 1 8 0v4M12 14v3" />
        </>
      ) : type === 'logout' ? (
        <>
          <path d="M9 3H4v18h5M10 12h11m-4-4 4 4-4 4" />
        </>
      ) : type === 'reset' ? (
        <>
          <path d="M3 4v6h6M3 10a9 9 0 1 1 1 8" />
        </>
      ) : (
        <>
          <path d="M4 3h14l3 3v15H3V3h1ZM7 3v6h10V3M7 21v-8h10v8" />
        </>
      )}
    </svg>
  )
}
export default function Settings({ user, onUserUpdate, onLogout }) {
  const [name, setName] = useState(user.name)
  const [email, setEmail] = useState(user.email)
  const [preferences, setPreferences] = useState(defaults)
  const [preferencesBusy, setPreferencesBusy] = useState(true)
  const [panel, setPanel] = useState(null)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  useEffect(() => {
    let current = true
    api('preferences')
      .then(data => {
        if (current) setPreferences(data.preferences)
      })
      .catch(error => {
        if (current) setError(error.message)
      })
      .finally(() => {
        if (current) setPreferencesBusy(false)
      })
    return () => {
      current = false
    }
  }, [])

  async function savePreferences(next) {
    setError('')
    setMessage('')
    setPreferencesBusy(true)
    try {
      const data = await api('preferences', next)
      setPreferences(data.preferences)
      setMessage('Account preferences saved.')
    } catch (error) {
      setError(error.message)
    } finally {
      setPreferencesBusy(false)
    }
  }
  async function saveProfile(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    setMessage('')
    try {
      const data = await api('auth/profile', { name: name.trim(), email: email.trim() })
      onUserUpdate(data.user)
      setName(data.user.name)
      setEmail(data.user.email)
      setMessage('Profile saved.')
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }
  async function changePassword(event) {
    event.preventDefault()
    const form = event.currentTarget
    const data = Object.fromEntries(new FormData(form))
    setError('')
    setMessage('')
    if (data.password !== data.confirmPassword) {
      setError('New passwords do not match.')
      return
    }
    setBusy(true)
    try {
      const result = await api('auth/change-password', {
        currentPassword: data.currentPassword,
        password: data.password,
      })
      form.reset()
      setPanel(null)
      setMessage(result.message)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="settings-page">
      <PageHeading icon="settings" title="Settings">
        Manage your profile, password and notifications.
      </PageHeading>
      <section className="settings-panel">
        <h2>
          <Icon />
          Profile
        </h2>
        <form className="settings-profile" onSubmit={saveProfile}>
          <label>
            Name
            <input
              name="name"
              value={name}
              onChange={event => setName(event.target.value)}
              autoComplete="name"
              required
              maxLength={80}
            />
          </label>
          <label>
            Email
            <input
              type="email"
              name="email"
              value={email}
              onChange={event => setEmail(event.target.value)}
              autoComplete="email"
              required
              maxLength={150}
              placeholder="Enter your email"
            />
          </label>
          <button className="settings-primary" disabled={busy}>
            <Icon type="save" />
            {busy ? 'Please wait…' : 'Save Profile'}
          </button>
        </form>
      </section>
      <section className="settings-panel">
        <h2>
          <Icon type="bell" />
          Notifications
        </h2>
        {[
          [
            'notifications',
            'Notifications',
            'Receive notifications about your learning activity.',
          ],
          [
            'reminders',
            'Study Reminders',
            'Get reminders to continue your study sessions.',
          ],
        ].map(([id, title, description]) => (
          <div className="settings-preference" key={id}>
            <span className="settings-small-icon">
              <Icon type="bell" />
            </span>
            <div>
              <h3 id={`settings-${id}`}>{title}</h3>
              <p>{description}</p>
            </div>
            <button
              type="button"
              className={`settings-toggle ${preferences[id] ? 'is-on' : ''}`}
              role="switch"
              disabled={preferencesBusy}
              aria-checked={preferences[id]}
              aria-labelledby={`settings-${id}`}
              onClick={() => savePreferences({ ...preferences, [id]: !preferences[id] })}
            >
              <span />
              {preferences[id] ? 'ON' : 'OFF'}
            </button>
          </div>
        ))}
        <p className="settings-hint">
          Preferences are saved to your account. Study reminders appear in the dashboard
          bell.
        </p>
      </section>
      <section className="settings-panel">
        <h2>
          <Icon type="lock" />
          Account
        </h2>
        <div className="settings-account">
          <button
            className="settings-account-row"
            aria-expanded={panel === 'password'}
            onClick={() => {
              setPanel(panel === 'password' ? null : 'password')
              setError('')
              setMessage('')
            }}
          >
            <Icon type="lock" />
            Change Password<span>›</span>
          </button>
          {panel === 'password' && (
            <form className="settings-password" onSubmit={changePassword}>
              <label>
                Current password
                <input
                  type="password"
                  name="currentPassword"
                  autoComplete="current-password"
                  required
                  maxLength={128}
                />
              </label>
              <label>
                New password
                <input
                  type="password"
                  name="password"
                  autoComplete="new-password"
                  required
                  minLength={8}
                  maxLength={128}
                  placeholder="At least 8 characters"
                />
              </label>
              <label>
                Confirm new password
                <input
                  type="password"
                  name="confirmPassword"
                  autoComplete="new-password"
                  required
                  minLength={8}
                  maxLength={128}
                />
              </label>
              <button className="settings-primary" disabled={busy}>
                {busy ? 'Updating…' : 'Update Password'}
              </button>
            </form>
          )}
          <button className="settings-account-row" disabled={busy} onClick={onLogout}>
            <Icon type="logout" />
            Log Out<span>›</span>
          </button>
          <button
            className="settings-account-row settings-reset"
            aria-expanded={panel === 'reset'}
            onClick={() => setPanel(panel === 'reset' ? null : 'reset')}
          >
            <Icon type="reset" />
            Reset Settings<span>›</span>
          </button>
          {panel === 'reset' && (
            <div className="settings-reset-confirm">
              <p>
                Reset notification preferences to their defaults? Your profile, groups and
                study tasks will stay saved.
              </p>
              <div>
                <button
                  className="settings-primary"
                  onClick={() => {
                    savePreferences(defaults)
                    setPanel(null)
                  }}
                >
                  Reset Preferences
                </button>
                <button className="settings-cancel" onClick={() => setPanel(null)}>
                  Cancel
                </button>
              </div>
            </div>
          )}
        </div>
      </section>
      {message && (
        <p className="settings-status" role="status">
          {message}
        </p>
      )}
      {error && (
        <p className="settings-error" role="alert">
          {error}
        </p>
      )}
    </div>
  )
}
