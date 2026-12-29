# SHIKSHANA University Management System

Multi-page SHIKSHANA application with a Flask API and a persistent SQLite database.

## Structure
```
shikshana/
├── index.html            Redirects to login or dashboard
├── login.html            Sign-in page
├── dashboard.html        Dashboard
├── exams.html            Examinations (search, filter, register)
├── registrations.html    My registrations (history, cancel)
├── courses.html          Courses
├── timetable.html        NEW – weekly timetable
├── attendance.html       Attendance
├── credits.html          Credits & results
├── feedback.html         NEW – send feedback (students) / review feedback (staff)
├── administration.html   Administration (staff roles only)
├── profile.html          My profile
├── backend/              Flask API + SQLite schema
├── data/                 Merged SQLite database
├── css/style.css         Shared stylesheet
└── js/
    ├── api.js            Calls to the Flask API (login, exams, registrations)
    ├── core.js           Shared data, sign-in session, sidebar/top bar, search, modal, helpers
    └── pages/            One script per page (login.js, dashboard.js, exams.js, ...)
```

## How to run
Follow [README_SQLITE.md](./README_SQLITE.md) to run locally at http://127.0.0.1:5000 or with Docker Compose at http://127.0.0.1:5002. For Coolify, follow [README_COOLIFY.md](./README_COOLIFY.md).
The Debian-based container uses the same SQLite file as the local installation; PostgreSQL is not used by this copy.

## How to change things
- Edit one page: change its `.html` file and its script in `js/pages/`.
- Add a tab: copy any page (e.g. `courses.html` + `js/pages/courses.js`), rename both, and add one line to the `NAV` list in `js/core.js`.
- Colours and layout: `css/style.css` (colours are variables at the top).
- The SQLite database is in `data/shikshana.sqlite3`; it is bundled into the Docker image as a private evaluation seed and copied to persistent storage on first start.

## New pages
- **Timetable** – weekly Monday–Friday grid, today's classes, course filter. Staff roles can add and remove classes (a time slot holds one class).
- **Feedback** – students pick a course or "General", a topic, a 1–5 star rating and a comment (min. 10 characters), and can hide their name from staff. Staff roles see response counts, average rating per course and a list they can mark as reviewed.

## Notes
- Users, courses, timetable, attendance, exams, registrations and teaching posts are stored in SQLite. Course progress, results and feedback remain sample data in the browser (`localStorage`, key `maisPrototypeDataV1`); **My profile → Reset sample data** only resets those browser samples.
- The shipped SQLite file preserves the records and exam dates from the merged source databases.

## Important limitations
This is still a **coursework prototype**. See "Security notes" in README_SQLITE.md before using real data.
