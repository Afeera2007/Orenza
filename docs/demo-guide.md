# Orenza AI Tutor demo guide

## Present in seven minutes

1. Open the welcome page and choose **Get Started**. Create a fictional account, for example Demo Learner with an address ending in `@example.invalid`, or sign in to a rehearsal account.
2. Show the six navigation hubs. Press **Ctrl+K** and search for **AI Tutor**. Choose **Python Programming** and **Step-by-step**. Ask “Why does binary search require sorted input? Show one example.” Optionally save the response to the demo account.
3. Open **Omni Mode**, enter **Binary search**, and generate a study brief. Use the Omni Visualize mode to build diagrams or step through an offline algorithm simulation.
4. Open **Practice > Quiz**. Choose **Python Programming**, **Course question bank**, **Mixed**, and three questions. Generate the quiz, save an answer, refresh, and submit to see the explanations.
5. In **My Learning**, open a course and mark a basic module complete. Open **Journey** to see completed modules, course quiz accuracy, and planner activity in **Progress & Analytics**.
6. Open **Omni Mode**, enter **Binary search**, and generate a study brief. Try the quiz, visualization, and planner link, then save the journey.

Use a separate demo account for rehearsal. The dashboard starts with that account's real results and empty states. The explicitly labeled sample analytics preview is available when you want to explain the chart layout without entering multiple tasks.

## Architecture

The browser renders React screens and sends same-origin `/api` requests. In development Vite forwards those requests to Flask. Flask checks the session cookie, validates the request, and reads or writes account-owned data through parameterized SQL. MySQL holds user data in regular app use. SQLite provides an isolated database for automated and local tests.

The checked-in course catalog supplies built-in lessons and question content. Groq runs behind Flask. The shared service applies per-account cooldowns, caps concurrent calls, uses a timeout, and requests JSON where needed. Each tool validates its returned data before rendering or storing it. The API key lives in the server environment. Tutor image files are not stored in Orenza, and learners choose whether to save the text of tutor turns.

Explore generation uses short-lived background jobs. The browser polls for results. The database holds practice quizzes, saved diagrams, journeys, and Arena matches. Arena uses authenticated HTTP polling and server deadlines to synchronize private rooms.

## Implementation checklist and initial audit

| Area | Initial status | Result |
| --- | --- | --- |
| Welcome, registration, login, account settings, password reset | Working locally | Desktop study introduction, focused mobile layout, session restoration and account controls |
| Dashboard and navigation | Functional sidebar, mixed themes | Horizontal hubs, mobile layout, keyboard search, lesson resume and account-based overview |
| My Learning | Working catalog and course quiz, partial progress | Bookmarks, completion, resume, topic practice, and AI Tutor handoff |
| Study Planner | Working create, complete, delete, partial scheduling controls | Date and task editing, priority, validated AI proposals, explicit save |
| Exam Preparation | Working study templates, partial review tracking | Direct entry to Quiz and saved revision plans |
| AI Tutor | Partially working with prior provider configuration | Groq, modes, subject selection, follow-ups, copy, regenerate, and opt-in saved replies |
| Quiz | Single course quiz and shared practice flow | Dedicated multiple-choice quizzes, topic and difficulty filters, saved drafts, explanations, and history |
| Groups | Working invites and sessions, partial collaboration | Membership roster, owner removal, and member-only HTTPS resource links |
| Progress & Analytics | Working task-based activity and quiz totals | Adds real lesson completion, course-level accuracy and practice links |
| Arena | Working private timed rooms | Solo and multiplayer quiz rounds with synchronized results |
| Omni | Working journeys and tool linking | Structured study brief, practice quiz, saved responses, and links to the planner |

The code inspection found no core workflow already known to be broken. The initial project used light pastel and dark violet workspaces with separate style rules and had three provider call patterns. Startup still uses additive table creation. New data is held in `orenza_lesson_progress`, `orenza_tutor_turns`, and `orenza_group_links`. Planner priority reuses the existing database column.

## Remaining limits

- Live Groq responses require a configured key and model access. Keyless tests use provider fixtures. External SMTP delivery remains unverified.
- Group collaboration supports invitations, roster management, shared links, and scheduled sessions. A session is a calendar entry. There is no in-app chat or video infrastructure.
- Study hours are estimated from completed tasks' planned durations. Exam Preparation checklist counts apply to the current visit.
- Visualization and algorithm simulation are available inside Omni Mode; there is no separate visualizer page. Saved Omni diagrams are retained with each journey.
- The local project folder had no Git metadata. A pre-change source archive was made outside the project, excluding the local environment file and live database records.

## Repeat the browser checks

Start Orenza with a disposable SQLite path. In a second terminal, use an installed Playwright package and an available browser channel. The workspace check creates fictional learners. The Explore check uses two isolated browser sessions for private Arena play.

```powershell
$env:ORENZA_TEST_BROWSER = 'msedge'
node server/workspace-browser-test.cjs
node server/explore-browser-test.cjs
```

Set `ORENZA_PLAYWRIGHT_MODULE` if Playwright is installed outside the project, or `ORENZA_TEST_SITE` if Vite uses a different port. Set `ORENZA_SCREENSHOTS` to an output folder to capture the workspace checks at desktop and mobile widths.

## Viva questions and answers

1. **Why React and Flask?** React manages interactive screens and local UI state. Flask provides a small REST API for account handling, validation, data writes, and provider calls.
2. **How does login work?** Passwords are stored as salted scrypt hashes. Successful sign-in issues an HttpOnly session cookie. The backend stores a hash of the session token and verifies it on protected requests.
3. **How is the AI key protected?** Flask reads it from the environment and sends the Authorization header to Groq. React only calls Orenza endpoints. The repository ignores `.env`.
4. **How do you validate an AI-generated diagram?** Flask checks the diagram format, node labels and details, node count, and edge indices. React renders the validated graph with SVG.
5. **How are quiz answers protected before submission?** The API sends choices to the browser and reveals correct answers and explanations after submission.
6. **How do you prevent one learner from reading another learner's data?** Flask derives the account from the session. Private queries filter by that account ID, and group operations check membership or ownership.
7. **Why use both SQLite and MySQL?** MySQL is the app database. SQLite creates disposable databases for tests, allowing tests to run without touching real learner data.
8. **How does a practice quiz resume?** The browser restores selections made in the current tab, and saved drafts can be reopened from the account's history.
9. **How do Arena players stay in sync?** Clients poll one Flask service. The match record supplies shared round deadlines and a unique answer record for each player and round.
10. **Where do practice questions come from?** Course-bank questions come from the checked-in curriculum. The optional AI provider generates questions using the chosen topic and supplied material.

## Design references

The redesign uses a compact navigation structure and an original assistant portrait already available in the repository. The review considered accessible site structure, motion cues, and project browsing on Bruno Simon, Lusion, Dogstudio, Locomotive, Obys, Make Me Pulse, and Cuberto. Active Theory and Resn exposed limited content through the browsing tool. The supplied `fi.co` address redirected to Founder Institute. [Bruno Simon](https://bruno-simon.com/) · [Lusion](https://lusion.co/) · [Locomotive](https://locomotive.ca/en/) · [Cuberto](https://cuberto.com/)
