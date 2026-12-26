# Orenza redesign and verification

The November 2026 redesign uses the charcoal and crimson direction in the attached brief. The public welcome page introduces a ceramic and graphite assistant, then lets visitors try a question from the actual subject catalog. The workspace gives priority to schedules, lessons and quiz results. All screenshots use a temporary learner.

[Desktop screens](desktop-screens.jpg) · [Mobile screens](mobile-screens.jpg) · [Desktop welcome](desktop-welcome.jpg) · [Mobile welcome](mobile-welcome.jpg) · [Desktop dashboard](desktop-dashboard.jpg) · [Mobile dashboard](mobile-dashboard.jpg)

## What changed

| Area | Experience |
| --- | --- |
| Welcome and accounts | Responsive portrait, editorial headings, anchor navigation, keyboard skip link, section entrances, public lesson selector and answer reveal. Sign-up, sign-in and password recovery use the same visual identity. |
| Dashboard | Account-specific enrollment and quiz totals, scheduled tasks, completion meter, recent graded attempts and a subject recommendation that opens its lessons. |
| Learning and quiz | All-subject and enrolled views, numbered lessons, model answers grouped by 2, 5 and 10 marks, keyboard-accessible dialogs and explicit feedback from the grading API. |
| Study Planner | Previous and next week, return to the current day, saved task changes and completion indicators. |
| Exam Preparation | Course, semester and subject filters, question review, model papers, quick notes, revision plan and a per-subject practice counter for the current visit. |
| Group Studies and Settings | Shared navigation and headings, accessible group dialogs, session scheduling, preferences, password changes and account actions. |
| Progress & Analytics | Selectable chart days, week switching and average quiz score computed from saved attempts. The optional sample preview is explicitly labeled. Study hours use the planned duration of completed tasks. |
| AI Tutor | Dedicated conversation view with prompt suggestions, voice dictation where supported, photo capture or file selection, attachment preview, thinking and error states, code blocks and local KaTeX math rendering. |

The public page uses a CSS entrance, scroll-triggered section reveals and native scrolling. Workspace transitions and progress indicators use short CSS animations. Reduced-motion preferences disable these effects. Native dialogs handle focus containment and Escape. The assistant portrait has two responsive JPEG sizes. React loads workspace pages on demand, and loads the math renderer when an answer is displayed.

## Architecture and data

The existing Vite client calls same-origin Flask endpoints through the development proxy. Authentication uses an HTTP-only session cookie. MySQL stores accounts, sessions, tasks, group membership, group sessions, preferences, enrollments and quiz attempts. The course catalog, lesson questions and exam materials come from the existing checked-in learning content. The project has four catalog subjects. Each has three numbered lessons and one graded practice question.

The previous welcome carousel, page-specific banner designs and one-line tutor reply area have been replaced. The old dashboard summarized task counts as recent activity, and Analytics had no connection to saved quiz scores. The updated `GET /api/learning/progress` includes the five latest quiz attempts for the authenticated learner. This reads the existing attempts table. The quiz summaries and enrollment fields remain available to existing callers.

The tutor accepts an optional bounded text history of up to three previous question-and-answer pairs. The server validates the roles, lengths and order before forwarding them. The current question may also contain an image. Older images are not re-sent. Conversation state lives in the signed-in tab and clears on refresh or sign-out. Orenza does not write conversations to its database. The redesign required no database migration.

## Design research

