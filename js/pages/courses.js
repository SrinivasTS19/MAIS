/* Courses page */
(function () {
  const A = Shikshana, { $, esc } = A;
  const faculties = ["Informatics", "Mechanics", "Economics", "Electrical"];
  const isAdmin = A.user.role === "Administrative Staff";
  const isLecturer = A.user.role === "Lecturer";
  let facultyFilter = isAdmin ? "All" : faculties.includes(A.user.faculty) ? A.user.faculty : "Informatics";
  let semesterFilter = "All";
  let query = "";
  let lecturerCourses = null, lecturerCoursesError = null;
  let learning = null, learningError = null, learningLoading = false;

  function rows(list) {
    if (!list.length) return '<tr><td colspan="7" class="muted">No courses match your filters.</td></tr>';
    return [1, 2, 3, 4].filter(semester => list.some(c => c.semester === semester)).map(semester => `
      <tr class="semester-divider"><th colspan="7">Semester ${semester}${facultyFilter === "All" ? "" : ` · ${esc(facultyFilter)}`}</th></tr>
      ${list.filter(c => c.semester === semester).map(c => {
        const progressLabel = c.semester === 1 ? "Completed"
          : c.semester === 2 ? `${c.progress}% · In progress`
            : "Not started";
        return `<tr>
        <td><strong>${esc(c.name)}</strong><br><span class="muted">${esc(c.code)}</span></td>
        <td>${esc(c.faculty)}</td>
        <td>Semester ${c.semester}</td>
        <td>${esc(c.lecturer)}</td>
        <td>${c.credits} ECTS</td>
        <td>${isLecturer ? '<span class="badge green">Assigned</span>' : `<div style="min-width:140px"><strong>${progressLabel}</strong><div class="progress"><span style="width:${c.progress}%"></span></div></div>`}</td>
        <td><span class="badge ${isLecturer ? "green" : "blue"}">${isLecturer ? "My subject" : "Catalogue"}</span></td>
      </tr>`;
      }).join("")}`).join("");
  }

  function visibleCourses() {
    const q = query.toLowerCase();
    const source = isLecturer ? lecturerCourses.map(course => ({
      code: course.courseCode,
      name: course.courseName,
      faculty: course.faculty,
      semester: course.semester,
      lecturer: A.user.name,
      credits: course.credits,
      progress: 0
    })) : A.state.courses;
    return source.filter(course =>
      (facultyFilter === "All" || course.faculty === facultyFilter) &&
      (semesterFilter === "All" || course.semester === Number(semesterFilter)) &&
      (course.name + " " + course.code + " " + course.faculty + " " + course.lecturer).toLowerCase().includes(q)
    );
  }

  function learningPanel() {
    if (learningError && !learning) return `<div class="panel">${A.errorPanel(learningError)}</div>`;
    if (!learning) return `<div class="panel">${A.loadingPanel()}</div>`;
    return `<section class="panel">
      ${A.panelHead("My Semester 2 learning", "Announcements and assignments from your lecturers refresh automatically while this page is open.",
        `<button id="refreshLearning" class="outline" type="button"${learningLoading ? " disabled" : ""}>Refresh</button>`)}
      ${learningError ? A.errorPanel(learningError) : ""}
      <h3>Announcements</h3>
      ${learning.announcements.map(item => `<div class="course-row"><div class="stat-icon">!</div><div class="row-main">
        <strong>${esc(item.title)}</strong><small>${esc(item.courseCode)} · ${esc(item.courseName)} · ${A.prettyDate(item.postedAt.slice(0, 10))}</small>
        <p class="muted">${esc(item.message)}</p></div></div>`).join("") || '<p class="muted">No course announcements yet.</p>'}
      <h3>Assignments</h3>
      ${learning.assignments.map(item => `<div class="course-row"><div class="stat-icon">▤</div><div class="row-main">
        <strong>${esc(item.title)}</strong><small>${esc(item.courseCode)} · ${esc(item.courseName)} · Due ${A.prettyDate(item.dueDate)} · ${item.maxPoints} points</small>
        <p class="muted">${esc(item.instructions)}</p></div></div>`).join("") || '<p class="muted">No assignments posted yet.</p>'}
    </section>`;
  }

  function page() {
    const heading = A.heading("Courses", isLecturer
      ? "View the subjects assigned to your lecturer account."
      : "Browse the faculty course catalogue, organised across the first four semesters.");
    if (isLecturer && lecturerCoursesError) return `${heading}${A.errorPanel(lecturerCoursesError)}`;
    if (isLecturer && lecturerCourses === null) return `${heading}${A.loadingPanel()}`;
    if (isLecturer && !lecturerCourses.length) {
      return `${heading}<div class="panel empty-state"><h3>No courses assigned</h3><p>Contact Administration to confirm your subject assignments.</p></div>`;
    }
    const facultyOptions = [["All", "All faculties"], ...faculties.map(f => [f, f])];
    const semesterOptions = [["All", "All semesters"], ...[1, 2, 3, 4].map(s => [String(s), `Semester ${s}`])];
    const facultyControl = isAdmin
      ? `<select id="facultyFilter" aria-label="Filter by faculty">${facultyOptions.map(([v, l]) => `<option value="${v}"${v === facultyFilter ? " selected" : ""}>${l}</option>`).join("")}</select>`
      : `<span class="badge blue">Faculty: ${esc(A.user.faculty)}</span>`;
    return `${heading}
    <div class="toolbar">
      <div class="search-wrap"><input class="search-input" id="courseSearch" placeholder="Search courses..." aria-label="Search courses" value="${esc(query)}"></div>
      ${facultyControl}
      <select id="semesterFilter" aria-label="Filter by semester">${semesterOptions.map(([v, l]) => `<option value="${v}"${v === semesterFilter ? " selected" : ""}>${l}</option>`).join("")}</select>
    </div>
    <div class="panel"><div class="table-wrap"><table>
      <thead><tr><th>Course</th><th>Faculty</th><th>Semester</th><th>Lecturer</th><th>Credits</th><th>${isLecturer ? "Assignment" : "Progress"}</th><th>${isLecturer ? "Status" : "Catalogue"}</th></tr></thead>
      <tbody id="courseRows">${rows(visibleCourses())}</tbody>
    </table></div></div>
    ${A.user.role === "Student" ? learningPanel() : ""}`;
  }

  A.start({
    page: "courses", render: page,
    wire(c) {
      c.addEventListener("input", e => {
        if (e.target.id !== "courseSearch") return;
        query = e.target.value;
        $("#courseRows").innerHTML = rows(visibleCourses());
      });
      c.addEventListener("change", e => {
        if (e.target.id === "facultyFilter") facultyFilter = e.target.value;
        if (e.target.id === "semesterFilter") semesterFilter = e.target.value;
        if (e.target.id === "facultyFilter" || e.target.id === "semesterFilter") $("#courseRows").innerHTML = rows(visibleCourses());
      });
      c.addEventListener("click", e => {
        if (e.target.closest("#refreshLearning")) {
          loadLearning();
          return;
        }
        if (!e.target.closest("[data-retry]")) return;
        if (isLecturer) {
          lecturerCoursesError = null;
          loadLecturerCourses();
        } else {
          learningError = null;
          loadLearning();
        }
      });
      if (isLecturer) loadLecturerCourses();
      if (A.user.role === "Student") {
        loadLearning();
        const refreshWhenVisible = () => {
          if (document.visibilityState === "visible") loadLearning();
        };
        window.addEventListener("focus", refreshWhenVisible);
        document.addEventListener("visibilitychange", refreshWhenVisible);
        window.setInterval(refreshWhenVisible, 30000);
      }
    }
  });

  async function loadLearning() {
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

  async function loadLecturerCourses() {
    lecturerCourses = null;
    lecturerCoursesError = null;
    A.render();
    try { lecturerCourses = await A.api.lecturerCourses(); }
    catch (ex) { lecturerCoursesError = ex.message; }
    A.render();
  }
})();
