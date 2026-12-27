# ORENZA – AI Tutor Application

> **Contributors:**
> - [@Afeera2007](https://github.com/Afeera2007)
> - Anjum Taj
> - Musfira Tehreem

---

## 1. Overview & Problem Statement

- **The Challenge:** Students often face difficulties understanding complex subjects, preparing for examinations, managing study schedules, and tracking their academic progress. Traditional learning methods may not provide personalized assistance and organized study resources in one place.

- **Target Audience:** BCA students, college students, beginners, and learners who need an organized platform for learning, exam preparation, and academic improvement.

- **Impact:** ORENZA aims to simplify learning, save study time, improve exam preparation, and help students manage their academic activities through a centralized AI-powered learning platform.

---

## 2. Architecture & Solution Logic

- **Concept:** ORENZA is an AI-powered educational application designed to make learning easier, smarter, and more interactive. Students can register and log in to access subject-wise learning materials, AI assistance, study planning, exam preparation, group studies, and progress tracking. The application uses a backend server and MySQL database to manage student information and academic activities.

- **System Architecture:**

  Student → React Frontend → Python Flask Backend → MySQL Database

- **Tech / Framework Stack:**

  **Frontend:** React.js, HTML, CSS, JavaScript

  **Backend:** Python (Flask)

  **Database:** MySQL

  **Database Management:** MySQL Workbench

  **Development Tools:** Visual Studio Code, Node.js

  **Version Control:** Git and GitHub

---

## 3. Key Features & Prototype

- **Feature 1: Dashboard** – Provides a centralized view of student activities, learning information, and application features.

- **Feature 2: My Learning** – Provides subject-wise learning materials and organized academic topics from beginner to advanced levels.

- **Feature 3: Study Planner** – Helps students organize study schedules, manage tasks, and plan their learning activities.

- **Feature 4: Exam Preparation** – Helps students prepare for examinations through important questions, model papers, and practice activities.

- **Feature 5: Group Studies** – Supports collaborative learning and group study activities among students.

- **Feature 6: AI Tutor** – Provides AI-powered assistance to help students understand concepts and clarify doubts.

- **Feature 7: Progress & Analytics** – Helps students track their learning activities and monitor academic progress.

- **Feature 8: Omni Mode** – Provides interactive diagrams and algorithm simulations to make complex concepts easier to understand.

---

## 4. Scalability & Next Steps

**Phase 1 (Completed in Sprint):**

Developed the ORENZA AI Tutor application with a user-friendly interface, student registration and login, dashboard, subject-wise learning, study planner, exam preparation, group studies, and progress tracking. Established frontend and backend connectivity using React.js, Python Flask, and MySQL database integration.

**Phase 2 (Future Scope):**

- Integrate more advanced AI-powered learning capabilities.
- Introduce voice-based learning and multilingual support.
- Develop dedicated Android and iOS mobile applications.
- Add personalized learning recommendations.
- Improve automated testing and application security.
- Deploy the application on cloud infrastructure.
- Introduce more interactive quizzes and learning activities.

---

## 5. Conclusion

ORENZA AI Tutor is an educational application developed to improve the student learning experience through technology. It brings together learning resources, AI assistance, exam preparation, study planning, and progress tracking in one platform. It aims to make learning more organized, interactive, and accessible for students.

---

## 6. Run on This Computer

1. Start MySQL and keep the existing `orenza_ai_tutor` database. The local server reads the existing `.env` file for the connection settings.
2. Run `npm.cmd run dev` from the project folder in PowerShell.
3. Open `http://localhost:5173`. The launcher starts Flask on port 3001, waits for database startup, and then starts Vite. Vite forwards `/api` requests to Flask.
4. Register a fictional learner for the demonstration. Use your own email address only if you want to test SMTP delivery to it.

The project-local Python runtime and packages are installed under `.runtime/python` on this machine. Use `npm.cmd run server` to run the API on its own. The health endpoint is `http://127.0.0.1:3001/api/health`.

## 7. Set Up on Another Computer

Install Node.js, Python 3.10+, and MySQL. Use `database/mysql-schema.sql` only to bootstrap a fresh MySQL installation. Existing deployments should keep their database and records.

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
npm.cmd ci
Copy-Item .env.example .env
```

Put the local MySQL connection settings in `.env`, then run `npm.cmd run dev`.

The launcher chooses `.venv`, the project-local Python runtime, or a system Python. App startup creates missing feature tables. The database account needs permission to create those tables on first startup.

For isolated development, set `DB_DRIVER=sqlite` and set `ORENZA_SQLITE_PATH` to a new temporary file.

## 8. Configure Groq

Enter the API key directly in the backend's ignored `.env` file and restart the application.

```env
GROQ_API_KEY=
GROQ_MODEL=openai/gpt-oss-20b
GROQ_VISION_MODEL=qwen/qwen3.8-27b
```

The optional vision model enables image questions in AI Tutor. Keep API keys out of source files and frontend variables.

Course content, course-bank quizzes, exam preparation materials, algorithm demonstrations, group studies, and the planner are available with AI settings blank.

## 9. Password Recovery

Set the SMTP host, port, security mode, credentials, sender, and frontend reset URL in `.env` to send recovery emails.

Development mode can display a one-time local link when mail fields are blank. The reset token expires after 15 minutes. A successful reset revokes existing sessions.

For deployment, use HTTPS, set `NODE_ENV=production`, configure SMTP and an HTTPS `PASSWORD_RESET_URL`, and serve the frontend and API from the same origin.

## 10. Project Checks

Run the following commands to check the application:

```powershell
.runtime/python/python.exe -B -m unittest discover -s backend -p "test_*.py"
node server/smoke-test.js
node server/api-response-test.js
npm.cmd run lint
npm.cmd run build
```

For a live MySQL check:

```powershell
.runtime/python/python.exe -B backend/mysql_auth_check.py
```

The browser tests, `server/workspace-browser-test.cjs` and `server/explore-browser-test.cjs`, should target a disposable database.

See [Demo Guide](docs/demo-guide.md) for the project walkthrough, architecture, browser checks, and viva questions.

---

*Created as an academic project.*
