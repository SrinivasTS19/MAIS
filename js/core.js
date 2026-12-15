/* SHIKSHANA core — shared data, session, layout shell and helpers.
   Loaded first on every page. Classic script (no ES modules) so the site runs from file://. */
(function () {
  "use strict";

  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];

  const STORE_KEY = "maisPrototypeDataV1"; // same key as the earlier prototype, so saved data still loads
  const SAMPLE_DATA_VERSION = 2;
  const SESSION_KEY = "shikshanaSessionV2";
  const SESSION_PREFIX = "shikshana:v2:";
  const FLASH_KEY = "shikshanaFlash";

  const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"];
  const SLOTS = ["08:00 – 09:40", "09:50 – 11:30", "11:40 – 13:20", "13:30 – 15:10", "15:20 – 17:00"];
  const FACULTIES = [
    { name: "Informatics", lecturers: ["Dr. M. Novak", "Dr. A. Kovac", "Ing. P. Urban", "Dr. K. Horvath"], semesters: [
      [["INF101", "Programming Fundamentals"], ["INF102", "Engineering Mathematics I"], ["INF103", "Digital Systems"], ["INF104", "Computer Systems"]],
      [["INF201", "Object-Oriented Programming"], ["INF202", "Data Structures"], ["INF203", "Database Systems"], ["INF204", "Discrete Mathematics"]],
      [["INF301", "Operating Systems"], ["INF302", "Computer Networks"], ["DI", "Data Engineering"], ["INF304", "Software Testing"]],
      [["PSI", "Advanced Software Engineering"], ["MaS", "Modelling and Simulation"], ["ATIK", "Current Trends in Informatics"], ["INF404", "Information Security"]]
    ] },
    { name: "Mechanics", lecturers: ["Dr. R. Mehta", "Dr. L. Novak", "Eng. P. Dvorak", "Dr. S. Rao"], semesters: [
      [["MEC101", "Engineering Mathematics I"], ["MEC102", "Engineering Mechanics"], ["MEC103", "Engineering Drawing"], ["MEC104", "Materials Science"]],
      [["MEC201", "Thermodynamics I"], ["MEC202", "Fluid Mechanics I"], ["MEC203", "Manufacturing Processes"], ["MEC204", "Strength of Materials"]],
      [["MEC301", "Machine Design I"], ["MEC302", "Heat Transfer"], ["MEC303", "Dynamics of Machines"], ["MEC304", "Fluid Mechanics II"]],
      [["MEC401", "CAD / CAM"], ["MEC402", "Internal Combustion Engines"], ["MEC403", "Mechatronics"], ["MEC404", "Industrial Engineering"]]
    ] },
    { name: "Economics", lecturers: ["Dr. A. Sen", "Dr. M. Klein", "Dr. N. Iyer", "Dr. T. Novak"], semesters: [
      [["ECO101", "Principles of Microeconomics"], ["ECO102", "Mathematics for Economics"], ["ECO103", "Introduction to Accounting"], ["ECO104", "Business Statistics"]],
      [["ECO201", "Macroeconomics"], ["ECO202", "Econometrics I"], ["ECO203", "Public Finance"], ["ECO204", "Financial Accounting"]],
      [["ECO301", "International Economics"], ["ECO302", "Development Economics"], ["ECO303", "Money and Banking"], ["ECO304", "Econometrics II"]],
      [["ECO401", "Industrial Organization"], ["ECO402", "Public Economics"], ["ECO403", "Economic Policy"], ["ECO404", "Research Methods"]]
    ] },
    { name: "Electrical", lecturers: ["Dr. P. Shah", "Dr. J. Novak", "Eng. S. Kulkarni", "Dr. E. Urban"], semesters: [
      [["ELE101", "Circuit Analysis I"], ["ELE102", "Engineering Mathematics I"], ["ELE103", "Electrical Measurements"], ["ELE104", "Digital Fundamentals"]],
      [["ELE201", "Circuit Analysis II"], ["ELE202", "Electronic Devices"], ["ELE203", "Electromagnetic Fields"], ["ELE204", "Signals and Systems"]],
      [["ELE301", "Electrical Machines I"], ["ELE302", "Power Systems I"], ["ELE303", "Control Systems"], ["ELE304", "Microprocessors"]],
      [["ELE401", "Electrical Machines II"], ["ELE402", "Power Electronics"], ["ELE403", "Renewable Energy Systems"], ["ELE404", "High Voltage Engineering"]]
    ] }
  ];

  function makeCourses() {
    return FACULTIES.flatMap(faculty => faculty.semesters.flatMap((subjects, semesterIndex) =>
      subjects.map(([code, name], subjectIndex) => ({
        code, name, faculty: faculty.name, semester: semesterIndex + 1,
        lecturer: faculty.lecturers[subjectIndex],
        credits: 6,
        progress: semesterIndex === 0 ? 100
          : semesterIndex === 1 ? 55 + ((semesterIndex * 11 + subjectIndex * 7) % 40)
            : 0
      }))
    ));
  }

  const NAV = [
    { page: "dashboard", icon: "▦", label: "Dashboard" },
    { page: "exams", icon: "▣", label: "Examinations" },
    { page: "registrations", icon: "✓", label: "My registrations", student: true },
    { page: "teaching", icon: "▣", label: "Teaching", lecturer: true },
    { page: "courses", icon: "▤", label: "Courses" },
    { page: "timetable", icon: "◫", label: "Timetable" },
    { page: "attendance", icon: "◷", label: "Attendance", roles: ["Student", "Lecturer"] },
    { page: "credits", icon: "★", label: "Credits & results" },
    { page: "feedback", icon: "✎", label: "Feedback" },
    { page: "administration", icon: "⚙", label: "Administration", staff: true },
    { page: "profile", icon: "○", label: "My profile" }
  ];

  const SEARCH_KEYWORDS = {
    dashboard: "home overview dashboard",
    exams: "exam examination register exam test",
    registrations: "registration cancel booked exam",
    teaching: "teaching classes marks assignments announcements",
    courses: "course subject enrol enroll",
    timetable: "timetable schedule class lesson lecture lab seminar",
    attendance: "attendance classes present",
    credits: "credit result grade marks",
    feedback: "feedback rate review survey comment",
    administration: "admin manage staff users",
    profile: "profile account personal details"
  };

  function canNavigate(item) {
    return (!item.staff || A.isStaff())
      && (!item.student || A.user.role === "Student")
      && (!item.lecturer || A.user.role === "Lecturer")
      && (!item.roles || item.roles.includes(A.user.role));
  }

  /* ---------- dates ---------- */
  const pad = n => String(n).padStart(2, "0");
  const toISO = d => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  const todayISO = () => toISO(new Date());
  const addDays = n => { const d = new Date(); d.setDate(d.getDate() + n); return toISO(d); };
  const todayIndex = () => (new Date().getDay() + 6) % 7; // Monday = 0 … Sunday = 6

  /* ---------- sample data (dates are relative to today so the demo always works) ---------- */
  function makeSeed() {
    const semesterOneCourses = makeCourses().filter(course => course.semester === 1);
    const attendanceTotals = [[8, 10], [7, 9], [9, 10], [6, 8]];
    const timetableSlots = [
      [0, 1, "Lecture", "B302"],
      [1, 0, "Lecture", "A204"],
      [2, 2, "Lecture", "C105"],
      [3, 1, "Seminar", "D210"]
    ];
    return {
      sampleDataVersion: SAMPLE_DATA_VERSION,
      courses: makeCourses(),
      attendance: semesterOneCourses.map((course, index) => ({
        courseCode: course.code,
        attended: attendanceTotals[index % attendanceTotals.length][0],
        total: attendanceTotals[index % attendanceTotals.length][1]
      })),
      results: [
        { course: "Programming Fundamentals", grade: "B", credits: 6, status: "Passed" },
        { course: "Engineering Mathematics I", grade: "A", credits: 6, status: "Passed" },
        { course: "Digital Systems", grade: "B", credits: 6, status: "Passed" },
        { course: "Computer Systems", grade: "C", credits: 6, status: "Passed" }
      ],
      // day: 0 = Monday … 4 = Friday, slot: index into SLOTS
      timetable: semesterOneCourses.flatMap((course, index) => {
        const [day, slot, type, room] = timetableSlots[index % timetableSlots.length];
        const classes = [{ id: `TT-${course.code}-LEC`, day, slot, code: course.code, type, room }];
        if (index % 4 === 2) {
          classes.push({ id: `TT-${course.code}-LAB`, day: 4, slot: 3, code: course.code, type: "Lab", room: "Lab 2" });
        }
        return classes;
      }),
      feedback: [
        { id: "FB-1001", studentId: "STU-2026-014", studentName: "Sample Student", anonymous: false, target: "PSI", category: "Teaching", rating: 5, comment: "Clear lectures and useful practical examples throughout the term.", createdAt: new Date(Date.now() - 3 * 864e5).toISOString(), status: "Submitted" },
        { id: "FB-1002", studentId: "STU-2026-022", studentName: "Sample Student", anonymous: true, target: "DI", category: "Workload", rating: 3, comment: "The lab assignments are interesting but the deadlines are tight.", createdAt: new Date(Date.now() - 6 * 864e5).toISOString(), status: "Reviewed" }
      ]
    };
  }

  function loadState() {
    const fresh = makeSeed();
    try {
      const saved = JSON.parse(localStorage.getItem(STORE_KEY));
      if (saved && typeof saved === "object") {
        // Older saves have no timetable/feedback: fill any missing section from the sample data.
        Object.keys(fresh).forEach(k => { if (!Array.isArray(saved[k])) saved[k] = fresh[k]; });
        const freshCodes = new Set(fresh.courses.map(c => c.code));
        saved.courses = [
          ...fresh.courses.map(course => {
            const previous = saved.courses.find(c => c.code === course.code);
             return previous && course.semester === 2 ? { ...course, progress: previous.progress } : course;
          }),
          ...saved.courses.filter(course => !freshCodes.has(course.code))
        ];
        saved.results = fresh.results;
        if (Number(saved.sampleDataVersion || 0) < SAMPLE_DATA_VERSION) {
          const legacySampleIds = new Set([...Array(9)].map((_, index) => `TT${index + 1}`));
          const newSampleIds = new Set(fresh.timetable.map(item => item.id));
          const customClasses = saved.timetable.filter(item => !legacySampleIds.has(item.id) && !newSampleIds.has(item.id));
          saved.attendance = fresh.attendance;
          saved.timetable = [...fresh.timetable, ...customClasses];
          saved.sampleDataVersion = SAMPLE_DATA_VERSION;
          try { localStorage.setItem(STORE_KEY, JSON.stringify(saved)); } catch (e) {}
        }
        return saved;
      }
    } catch (e) { /* fall through to sample data */ }
    return fresh;
  }

  /* ---------- session (simulated sign-in) ---------- */
  function readSession() {
    let u = null;
    try { const s = sessionStorage.getItem(SESSION_KEY); if (s) u = JSON.parse(s); } catch (e) {}
    try { if (!u && window.name.startsWith(SESSION_PREFIX)) u = JSON.parse(window.name.slice(SESSION_PREFIX.length)); } catch (e) {}
    return u && u.userId ? u : null;   // this is display info only; the real session is the server cookie
  }
  function writeSession(u) {
    const json = JSON.stringify(u);
    try { sessionStorage.setItem(SESSION_KEY, json); } catch (e) {}
    window.name = SESSION_PREFIX + json; // fallback for browsers that isolate file:// pages
  }
  function clearSession() {
    try { sessionStorage.removeItem(SESSION_KEY); } catch (e) {}
    if (window.name.startsWith("shikshana:")) window.name = "";
  }

  /* ---------- small helpers ---------- */
  const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const prettyDate = d => d ? new Date(d + "T12:00:00").toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" }) : "—";
  const initials = n => (n || "U").split(/\s+/).filter(Boolean).slice(0, 2).map(x => x[0]).join("").toUpperCase();

  const A = window.Shikshana = {
    $, $$, esc, prettyDate, initials, todayISO, addDays, todayIndex, DAYS, SLOTS, NAV,
    state: loadState(),
    user: readSession()
  };

  A.save = () => { try { localStorage.setItem(STORE_KEY, JSON.stringify(A.state)); } catch (e) {} };
  A.resetState = () => { A.state = makeSeed(); A.save(); };
  A.isStaff = () => !!A.user && A.user.role !== "Student";
  A.courseByCode = code => A.state.courses.find(c => c.code === code);

  // Called after the server accepted the login. Stores display info only (name, role); the real session is a server cookie.
  A.setUser = u => { A.user = u; writeSession(u); };
  A.clearSession = clearSession;
  A.signOut = () => {
    const done = () => { A.user = null; clearSession(); location.href = "login.html"; };
    if (A.api) A.api.logout().then(done, done); else done();
  };

  A.flash = msg => { try { sessionStorage.setItem(FLASH_KEY, msg); } catch (e) {} };
  function takeFlash() {
    try { const m = sessionStorage.getItem(FLASH_KEY); sessionStorage.removeItem(FLASH_KEY); return m; } catch (e) { return null; }
  }

  A.toast = msg => {
    const t = $("#toast");
    if (!t) return;
    t.textContent = msg;
    t.classList.add("show");
    clearTimeout(A.toast.timer);
    A.toast.timer = setTimeout(() => t.classList.remove("show"), 2700);
  };

  /* ---------- shared UI pieces ---------- */
  A.heading = (title, subtitle, actions = "") =>
    `<div class="page-heading"><div><div class="crumb">SHIKSHANA / ${esc(title)}</div><h1>${esc(title)}</h1><p>${esc(subtitle)}</p></div><div class="heading-actions">${actions}</div></div>`;

  A.stat = (icon, value, label, change = "") =>
    `<div class="stat-card"><div class="stat-top"><div class="stat-icon">${icon}</div>${change ? `<span class="stat-change">${change}</span>` : ""}</div><div class="stat-value">${value}</div><div class="stat-label">${label}</div></div>`;

  A.panelHead = (title, subtitle = "", action = "") =>
    `<div class="panel-head"><div><h2>${title}</h2>${subtitle ? `<p>${subtitle}</p>` : ""}</div>${action}</div>`;

  A.examBadge = e => {
    if (e.status === "Cancelled") return '<span class="badge red">Cancelled</span>';
    if (e.status === "Completed") return '<span class="badge blue">Completed</span>';
    if (e.registered >= e.capacity || e.status === "Full") return '<span class="badge orange">Full</span>';
    return '<span class="badge green">Open</span>';
  };

  A.stars = n => "★".repeat(n) + "☆".repeat(5 - n);

  /* ---------- modal ---------- */
  A.closeModal = () => { const m = $("#activeModal"); if (m) m.remove(); };
  A.openModal = html => {
    A.closeModal();
    const back = document.createElement("div");
    back.className = "modal-backdrop";
    back.id = "activeModal";
    back.innerHTML = `<section class="modal" role="dialog" aria-modal="true">${html}</section>`;
    back.addEventListener("click", e => { if (e.target === back || e.target.closest("[data-close]")) A.closeModal(); });
    document.body.appendChild(back);
    const first = $("input, select, textarea, button", back);
    if (first) first.focus();
    return back;
  };
  A.showModal = (title, body, confirmText, onConfirm) => {
    const back = A.openModal(`<h2>${title}</h2><p>${body}</p><div class="modal-actions"><button class="outline" data-close>Go back</button><button class="primary" id="modalConfirm">${confirmText}</button></div>`);
    $("#modalConfirm", back).addEventListener("click", onConfirm);
  };
  document.addEventListener("keydown", e => { if (e.key === "Escape") A.closeModal(); });

  /* ---------- layout shell (sidebar + top bar) ---------- */
  function buildShell(page) {
    const nav = NAV.filter(canNavigate)
      .map(n => `<a class="nav-item${n.page === page ? " active" : ""}" href="${n.page}.html"${n.page === page ? ' aria-current="page"' : ""}><span aria-hidden="true">${n.icon}</span> ${n.label}</a>`).join("");
    const label = (NAV.find(n => n.page === page) || {}).label || "Portal";
    document.title = `${label} | SHIKSHANA`;
    $("#shell").innerHTML = `
      <div class="app">
        <aside class="sidebar" id="sidebar">
          <div class="brand"><div class="brand-mark small">S</div><div><strong>SHIKSHANA</strong><small>University portal</small></div></div>
          <div class="side-label">Workspace</div>
          <nav id="navigation" aria-label="Main">${nav}</nav>
          <div class="sidebar-bottom">
            <div class="help-box"><strong>Need help?</strong><p>This is a coursework prototype. Data is stored in this browser.</p></div>
            <button id="logoutBtn" class="logout" type="button">↪ Sign out</button>
          </div>
        </aside>
        <div class="scrim" id="scrim"></div>
        <main class="main">
          <header class="topbar">
            <button id="mobileMenu" class="mobile-menu" type="button" aria-label="Toggle navigation">☰</button>
            <div class="topbar-title"><span class="muted small-text">Academic year 2026/2027</span><strong class="top-title">${esc(label)}</strong></div>
            <div class="global-search-wrap">
              <span class="search-symbol" aria-hidden="true">⌕</span>
              <input id="globalSearch" class="global-search" type="search" placeholder="Search pages, courses, exams..." aria-label="Search the portal" autocomplete="off">
              <div id="searchResults" class="search-results hidden"></div>
            </div>
            <div class="top-actions">
              <button class="icon-action" id="helpBtn" type="button" title="Help" aria-label="Help">?</button>
              <button class="icon-action notification-action" id="notificationBtn" type="button" title="Notifications" aria-label="Notifications">♧<i></i></button>
            </div>
            <a class="top-user" href="profile.html"><div class="avatar">${esc(initials(A.user.name))}</div><div><strong>${esc(A.user.name)}</strong><small>${esc(A.user.role)}</small></div></a>
          </header>
          <div class="content" id="pageContent"></div>
          <footer>SHIKSHANA · University Management System <span>UI prototype for Advanced Software Engineering</span></footer>
        </main>
      </div>`;

    $("#logoutBtn").addEventListener("click", A.signOut);
    $("#mobileMenu").addEventListener("click", () => $("#sidebar").classList.toggle("open"));
    $("#scrim").addEventListener("click", () => $("#sidebar").classList.remove("open"));
    $("#helpBtn").addEventListener("click", () => A.toast("Help: choose a section from the left navigation or use the search box."));
    $("#notificationBtn").addEventListener("click", () => A.toast("You are all caught up. No new notifications."));
    wireSearch();
  }

  function wireSearch() {
    const input = $("#globalSearch"), box = $("#searchResults");
    const go = page => { location.href = page + ".html"; };
    let examCache = [];
    input.addEventListener("focus", () => { if (A.api) A.api.exams().then(x => { examCache = x; }).catch(() => {}); }, { once: true });
    function run(query) {
      const q = query.trim().toLowerCase();
      if (!q) { box.classList.add("hidden"); box.innerHTML = ""; return; }
      const pages = NAV.filter(n => canNavigate(n)
        && (n.label + " " + SEARCH_KEYWORDS[n.page]).toLowerCase().includes(q));
      const exams = examCache.filter(x => (x.name + " " + x.code + " " + x.id).toLowerCase().includes(q)).slice(0, 3);
      const courses = A.state.courses.filter(x =>
        (A.user.role === "Administrative Staff" || x.faculty === A.user.faculty) &&
        (x.name + " " + x.code).toLowerCase().includes(q)
      ).slice(0, 3);
      const html =
        pages.map(x => `<button type="button" data-search-page="${x.page}"><span>↗ ${esc(x.label)}</span><small>Open page</small></button>`).join("") +
        exams.map(x => `<button type="button" data-search-page="exams"><span>▣ ${esc(x.name)}</span><small>Exam · ${esc(x.code)}</small></button>`).join("") +
        courses.map(x => `<button type="button" data-search-page="courses"><span>▤ ${esc(x.name)}</span><small>Course · ${esc(x.code)}</small></button>`).join("");
      box.innerHTML = html || '<div class="search-empty">No matching pages, courses or exams found.</div>';
      box.classList.remove("hidden");
    }
    input.addEventListener("input", () => run(input.value));
    input.addEventListener("keydown", e => {
      if (e.key === "Escape") { input.value = ""; run(""); }
      if (e.key === "Enter") { const first = $("[data-search-page]", box); if (first) go(first.dataset.searchPage); }
    });
    box.addEventListener("click", e => { const b = e.target.closest("[data-search-page]"); if (b) go(b.dataset.searchPage); });
    document.addEventListener("click", e => { if (!e.target.closest(".global-search-wrap")) box.classList.add("hidden"); });
  }

  /* Every signed-in page calls this once.
     opts: { page, render: () => html, wire: (contentEl) => void } */
  A.start = ({ page, render, wire }) => {
    if (!A.user) { location.replace("login.html"); return false; }
    if (A.user.mustChangePassword && page !== "profile") {
      location.replace("profile.html");
      return false;
    }
    buildShell(page);
    const content = $("#pageContent");
    A.render = () => { content.innerHTML = render(); };
    A.render();
    content.addEventListener("click", e => { const g = e.target.closest("[data-go]"); if (g) location.href = g.dataset.go + ".html"; });
    if (wire) wire(content);
    // Keep several open tabs in sync.
    window.addEventListener("storage", ev => {
      if (ev.key && ev.key !== STORE_KEY) return;
      A.state = loadState();
      if (!$("#activeModal")) A.render();
    });
    const msg = takeFlash();
    if (msg) A.toast(msg);
    return true;
  };
})();
