# SHIKSHANA University Management System

Multi-page SHIKSHANA application with a Flask API and a bundled synthetic SQLite database for internal evaluation.

## Structure
```
shikshana/
├── api/index.py          Vercel serverless WSGI entrypoint
├── index.html            Redirects to login or dashboard
├── login.html            Sign-in page
├── dashboard.html        Dashboard
├── exams.html            Examinations (search, filter, register)
├── registrations.html    My registrations (history, cancel)
├── courses.html          Courses
├── timetable.html        Weekly timetable
├── attendance.html       Attendance
├── credits.html          Credits & results
├── feedback.html         Send feedback (students) / review feedback (staff)
├── administration.html   Administration (staff roles only)
├── profile.html          My profile
├── backend/              Flask API + SQLite schema
├── data/                 Synthetic SQLite demo database
├── DEMO_CREDENTIALS.txt  Synthetic evaluation accounts and default passwords
├── css/style.css         Shared stylesheet
├── requirements.txt      Root Python dependencies for Vercel
├── vercel.json           Vercel routing and function bundling config
└── js/
    ├── api.js            Calls to the Flask API (login, exams, registrations)
    ├── core.js           Shared data, sign-in session, sidebar/top bar, search, modal, helpers
    └── pages/            One script per page (login.js, dashboard.js, exams.js, ...)
```

## How to run
- **Local:** Follow [README_SQLITE.md](./README_SQLITE.md) to run at `http://127.0.0.1:5000`.
- **Vercel:** Follow [README_VERCEL.md](./README_VERCEL.md) to deploy with all synthetic demo data bundled.

## How to change things
- Edit one page: change its `.html` file and its script in `js/pages/`.
- Add a tab: copy any page (e.g. `courses.html` + `js/pages/courses.js`), rename both, and add one line to the `NAV` list in `js/core.js`.
- Colours and layout: `css/style.css` (colours are variables at the top).
- The synthetic SQLite demo database is at `data/shikshana.sqlite3`. It is included in the repository and copied into writable `/tmp/shikshana.sqlite3` on Vercel cold starts.

## Demo pages
- **Timetable** – weekly Monday–Friday grid, today's classes, course filter. Staff roles can add and remove classes (a time slot holds one class).
- **Feedback** – students pick a course or "General", a topic, a 1–5 star rating and a comment (min. 10 characters), and can hide their name from staff. Staff roles see response counts, average rating per course and a list they can mark as reviewed.

## Notes
- Users, courses, timetable, attendance, exams, registrations and teaching posts are stored in SQLite (`data/shikshana.sqlite3`). Course progress, results and feedback remain sample data in the browser (`localStorage`, key `maisPrototypeDataV1`); **My profile → Reset sample data** only resets those browser samples.
- All accounts and records in this project are synthetic data for internal evaluation. See [DEMO_CREDENTIALS.txt](./DEMO_CREDENTIALS.txt) for account logins.
