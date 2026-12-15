/* Dashboard page */
(function () {
  const A = Shikshana, { esc, prettyDate } = A;

  function todaysClasses(timetable) {
    const idx = A.todayIndex();
    if (idx > 4) return [];
    return timetable.filter(item => item.day === idx).sort((a, b) => a.slot - b.slot);
  }

  function learningUpdates() {
    if (learning === null) {
      return `<section class="panel">
        ${A.panelHead("Course updates", "Announcements and assignments from your lecturers.",
          `<button id="refreshLearning" class="outline" type="button"${learningLoading ? " disabled" : ""}>Refresh</button>`)}
        ${learningError
          ? `<p class="notice warning">${esc(learningError)}</p>`
          : '<p class="muted">Loading course updates…</p>'}
      </section>`;
    }
    return `<section class="panel">
      ${A.panelHead("Course updates", "Announcements and assignments from your lecturers.",
        `<button id="refreshLearning" class="outline" type="button"${learningLoading ? " disabled" : ""}>Refresh</button>`)}
      ${learningError ? `<p class="notice warning">Could not refresh course updates: ${esc(learningError)}</p>` : ""}
      <h3>Announcements</h3>
      ${learning.announcements.slice(0, 3).map(item => `<div class="course-row"><div class="stat-icon">!</div><div class="row-main">
        <strong>${esc(item.title)}</strong><small>${esc(item.courseCode)} · ${prettyDate(item.postedAt.slice(0, 10))}</small>
        <p class="muted">${esc(item.message)}</p></div></div>`).join("") || '<p class="muted">No course announcements yet.</p>'}
      <h3>Assignments</h3>
      ${learning.assignments.slice(0, 3).map(item => `<div class="course-row"><div class="stat-icon">▤</div><div class="row-main">
        <strong>${esc(item.title)}</strong><small>${esc(item.courseCode)} · Due ${prettyDate(item.dueDate)} · ${item.maxPoints} points</small>
        <p class="muted">${esc(item.instructions)}</p></div></div>`).join("") || '<p class="muted">No assignments posted yet.</p>'}
      <button class="text-link" data-go="courses">View all course updates →</button>
    </section>`;
  }

  let exams = null, regs = null, attendanceRecords = null, timetableClasses = null;
  let lecturerCourses = null, examsError = null, registrationsError = null, attendanceError = null;
  let timetableError = null, lecturerCoursesError = null;
  let learning = null, learningError = null, learningLoading = false;

  function page() {
    const { state, user } = A;
    const isStudent = user.role === "Student";
    const isLecturer = user.role === "Lecturer";
    const facultyCourses = state.courses.filter(c => c.faculty === user.faculty);
    const assignedCourseCodes = isLecturer && lecturerCourses
      ? new Set(lecturerCourses.map(course => course.courseCode))
      : null;
    const visibleCourses = user.role === "Administrative Staff" ? state.courses
      : isLecturer ? facultyCourses.filter(course => assignedCourseCodes && assignedCourseCodes.has(course.code))
        : facultyCourses;
    const visibleTimetable = isLecturer
      ? assignedCourseCodes && timetableClasses
        ? timetableClasses.filter(item => assignedCourseCodes.has(item.code))
        : null
      : timetableClasses;
    const myRegs = (regs || []).filter(r => r.status === "Active");
    const credits = state.results.filter(r => r.status === "Passed").reduce((n, r) => n + r.credits, 0);
    const semester2Records = (attendanceRecords || []).filter(record => record.semester === 2);
    const attended = semester2Records.reduce((n, record) => n + record.attended, 0);
    const total = semester2Records.reduce((n, record) => n + record.total, 0);
    const attendance = attendanceRecords === null ? null : total ? Math.round(attended / total * 100) : 0;
    const upcoming = (exams || []).filter(e => new Date(e.dateTime) > new Date() && e.status !== "Cancelled").slice(0, 3);   // API returns them in date order
    const hour = new Date().getHours();
    const greeting = hour < 12 ? "morning" : hour < 18 ? "afternoon" : "evening";
    const classes = todaysClasses(visibleTimetable || []);
    const courseCount = lecturerCoursesError ? "!" : isLecturer && lecturerCourses === null
      ? "…" : isLecturer ? lecturerCourses.length : visibleCourses.length;
    const courseSummary = lecturerCoursesError ? "Assigned subjects could not be loaded."
      : lecturerCourses === null ? "Loading assigned subjects…"
        : `${lecturerCourses.length} subject(s) assigned`;
    const dashboardCourses = isLecturer
      ? visibleCourses.slice(0, 4)
      : visibleCourses.filter(c => c.semester === 2).slice(0, 4);
    const roleAction = isStudent ? '<button class="primary" data-go="exams">+ Register for an exam</button>' : "";
    const stats = isStudent
      ? `${A.stat("▤", visibleCourses.length, "Faculty courses", user.faculty || "All faculties")}
        ${A.stat("▣", registrationsError ? "!" : regs !== null ? myRegs.length : "…", "Active exam registrations", "Your account")}
        ${A.stat("★", credits, "Credits earned", "Sample results")}
        ${A.stat("◷", attendanceError ? "!" : attendance === null ? "…" : attendance + "%", "Attendance rate", "Across courses")}`
      : `${A.stat("▤", courseCount, isLecturer ? "Assigned subjects" : "Faculty courses", user.faculty || "All faculties")}
        ${A.stat("▣", examsError ? "!" : exams !== null ? upcoming.length : "…", "Upcoming exams", "Year-round")}
        ${A.stat("★", visibleCourses.reduce((n, c) => n + c.credits, 0), "ECTS on offer")}
        ${A.stat("◷", user.role === "Lecturer" || user.role === "Faculty Member" ? "Teaching" : "Administration", "Workspace")}`;
    const overview = isStudent
      ? `<section class="panel">
          ${A.panelHead("Academic overview", "A quick look at your progress.")}
          <div class="course-row"><div class="stat-icon">★</div><div class="row-main"><strong>Credits completed</strong><small>${credits} credits earned in this sample profile</small><div class="progress"><span style="width:${Math.min(100, credits / 60 * 100)}%"></span></div></div></div>
          <div class="course-row"><div class="stat-icon">◷</div><div class="row-main"><strong>Attendance</strong><small>${attendanceError ? "Could not load attendance." : attendance === null ? "Loading attendance…" : `${attendance}% average attendance`}</small><div class="progress"><span style="width:${attendance || 0}%"></span></div></div></div>
          <div class="course-row"><div class="stat-icon">✓</div><div class="row-main"><strong>Registration status</strong><small>${regs === null ? registrationsError ? "Could not load registrations." : "Loading…" : myRegs.length ? `${myRegs.length} active exam registration(s)` : "No exams registered yet"}</small></div></div>
        </section>`
      : `<section class="panel">
          ${A.panelHead(user.role === "Administrative Staff" ? "Administration workspace" : "Teaching workspace", "Role-appropriate university tools.")}
          <div class="course-row"><div class="stat-icon">▤</div><div class="row-main"><strong>${isLecturer ? "Assigned subjects" : "Faculty courses"}</strong><small>${isLecturer ? courseSummary : `${esc(user.faculty || "All faculties")} · semesters 1–4 · course credits`}</small></div><div class="row-end"><button class="text-link" data-go="courses">Open →</button></div></div>
          <div class="course-row"><div class="stat-icon">★</div><div class="row-main"><strong>Academic credits</strong><small>Course catalogue overview; student results are private.</small></div><div class="row-end"><button class="text-link" data-go="credits">Open →</button></div></div>
          ${user.role === "Administrative Staff" ? '<div class="course-row"><div class="stat-icon">⚙</div><div class="row-main"><strong>Examination and account operations</strong><small>Review scheduled exams and portal users.</small></div><div class="row-end"><button class="text-link" data-go="administration">Open →</button></div></div>' : ""}
        </section>`;

    return `${A.heading(`Good ${greeting}, ${user.name.split(" ")[0]}`, `Your ${user.faculty || "university"} portal overview.`, roleAction)}
    <div class="stats">${stats}</div>
    <div class="grid-2">
      <section class="panel">
        ${A.panelHead("Upcoming examinations", "Keep track of your next assessment dates.", '<button class="text-link" data-go="exams">View all →</button>')}
        ${examsError ? `<div class="empty-state"><h3>Couldn’t load examinations</h3><p>${esc(examsError)}</p></div>` : exams === null ? '<div class="empty-state"><h3>Loading…</h3></div>' : upcoming.length ? upcoming.map(e => `<div class="course-row"><div class="course-code">${esc(e.code)}</div><div class="row-main"><strong>${esc(e.name)}</strong><small>${prettyDate(e.date)} · ${esc(e.time)} · Room ${esc(e.room)}</small></div><div class="row-end">${A.examBadge(e)}</div></div>`).join("") : '<div class="empty-state"><h3>No upcoming exams</h3></div>'}
      </section>
      <section class="panel">
        ${A.panelHead("Today's classes", A.todayIndex() > 4 ? "It's the weekend." : "Your timetable for today.", '<button class="text-link" data-go="timetable">Full timetable →</button>')}
        ${timetableError || lecturerCoursesError ? `<div class="empty-state"><h3>Couldn’t load timetable</h3><p>${esc(timetableError || lecturerCoursesError)}</p></div>`
          : !visibleTimetable ? '<div class="empty-state"><h3>Loading timetable…</h3></div>'
            : classes.length ? classes.map(t => `<div class="course-row"><div class="course-code">${esc(t.code)}</div><div class="row-main"><strong>${esc(t.courseName)}</strong><small>${A.SLOTS[t.slot]} · ${esc(t.type)} · ${esc(t.room)}</small></div></div>`).join("")
              : '<div class="empty-state"><h3>No classes today</h3><p>Nothing is scheduled for today.</p></div>'}
      </section>
    </div>
    <div class="grid-2">
      ${overview}
      <section class="panel">
        ${A.panelHead(isLecturer ? "Your assigned subjects" : "Your courses", isLecturer ? "Subjects assigned to your lecturer account." : "Semester 2 overview for your selected faculty.", '<button class="text-link" data-go="courses">All courses →</button>')}
        ${lecturerCoursesError ? `<div class="empty-state"><p>${esc(lecturerCoursesError)}</p></div>`
          : isLecturer && lecturerCourses === null ? '<div class="empty-state"><h3>Loading assigned subjects…</h3></div>'
            : dashboardCourses.map(c => `<div class="course-row"><div class="course-code">${esc(c.code)}</div><div class="row-main"><strong>${esc(c.name)}</strong><small>${esc(c.lecturer)} · ${c.credits} ECTS</small><div class="progress"><span style="width:${c.progress}%"></span></div></div><div class="row-end"><strong>${c.progress}%</strong><small>Progress</small></div></div>`).join("")
              || '<div class="empty-state"><h3>No assigned subjects</h3></div>'}
      </section>
    </div>
    ${isStudent ? learningUpdates() : ""}`;
  }

  A.start({
    page: "dashboard", render: page,
    wire(content) {
      const isStudent = A.user.role === "Student";
      function loadSection(request, onSuccess, onError) {
        request.then(onSuccess).catch(ex => onError(ex.message)).finally(() => A.render());
      }

      loadSection(A.api.exams(), value => { exams = value; }, message => { examsError = message; });
      loadSection(A.api.timetable(), value => { timetableClasses = value; }, message => { timetableError = message; });
      if (A.user.role === "Lecturer") {
        loadSection(A.api.lecturerCourses(), value => { lecturerCourses = value; }, message => { lecturerCoursesError = message; });
      }
      if (isStudent) {
        loadSection(A.api.myRegistrations(), value => { regs = value; }, message => { registrationsError = message; });
        loadSection(A.api.attendance(), value => {
          if (!value || !Array.isArray(value.records)) throw new Error("Attendance response was invalid.");
          attendanceRecords = value.records;
        }, message => { attendanceError = message; });
        content.addEventListener("click", e => {
          if (e.target.closest("#refreshLearning")) loadStudentLearning();
        });
        loadStudentLearning();
        const refreshWhenVisible = () => {
          if (document.visibilityState === "visible") loadStudentLearning();
        };
        window.addEventListener("focus", refreshWhenVisible);
        document.addEventListener("visibilitychange", refreshWhenVisible);
        window.setInterval(refreshWhenVisible, 30000);
      } else {
        regs = [];
        attendanceRecords = [];
      }
    }
  });

  async function loadStudentLearning() {
    if (learningLoading) return;
    learningLoading = true;
    learningError = null;
    A.render();
    try { learning = await A.api.studentLearning(); }
    catch (ex) { learningError = ex.message; }
    finally {
      learningLoading = false;
      A.render();
    }
  }
})();
