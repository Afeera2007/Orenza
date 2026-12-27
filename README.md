# Orenza AI Tutor

Orenza is a full-stack study workspace for BCA learners. It brings together a course library, a study planner, practice quizzes, exam preparation materials, and AI study tools. Omni Mode includes diagrams and algorithm simulations. See the [demo guide](docs/demo-guide.md) for a walkthrough, architecture, browser checks, and viva questions.

## Run on this computer

1. Start MySQL and keep the existing `orenza_ai_tutor` database. The local server reads the existing `.env` file for the connection settings.
2. Run `npm.cmd run dev` from the project folder in PowerShell.
3. Open `http://localhost:5173`. The launcher starts Flask on port 3001, waits for database startup, and then starts Vite. Vite forwards `/api` requests to Flask.
4. Register a fictional learner for the demonstration. Use your own email address only if you want to test SMTP delivery to it.

The project-local Python runtime and packages are installed under `.runtime/python` on this machine. Use `npm.cmd run server` to run the API on its own. The health endpoint is `http://127.0.0.1:3001/api/health`. A successful MySQL run reports `"database":"mysql"`.

## Set up on another computer

Install Node.js, Python 3.10+, and MySQL. Use `database/mysql-schema.sql` only to bootstrap a fresh MySQL installation. Existing deployments should keep their database and records.

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
npm.cmd ci
Copy-Item .env.example .env
```

Put the local MySQL connection settings in `.env`, then run `npm.cmd run dev`. The launcher chooses `.venv`, the project-local Python runtime, or a system Python. App startup creates missing feature tables. The database account needs permission to create those tables on first startup. For isolated development set `DB_DRIVER=sqlite` and set `ORENZA_SQLITE_PATH` to a new temporary file.

## Configure Groq

Enter the key directly in the backend's ignored `.env` file and restart the app. Select models enabled for your Groq account. The application reads model names from configuration.

```env
GROQ_API_KEY=
GROQ_MODEL=openai/gpt-oss-20b
GROQ_VISION_MODEL=qwen/qwen3.8-27b
```

The text model is a suggested starting point. The optional vision model enables image questions in AI Tutor. Keep the key out of chat, source files, and frontend `VITE_` variables. [Groq model list](https://console.groq.com/docs/models) · [Groq vision documentation](https://console.groq.com/docs/vision)

Course content, course-bank quizzes, exam preparation materials, algorithm demonstrations, group studies, and the planner are available with the AI settings blank. AI controls show a configuration message when a provider call requires missing settings.

## Password recovery

Set the SMTP host, port, security mode, credentials, sender, and frontend reset URL in `.env` to send recovery emails. Development mode can display a one-time local link when mail fields are blank. The reset token expires after 15 minutes. A successful reset revokes existing sessions.

For deployment, use HTTPS, set `NODE_ENV=production`, configure SMTP and an HTTPS `PASSWORD_RESET_URL`, and serve the frontend and API from the same origin. If required, configure additional trusted origins in `APP_ORIGINS`.

## Checks

```powershell
.runtime/python/python.exe -B -m unittest discover -s backend -p "test_*.py"
node server/smoke-test.js
node server/api-response-test.js
npm.cmd run lint
npm.cmd run build
```

Use the equivalent virtual environment Python path on another computer. For a live MySQL check, run `.runtime/python/python.exe -B backend/mysql_auth_check.py`. It creates and removes uniquely named temporary accounts and checks that the original user count is unchanged. The browser tests, `server/workspace-browser-test.cjs` and `server/explore-browser-test.cjs`, create fictional learners and should target a disposable database. See the guide for details.

---

## Key Features

- **Dashboard:** Displays student activities and learning information.
- **My Learning:** Provides subject-wise learning from beginner to advanced.
- **Study Planner:** Helps organize study schedules and tasks.
- **Exam Preparation:** Provides important questions and model papers.
- **Group Studies:** Supports collaborative learning.
- **AI Tutor:** Provides AI-powered learning assistance.
- **Progress & Analytics:** Tracks student learning progress.
- **Omni Mode:** Provides interactive diagrams and algorithm simulations to simplify complex concepts.
