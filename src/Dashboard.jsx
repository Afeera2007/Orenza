import { lazy, Suspense, useEffect, useState } from 'react'
import { Brand, Icon, Loading } from './Interface.jsx'
import HubNavigation from './HubNavigation.jsx'
import { adminHub, hubs, workspacePageKey } from './lib/navigation.js'
import Overview from './Overview.jsx'
import WorkspaceSearch from './WorkspaceSearch.jsx'
import './Dashboard.css'
import { api } from './lib/api.js'
import useStudyTasks from './lib/useStudyTasks.js'
import { ExploreActivity, ExploreCards } from './explore/shared.jsx'
import { useExploreActivity } from './explore/data.js'

// Pages are loaded only when they are opened
const MyLearning = lazy(() => import('./MyLearning.jsx'))
const StudyPlanner = lazy(() => import('./StudyPlanner.jsx'))
const ExamPreparation = lazy(() => import('./ExamPreparation.jsx'))
const GroupStudies = lazy(() => import('./GroupStudies.jsx'))
const ProgressAnalytics = lazy(() => import('./ProgressAnalytics.jsx'))
const Settings = lazy(() => import('./Settings.jsx'))
const Tutor = lazy(() => import('./SearchPanel.jsx'))
const Quiz = lazy(() => import('./explore/Quiz.jsx'))
const AdminPanel = lazy(() => import('./AdminPanel.jsx'))

const explorePages = {
  'Knowledge Arena': lazy(() => import('./explore/Arena.jsx')),
  'Omni Mode': lazy(() => import('./explore/Omni.jsx')),
}

