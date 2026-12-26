# Explore Orenza implementation tracker

## Implemented

- [x] Additive SQLite and MySQL-compatible account-owned data model.
- [x] Sidebar, dashboard cards, search, responsive midnight Explore pages, keyboard navigation and reduced-motion support.
- [x] Central structured AI service, bounded processing queue, and per-account job status.
- [x] Course-bank and AI-generated multiple-choice quizzes with saved drafts, graded results, explanations, retry, and history.
- [x] Omni diagrams and offline step-by-step algorithm demonstrations, with account-owned saved visualizations linked to journeys.
- [x] Private solo, 1v1, group, and team Arena modes, synchronized timed questions, reconnect/resume, backend scoring, rematches, and saved history.
- [x] Omni topic and source sharing, saved journeys and responses, and recommendations based on recorded activity.
- [x] Actual Explore activity on the dashboard and Progress & Analytics.

## Decisions and limits

- Course-bank quizzes use the checked-in curriculum. AI generation also accepts custom topics and study materials.
- Quiz and Omni accept TXT, Markdown, searchable PDF, and DOCX files. PDF extraction reads up to 40 pages and the source editor accepts up to 10,000 characters.
- Saved visualization records remain in storage and stay linked to their Omni journeys.
- Arena uses short HTTP polls, synchronized server deadlines, private invite codes and room aliases. It has no public chat. WebSocket transport and multi-instance real-time performance testing are outstanding.
- AI operations rely on a configured provider. Job results expire after five minutes, and a restart cancels pending jobs. Automated checks use simulated provider responses and an isolated SQLite database.
- Deleting an Omni journey also deletes its saved responses. Previously saved visualization records are retained.

## Main files

| Area | Files |
| --- | --- |
| App and configuration | `backend/app.py`, `.env.example`, `README.md`, `database/002-explore.sql` |
| Backend | `backend/explore_api.py`, `explore_ai.py`, `explore_jobs.py`, `explore_quizzes.py`, `explore_resources.py`, `explore_content.py`, `explore_arena.py`, `explore_visual_algorithms.py` |
| Frontend | `src/explore/` (Quiz, Arena, Omni Mode, shared diagram graph, algorithms, and shared controls) |
| Integration | `src/Dashboard.jsx`, `src/Interface.jsx`, `src/SearchPanel.jsx`, `src/lib/api.js`, `src/lib/importStudyMaterial.js` |
| Tests | `backend/test_explore.py`, `server/explore-browser-test.cjs` |

## Database additions

- `orenza_resources` holds saved diagrams and Omni journeys keyed by account, type, and ID.
- `orenza_practice_quizzes` holds account-owned quiz questions, saved answers, and submission timestamps.
- Startup uses additive schema changes. Existing records for retired features stay in the database. Quiz starts a new history because the former Quiz and exam simulator used a shared history.
- `orenza_arena_rooms`, `orenza_arena_players`, `orenza_arena_matches`, and `orenza_arena_answers` store private memberships and persistent results. The answer key enforces one answer per participant and round.

## Verification

Backend checks cover account isolation, immutable quiz submissions, structured AI responses, and Arena synchronization. Browser checks cover navigation, quiz recovery, Omni links, and two-account Arena scoring. See the README for commands.