| Reference | Observation used in the design |
| --- | --- |
| [Bruno Simon](https://bruno-simon.com/) | The portfolio exposes navigation and quality controls alongside its explorable scene. Orenza keeps getting started, signing in and skipping to content immediately available. |
| [Lusion](https://lusion.co/) | The site pairs an opening visual proposition with a scroll invitation and featured work. Orenza follows its portrait with a working lesson preview. |
| [Dogstudio](https://dogstudio.co/) and [Make Me Pulse](https://makemepulse.com/) | Both sites organize their work around distinct cases or experiences. Orenza introduces its study workflows in a short, navigable sequence. |
| [Locomotive](https://locomotive.ca/en) and [Obys](https://obys.agency/) | Project headings, indexes and strong typographic hierarchy informed the subject index and the contrast between large headings and practical controls. |
| [Fantasy](https://fantasy.co/) and [Cuberto](https://cuberto.com/) | Their clearly named product and service areas informed Orenza’s navigation and compact workspace headings. The supplied [fi.co address](https://fi.co/) currently belongs to Founder Institute. |
| [Active Theory](https://activetheory.net/) and [Resn](https://resn.co.nz/) | The available inspection returned a JavaScript prompt and an image-only entry respectively. Their interactions could not be evaluated. |

The reference review covered accessible page structure and content. Real-time motion, frame rates and WebGL performance on the reference sites were not measured.

## Verification

| Check | Result |
| --- | --- |
| Production build and lint | Vite build passed. Oxlint passed with zero diagnostics. The entry JavaScript bundle was approximately 74.4 kB gzipped. |
| Backend unit suite | 31 tests passed using isolated databases and provider fixtures. |
| Node integration checks | Authentication, session handling, single-use password reset, invalid responses and network error handling passed. |
| Live MySQL | Temporary-account checks passed for authentication, password changes, cross-device planner persistence, account isolation, group invitations and sessions, saved preferences, enrollment and quiz history. The checker removed its test accounts and verified the existing user count. |
| Edge browser journeys | Desktop 1366 × 768 and mobile 390 × 844. Browser registration, login, logout, refresh, local reset link, lesson preview, enrollment, mark groups, quiz grading, analytics, task creation and completion, group creation and scheduling, exam tabs, practice tracking, saved preferences and tutor attachment controls passed. Browser fixtures exercised tutor failure and formatted replies. No page exceptions were detected in these journeys. |
| Additional layout checks | All eight signed-in pages fit widths of 320, 768, 1024 and 1920 CSS pixels without horizontal document overflow. |
| Local production welcome page | Lighthouse scores and metrics below. These are lab measurements of this page on this machine. |

| Lighthouse | Desktop | Mobile |
| --- | ---: | ---: |
| Performance | 100 | 98 |
| Accessibility | 100 | 100 |
| Best practices | 100 | 100 |
| SEO | 100 | 100 |
| Largest Contentful Paint | 0.6 s | 2.3 s |
| Cumulative Layout Shift | 0 | 0 |

[Measured Lighthouse results](lighthouse.json) include the browser and tool versions, timings and remaining audit opportunities. Browser workflow checks used a separate SQLite database. Live MySQL checks ran separately. Real OpenAI responses, physical microphone and camera devices, and delivery to an external email inbox need independent verification with the intended accounts and devices. Public hosting and production load testing were outside this local implementation.

## File inventory

| Files | Change |
| --- | --- |
| `src/App.jsx`, `src/App.css`, `src/index.css`, `index.html` | Welcome and session routing, authentication screens, local fonts, focus styles, design tokens and document metadata. |
| `src/Interface.jsx`, `src/Landing.jsx`, `src/Landing.css` | New shared components, brand, icon set, native dialogs, error boundary, landing page and real lesson preview. |
| `src/Dashboard.jsx`, `src/Dashboard.css`, `src/Overview.jsx` | Responsive workspace, page splitting and account-based dashboard. Overview is new. |
| `src/MyLearning.jsx`, `src/StudyPlanner.jsx`, `src/ExamPreparation.jsx`, `src/GroupStudies.jsx`, `src/ProgressAnalytics.jsx`, `src/Settings.jsx`, `src/lib/useStudyTasks.js` | Shared headings, feature interactions, account data, task refresh and feedback. |
| `src/SearchPanel.jsx`, `src/Tutor.css`, `src/TutorAnswer.jsx` | Tutor conversation, media controls and answer formatting. The stylesheet and renderer are new. |
| `backend/learning_api.py`, `backend/tutor_api.py`, `backend/test_learning_api.py`, `backend/mysql_auth_check.py` | Scoped recent attempts and validated conversational context, with regression checks. |
| `package.json`, `package-lock.json` | KaTeX and the locally served Instrument Sans and Instrument Serif font packages. |
| `public/orbit.svg`, `public/robots.txt`, `public/orenza-assistant-720.jpg`, `public/orenza-assistant-1440.jpg` | New icon, crawler rules and original optimized artwork. |
| `README.md`, `docs/redesign/` | Run instructions link, report, six screenshot files and Lighthouse measurements. |

## Run locally

From the project folder on the configured laptop, run `npm.cmd run dev`, then open [Orenza](http://localhost:5173/). The launcher starts Flask and waits for the database connection before starting Vite. See the [project README](../../README.md) for first-time setup and provider configuration.

## Original artwork

The illustration was generated with the built-in ImageGen tool, then encoded locally as two JPEG sizes. The prompt used was:

> Create an original premium industrial product photograph for Orenza, an AI study companion. A single futuristic robotic assistant head and neck in close three-quarter side profile, facing left, occupying the right two thirds of a landscape 3:2 composition. Sculptural warm porcelain ceramic cranial plates, soft graphite metallic joints and a sophisticated large circular concentric mechanical ear, a thin restrained vermilion/crimson illuminated sensor slit, black glass visor, carbon fiber and machined titanium internal structure at the back of head and neck. Professional attentive, calm, intelligent; smooth elegant head silhouette, beautifully defined amber-white edge lighting. A little ivory painted geometry echoing orbital curves. Shot on a seamless almost black charcoal studio background with a barely perceptible deep red diffuse light behind the subject. Generous negative space on left, breathing room above the head, neck cut at bottom, photoreal high-end industrial design catalog cover, cinematic film grain, sharply resolved, editorial restraint. NO human skin, no words, no lettering, no logos, no typography, no overlays, no HUD, no text or diagrams. Purpose: hero artwork and workspace crop on a real education website.