export default function Dashboard({ user, onLogout, onUserUpdate, error }) {
  const pageKey = workspacePageKey(user)
  const navHubs = user.isAdmin ? [...hubs, adminHub] : hubs
  const allPages = [...navHubs.flatMap(([, , pages]) => pages), ['Settings', 'settings']]

  // Open the last visited page, or the Dashboard
  const [active, setActive] = useState(() => {
    try {
      const page = sessionStorage.getItem(pageKey)
      return allPages.some(([name]) => name === page) ? page : 'Dashboard'
    } catch {
      return 'Dashboard'
    }
  })
  const [notice, setNotice] = useState('')
  const [courses, setCourses] = useState([])
  const [learning, setLearning] = useState(null)
  const [catalogError, setCatalogError] = useState('')
  const [loadError, setLoadError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const [initialCourse, setInitialCourse] = useState(null)
  const [usedTutor, setUsedTutor] = useState(active === 'AI Tutor')
  const [destination, setDestination] = useState({ seed: null, revision: 0 })
  const CurrentExplorePage = explorePages[active]
  const activity = useExploreActivity(active === 'Dashboard' || active === 'Progress & Analytics')

  // Load the course list
  useEffect(() => {
    let current = true

    api('learning/courses')
      .then(({ courses: catalog }) => {
        if (current) {
          setCourses(catalog)
          setCatalogError('')
        }
      })
      .catch(err => {
        if (current) setCatalogError(err.message)
      })

    return () => {
      current = false
    }
  }, [attempt])

  // Load learning progress for the Dashboard and Progress pages
  useEffect(() => {
    if (!['Dashboard', 'Progress & Analytics'].includes(active)) return
    let current = true

    api('learning/progress')
      .then(saved => {
        if (current) {
          setLoadError('')
          setLearning(saved)
        }
      })
      .catch(err => {
        if (current) {
          setLearning(null)
          setLoadError(err.message)
        }
      })

    return () => {
      current = false
    }
  }, [active, attempt])

  const planner = useStudyTasks(user)
  const { tasks, save } = planner

  // Open a page (optionally with a subject and starting data)
  function open(page, subject = null, seed = null) {
    planner.clearMessage()
    setInitialCourse(subject ? { id: subject, module: seed?.module } : null)
    setDestination(previous => ({
      seed: seed ? { ...seed, subject: seed.subject || subject, page } : null,
      revision: previous.revision + 1,
    }))
    if (page === 'AI Tutor') setUsedTutor(true)
    window.scrollTo({ top: 0, behavior: 'instant' })
    setActive(page)
    setNotice('')
    try {
      sessionStorage.setItem(pageKey, page)
    } catch {
      // The page still opens when browser storage is unavailable.
    }
  }

  // Show study reminders when the bell is clicked
  async function showNotifications() {
    try {
      const { preferences } = await api('preferences')
      if (!preferences.notifications) {
        setNotice('Notifications are turned off in Settings.')
        return
      }

      const now = new Date()
      const today = [
        now.getFullYear(),
        String(now.getMonth() + 1).padStart(2, '0'),
        String(now.getDate()).padStart(2, '0'),
      ].join('-')
      const due = tasks.filter(task => !task.done && task.date <= today)

      setNotice(
        !planner.ready
          ? 'Study tasks are still loading.'
          : preferences.reminders && due.length
            ? `Study reminder. You have ${due.length} unfinished ${due.length === 1 ? 'task' : 'tasks'} due today or earlier.`
            : 'You’re all caught up. No new notifications.'
      )
    } catch (error) {
      setNotice(error.message)
    }
  }

  return (
    <div className="dashboard-shell">
      <a className="skip" href="#workspace-content">
        Skip to workspace
      </a>

      {/* Header: logo, search, notifications, account and menu */}
      <header className="dash-header">
        <div className="dash-header-inner">
          <button
            className="dash-brand"
            onClick={() => open('Dashboard')}
            aria-label="Orenza dashboard"
          >
            <Brand />
          </button>

          <WorkspaceSearch pages={allPages} courses={courses} open={open} />

          <div className="header-tools">
            <button
              className="dash-bell"
              aria-label="Notifications"
              onClick={showNotifications}
            >
              <Icon name="bell" />
            </button>
            <button
              className="account-button"
              aria-label="Open account settings"
              onClick={() => open('Settings')}
            >
              <span className="account-initial">{user.name.slice(0, 1).toUpperCase()}</span>
              <span className="account-name">
                <strong>{user.name}</strong>
              </span>
              <Icon name="chevron" size={14} />
            </button>
          </div>

          <HubNavigation active={active} open={open} hubs={navHubs} />
        </div>
      </header>

      <div className="dash-workspace">
        <div className="dash-body" id="workspace-content" tabIndex={-1}>
          {notice && (
            <div className="dash-notice" role="status">
              <span className="dash-notice-text">{notice}</span>
              <button onClick={() => setNotice('')} aria-label="Dismiss notification">
                ×
              </button>
            </div>
          )}

          {/* Study task messages */}
          {['Dashboard', 'Study Planner', 'Progress & Analytics', 'Exam Preparation'].includes(active) && (
            <>
              {planner.loading && (
                <p className="dash-notice" role="status">
                  Loading your study tasks…
                </p>
              )}
              {planner.error && (
                <div className="dash-notice" role="alert">
                  {planner.error}
                  <button onClick={planner.load} disabled={planner.saving}>
                    Reload tasks
                  </button>
                </div>
              )}
              {planner.message && (
                <p className="dash-notice" role="status">
                  {planner.message}
                </p>
              )}
              {planner.localTasks.length > 0 && (
                <div className="dash-notice">
                  <span>
                    {planner.localTasks.length} tasks from this browser are available to import. Your originals stay saved until import succeeds.
                  </span>
                  <button
                    className="dash-primary"
                    disabled={!planner.ready || planner.saving || planner.loading}
                    onClick={planner.importLocal}
                  >
                    {planner.saving ? 'Saving…' : 'Import browser tasks'}
                  </button>
                </div>
              )}
            </>
          )}

          {/* The page that is currently open */}
          <Suspense fallback={<Loading />}>
            {active === 'Dashboard' && (
              <>
                <Overview
                  user={user}
                  planner={planner}
                  courses={courses}
                  learning={learning}
                  error={loadError || catalogError}
                  retry={() => setAttempt(value => value + 1)}
                  open={open}
                />
                <ExploreCards open={open} activity={activity} />
              </>
            )}

            {usedTutor && (
              <div hidden={active !== 'AI Tutor'}>
                <Tutor
                  courses={courses}
                  active={active === 'AI Tutor'}
                  seed={destination.seed?.page === 'AI Tutor' ? destination.seed : null}
                />
              </div>
            )}

            {destination.seed?.session && active !== 'Omni Mode' && (
              <div className="explore-page ex-journey-return">
                <button
                  onClick={() =>
                    open('Omni Mode', destination.seed.subject, { session: destination.seed.session })
                  }
                >
                  Return to Omni journey
                </button>
              </div>
            )}

            {CurrentExplorePage && (
              <CurrentExplorePage
                key={destination.revision}
                seed={destination.seed}
                accountId={user.id}
                courses={courses}
                open={open}
              />
            )}

            {active === 'Study Planner' && (
              <StudyPlanner
                key={destination.revision}
                seed={destination.seed}
                tasks={tasks}
                subjects={planner.subjects}
                disabled={!planner.ready || planner.loading || planner.saving}
                onSave={save}
              />
            )}

            {active === 'Progress & Analytics' && (
              <>
                <ProgressAnalytics
                  tasks={tasks}
                  learning={learning}
                  courses={courses}
                  open={open}
                  error={loadError}
                  retry={() => setAttempt(value => value + 1)}
                />
                <ExploreActivity activity={activity} open={open} />
              </>
            )}

            {active === 'My Learning' && (
              <MyLearning key={destination.revision} initialCourse={initialCourse} open={open} />
            )}

            {active === 'Quiz' && (
              <Quiz
                key={destination.revision}
                courses={courses}
                seed={destination.seed}
                accountId={user.id}
              />
            )}

            {active === 'Exam Preparation' && <ExamPreparation open={open} />}

            {active === 'Group Studies' && <GroupStudies />}

            {active === 'Admin' && user.isAdmin && <AdminPanel />}

            {active === 'Settings' && (
              <Settings user={user} onUserUpdate={onUserUpdate} onLogout={onLogout} />
            )}
          </Suspense>

          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}

          <footer className="dash-footer">Orenza AI Tutor</footer>
        </div>
      </div>
    </div>
  )
}
