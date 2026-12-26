import { lazy, Suspense, useEffect, useState } from 'react'
import './App.css'
import Landing from './Landing.jsx'
import { EntryBrand, ErrorBoundary, Icon, Loading } from './Interface.jsx'
import { api } from './lib/api.js'
import { workspacePageKey } from './lib/navigation.js'
import { checkEmail } from './lib/email.js'

const Dashboard = lazy(() => import('./Dashboard.jsx'))

// Heading, description and button text for each account screen
const accountCopy = {
  login: {
    title: 'Welcome back!',
    description: 'Continue your learning journey with Orenza.',
    submitLabel: 'Sign in',
  },
  signup: {
    title: 'Create your account',
    description: 'Start learning smarter with your AI tutor.',
    submitLabel: 'Create account',
  },
  forgot: {
    title: 'Forgot password?',
    description: 'Enter the email address linked to your account to request a reset link.',
    submitLabel: 'Send reset link',
  },
  reset: {
    title: 'Set a new password',
    description: 'Choose a new password with at least 8 characters.',
    submitLabel: 'Save new password',
  },
}

export default function App() {
  const [screen, setScreen] = useState(() =>
    new URLSearchParams(window.location.search).has('reset') ? 'reset' : 'checking'
  )
  const [resetToken] = useState(() =>
    new URLSearchParams(window.location.search).get('reset') || ''
  )
  const [sessionAttempt, setSessionAttempt] = useState(0)
  const [notice, setNotice] = useState('')
  const [resetLink, setResetLink] = useState('')
  const [user, setUser] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [showPassword, setShowPassword] = useState(false)
  const [emailIssue, setEmailIssue] = useState(null)

  // Check whether the user is already signed in
  useEffect(() => {
    if (new URLSearchParams(window.location.search).has('reset')) return
    let current = true

    api('auth/me')
      .then(({ user: signedInUser }) => {
        if (!current) return
        // Resume a valid session; the dashboard restores the last page from sessionStorage.
        setUser(signedInUser)
        setScreen(signedInUser ? 'dashboard' : 'welcome')
      })
      .catch(error => {
        if (!current) return
        setError(error.message)
        setScreen('session-error')
      })

    return () => {
      current = false
    }
  }, [sessionAttempt])

  // Move to another screen and clear old messages
  function navigate(next) {
    setError('')
    setNotice('')
    setResetLink('')
    setShowPassword(false)
    setEmailIssue(null)
    setScreen(next)
    window.scrollTo(0, 0)
    if (next !== 'reset') window.history.replaceState(null, '', window.location.pathname)
  }

  // Submit the sign in, sign up, forgot password or reset password form
  async function submit(event) {
    event.preventDefault()
    setError('')
    if (screen !== 'reset') {
      const issue = checkEmail(new FormData(event.currentTarget).get('email'))
      if (issue) {
        setEmailIssue(issue)
        return
      }
    }
    setBusy(true)

    try {
      if (screen === 'forgot' || screen === 'reset') {
        const values = Object.fromEntries(new FormData(event.currentTarget))
        const data = await api(
          screen === 'forgot' ? 'auth/forgot-password' : 'auth/reset-password',
          screen === 'reset' ? { ...values, token: resetToken } : values
        )
        if (screen === 'reset') {
          setUser(null)
          navigate('login')
        }
        setNotice(data.message)
        if (data.resetToken) {
          setResetLink(
            window.location.origin + window.location.pathname + '?reset=' + data.resetToken
          )
        }
        return
      }

      const data = await api(
        `auth/${screen === 'signup' ? 'register' : 'login'}`,
        Object.fromEntries(new FormData(event.currentTarget))
      )
      try {
        sessionStorage.removeItem(workspacePageKey(data.user))
      } catch {
        // Sign-in still succeeds when browser storage is unavailable.
      }
      setUser(data.user)
      navigate('dashboard')
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  // Sign the user out
  async function logout() {
    try {
      await api('auth/logout', {})
      setUser(null)
      navigate('welcome')
    } catch (err) {
      setError(err.message)
    }
  }

  const { title, description, submitLabel } = accountCopy[screen] ?? accountCopy.login
  const isSignup = screen === 'signup'
  const isLogin = screen === 'login'
  const isForgot = screen === 'forgot'
  const isReset = screen === 'reset'

  return (
    <main className="orenza">
      {screen === 'checking' ? (
        <Loading>Opening Orenza…</Loading>
      ) : screen === 'session-error' ? (
        <section className="panel">
          <h1>Could not check your sign-in</h1>
          <p role="alert">{error}</p>
          <button
            type="button"
            className="text-button"
            onClick={() => {
              setScreen('checking')
              setSessionAttempt(attempt => attempt + 1)
            }}
          >
            Try again
          </button>
          <button
            type="button"
            className="text-button muted"
            onClick={() => navigate('welcome')}
          >
            Back to welcome
          </button>
        </section>
      ) : screen === 'welcome' ? (
        <Landing navigate={navigate} />
      ) : screen === 'dashboard' && user ? (
        <ErrorBoundary>
          <Suspense fallback={<Loading />}>
            <Dashboard
              key={user.id || user.email}
              user={user}
              onLogout={logout}
              onUserUpdate={setUser}
              error={error}
            />
          </Suspense>
        </ErrorBoundary>
      ) : (
        <div
          className={
            isSignup || isLogin
              ? 'auth-layout entry-backdrop auth-credentials'
              : 'auth-layout entry-backdrop'
          }
        >
          <section className="panel auth" key={screen} aria-labelledby="account-heading">
            <button
              type="button"
              className="brand-home"
              aria-label="Orenza welcome page"
              onClick={() => navigate('welcome')}
            >
              <EntryBrand />
            </button>

            <h1 id="account-heading">{title}</h1>
            <p>{description}</p>

            <form onSubmit={submit}>
              {isSignup && (
                <label>
                  Full name
                  <input
                    name="name"
                    autoComplete="name"
                    maxLength="80"
                    placeholder="Enter your full name"
                    required
                  />
                </label>
              )}

              {!isReset && (
                <label>
                  Email address
                  <input
                    type="email"
                    name="email"
                    autoComplete="email"
                    placeholder="you@example.com"
                    required
                    maxLength="150"
                    aria-invalid={emailIssue ? 'true' : undefined}
                    onChange={() => emailIssue && setEmailIssue(null)}
                    onBlur={event => event.target.value && setEmailIssue(checkEmail(event.target.value) || null)}
                  />
                  {emailIssue && (
                    <span className="field-error" role="alert" style={{ display: 'block', color: '#c62828', fontSize: '0.85rem', marginTop: 6 }}>
                      {emailIssue.message}
                      {emailIssue.suggestion && (
                        <>
                          {' '}Did you mean{' '}
                          <button
                            type="button"
                            className="text-button"
                            style={{ fontWeight: 700, padding: 0 }}
                            onMouseDown={event => event.preventDefault()}
                            onClick={event => {
                              const input = event.currentTarget.closest('label').querySelector('input')
                              input.value = emailIssue.suggestion
                              setEmailIssue(null)
                            }}
                          >
                            {emailIssue.suggestion}
                          </button>
                          ?
                        </>
                      )}
                    </span>
                  )}
                </label>
              )}

              {!isForgot && (
                <div className="password-field">
                  <label htmlFor="account-password">Password</label>
                  <div className="password-input">
                    <input
                      id="account-password"
                      type={showPassword ? 'text' : 'password'}
                      name="password"
                      autoComplete={isLogin ? 'current-password' : 'new-password'}
                      minLength={isLogin ? 1 : 8}
                      maxLength="128"
                      placeholder={
                        isSignup || isReset ? 'At least 8 characters' : 'Enter your password'
                      }
                      required
                    />
                    <button
                      type="button"
                      className="password-toggle"
                      aria-controls="account-password"
                      aria-label={showPassword ? 'Hide password' : 'Show password'}
                      onClick={() => setShowPassword(value => !value)}
                    >
                      <svg
                        width="19"
                        height="19"
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="1.7"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        aria-hidden="true"
                      >
                        {showPassword ? (
                          <path d="m3 3 18 18M10.6 10.6a2 2 0 0 0 2.8 2.8M9.8 5.2A11 11 0 0 1 12 5c6 0 10 7 10 7a18 18 0 0 1-3.1 3.8M6.2 6.2C3.6 8 2 12 2 12s4 7 10 7a11 11 0 0 0 5.1-1.3" />
                        ) : (
                          <>
                            <path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7-10-7-10-7Z" />
                            <circle cx="12" cy="12" r="3" />
                          </>
                        )}
                      </svg>
                    </button>
                  </div>
                </div>
              )}

              {isLogin && (
                <button
                  type="button"
                  className="forgot-link"
                  onClick={() => navigate('forgot')}
                >
                  Forgot password?
                </button>
              )}

              {notice && (
                <p className="notice" role="status">
                  {notice}
                </p>
              )}

              {resetLink && (
                <a className="reset-link" href={resetLink}>
                  Open local development reset link (expires in 15 minutes)
                </a>
              )}

              {error && (
                <p className="error" role="alert">
                  {error}
                </p>
              )}

              <button className="primary" disabled={busy}>
                {busy ? 'Please wait…' : submitLabel}
                <Icon name="arrow" size={16} />
              </button>
            </form>

            <button
              type="button"
              className="text-button"
              onClick={() => navigate(isLogin ? 'signup' : 'login')}
            >
              {isForgot || isReset
                ? 'Back to sign in'
                : isSignup
                  ? 'Already have an account? Sign in'
                  : 'New to Orenza? Create an account'}
            </button>

            <button
              type="button"
              className="text-button muted"
              onClick={() => navigate('welcome')}
            >
              ← Back to welcome page
            </button>
          </section>
        </div>
      )}
    </main>
  )
}
