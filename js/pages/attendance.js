/* Attendance page */
(function () {
  const A = Shikshana, { esc } = A;
  let records = null, courseAttendance = null, error = null;
  let courses = null, courseData = null, selectedCourseCode = "", selectedDate = A.todayISO();

  function studentPage() {
    const heading = A.heading("Attendance", "Track your attendance records across your current courses.");
    if (error) return `${heading}${A.errorPanel(error)}`;
    if (!records || !courseAttendance) return `${heading}${A.loadingPanel()}`;

    const semester1 = records.filter(a => a.semester === 1);
    const semester2 = records.filter(a => a.semester === 2);
    const semester2Classes = courseAttendance.filter(a => a.semester === 2);
    const currentRecords = semester2.length ? semester2 : records;
    const attended = currentRecords.reduce((n, a) => n + a.attended, 0);
    const total = currentRecords.reduce((n, a) => n + a.total, 0);
    const overall = total ? Math.round(attended / total * 100) : 0;
    const courseRows = list => list.map(a => {
      const p = Math.round(a.attended / a.total * 100);
      return `<div class="course-row"><div class="stat-icon">◷</div><div class="row-main"><strong>${esc(a.courseName)}</strong><small>${a.attended} of ${a.total} classes attended · ${esc(a.term)}</small><div class="progress"><span style="width:${p}%;background:${p < 75 ? "var(--orange)" : "var(--blue)"}"></span></div></div><div class="row-end"><strong>${p}%</strong><small>${p < 75 ? '<span class="badge orange">Review</span>' : '<span class="badge green">Good</span>'}</small></div></div>`;
    }).join("");
    return `${heading}
    <div class="stats">
      ${A.stat("◷", overall + "%", "Current semester attendance")}
      ${A.stat("✓", attended, "Semester 2 classes attended")}
      ${A.stat("▦", total, "Semester 2 classes scheduled")}
      ${A.stat("!", total - attended, "Semester 2 classes missed")}
    </div>
    <div class="panel">
      ${A.panelHead("Semester 2 — Current", "Your current attendance for all second-semester courses.")}
      ${semester2.length ? courseRows(semester2) : '<div class="empty-state"><h3>No Semester 2 attendance</h3><p>No current-semester attendance has been recorded yet.</p></div>'}
    </div>
    <div class="panel">
      ${A.panelHead("Individual class attendance", "See the date-by-date attendance recorded by your lecturers for Semester 2.")}
      <div class="table-wrap"><table>
        <thead><tr><th>Date</th><th>Course</th><th>Status</th></tr></thead>
        <tbody>${semester2Classes.map(a => `<tr><td>${esc(A.prettyDate(a.date))}</td><td>${esc(a.courseCode)} · ${esc(a.courseName)}</td>
          <td><span class="badge ${a.status === "PRESENT" ? "green" : "orange"}">${esc(a.status)}</span></td></tr>`).join("")
          || '<tr><td colspan="3" class="muted">No individual class attendance has been recorded yet.</td></tr>'}</tbody>
      </table></div>
    </div>
    <div class="panel">
      ${A.panelHead("Semester 1 — Completed", "Completed first-semester attendance is kept separately.")}
      ${semester1.length ? courseRows(semester1) : '<div class="empty-state"><h3>No Semester 1 records</h3><p>No completed first-semester attendance has been recorded.</p></div>'}
    </div>
    <div class="notice warning">Attendance is loaded from PostgreSQL. Seeded accounts use illustrative sample records.</div>`;
  }

  function lecturerPage() {
    const heading = A.heading("Attendance", "Record and review attendance for students in your assigned subjects.");
    if (error) return `${heading}${A.errorPanel(error)}`;
    if (!courses) return `${heading}${A.loadingPanel()}`;
    if (!courses.length) {
      return `${heading}<div class="panel empty-state"><h3>No courses assigned</h3><p>Contact Administration to confirm your course assignments.</p></div>`;
    }

    const options = courses.map(course => `<option value="${esc(course.courseCode)}"${course.courseCode === selectedCourseCode ? " selected" : ""}>
      Semester ${course.semester} · ${esc(course.courseCode)} · ${esc(course.courseName)}
    </option>`).join("");
    const selector = `<div class="panel"><div class="field"><label for="lecturerAttendanceCourse">My assigned courses</label>
      <select id="lecturerAttendanceCourse">${options}</select></div></div>`;
    if (!courseData) return `${heading}${selector}${A.loadingPanel()}`;

    const course = courseData.course;
    const canRecord = course.semester === 2 && courseData.students.length > 0;
    const existing = new Map(courseData.attendance
      .filter(item => item.date.slice(0, 10) === selectedDate)
      .map(item => [item.studentId, item.status]));
    const form = canRecord ? `
    <div class="panel">
      ${A.panelHead("Record class attendance", `Mark each enrolled student Present or Absent for ${esc(course.courseCode)} on the selected date.`)}
      <form id="lecturerAttendanceForm">
        <div class="field"><label for="lecturerAttendanceDate">Class date</label>
          <input id="lecturerAttendanceDate" name="date" type="date" max="${A.todayISO()}" value="${esc(selectedDate)}" required></div>
        <div class="table-wrap"><table>
          <thead><tr><th>Student</th><th>University ID</th><th>Attendance</th></tr></thead>
          <tbody>${courseData.students.map(student => {
            const status = existing.get(student.userId) || "PRESENT";
            return `<tr><td>${esc(student.name)}</td><td>${esc(student.universityId)}</td>
              <td><select aria-label="${esc(student.name)} attendance" data-student-id="${student.userId}">
                <option value="PRESENT"${status === "PRESENT" ? " selected" : ""}>Present</option>
                <option value="ABSENT"${status === "ABSENT" ? " selected" : ""}>Absent</option>
              </select></td></tr>`;
          }).join("")}</tbody>
        </table></div>
        <button class="primary" type="submit" style="margin-top:14px">Save class attendance</button>
      </form>
    </div>` : `<div class="notice warning">${course.semester === 2
      ? "No active students are enrolled in this course, so attendance cannot be recorded."
      : "This subject is not in the current Semester 2; its attendance is read-only."}</div>`;
    const history = courseData.attendance.length ? courseData.attendance.map(item => `<tr>
      <td>${esc(A.prettyDate(item.date))}</td><td>${esc(item.studentName)}</td><td>${esc(item.universityId)}</td>
      <td><span class="badge ${item.status === "PRESENT" ? "green" : "orange"}">${esc(item.status)}</span></td>
    </tr>`).join("") : '<tr><td colspan="4" class="muted">No class attendance recorded yet.</td></tr>';

    return `${heading}${selector}
    <div class="panel">${A.panelHead(`${esc(course.courseCode)} · ${esc(course.courseName)}`,
      `${esc(course.faculty)} · Semester ${course.semester} · ${course.credits} ECTS`)}
      ${canRecord ? `<p class="muted">${courseData.students.length} active students are enrolled in this course.</p>` : ""}
    </div>
    ${form}
    <div class="panel">
      ${A.panelHead("Attendance history", "Recorded attendance for this assigned subject.")}
      <div class="table-wrap"><table>
        <thead><tr><th>Date</th><th>Student</th><th>University ID</th><th>Status</th></tr></thead>
        <tbody>${history}</tbody>
      </table></div>
    </div>`;
  }

  function page() {
    if (A.user.role === "Lecturer") return lecturerPage();
    if (A.user.role === "Student") return studentPage();
    return `${A.heading("Attendance", "Attendance records for students and lecturers.")}<div class="notice warning">This page is available to student and lecturer accounts.</div>`;
  }

  A.start({
    page: "attendance",
    render: page,
    wire(content) {
      const loadStudentAttendance = () => {
        records = courseAttendance = null;
        error = null;
        A.render();
        A.api.attendance()
          .then(data => { records = data.records; courseAttendance = data.courseAttendance; })
          .catch(ex => { error = ex.message; })
          .finally(A.render);
      };
      const loadLecturerCourse = async () => {
        courseData = null;
        error = null;
        A.render();
        if (!selectedCourseCode) return;
        try { courseData = await A.api.lecturerCourse(selectedCourseCode); }
        catch (ex) { error = ex.message; }
        A.render();
      };
      const loadLecturerCourses = async () => {
        courses = null;
        courseData = null;
        error = null;
        A.render();
        try {
          courses = await A.api.lecturerCourses();
          const currentCourse = courses.find(course => course.semester === 2);
          selectedCourseCode = currentCourse ? currentCourse.courseCode
            : courses.length ? courses[0].courseCode : "";
          if (selectedCourseCode) {
            await loadLecturerCourse();
            return;
          }
        } catch (ex) {
          error = ex.message;
        }
        A.render();
      };
      content.addEventListener("click", e => {
        if (!e.target.closest("[data-retry]")) return;
        if (A.user.role === "Lecturer") loadLecturerCourses();
        else loadStudentAttendance();
      });
      content.addEventListener("change", async e => {
        if (e.target.id === "lecturerAttendanceCourse") {
          selectedCourseCode = e.target.value;
          await loadLecturerCourse();
        } else if (e.target.id === "lecturerAttendanceDate") {
          selectedDate = e.target.value;
          A.render();
        }
      });
      content.addEventListener("submit", async e => {
        const form = e.target.closest("#lecturerAttendanceForm");
        if (!form) return;
        e.preventDefault();
        const button = form.querySelector('[type="submit"]');
        button.disabled = true;
        const data = Object.fromEntries(new FormData(form).entries());
        data.records = [...form.querySelectorAll("[data-student-id]")].map(select => ({
          studentId: Number(select.dataset.studentId), status: select.value
        }));
        try {
          await A.api.saveClassAttendance(selectedCourseCode, data);
          await loadLecturerCourse();
          A.toast("Class attendance saved.");
        } catch (ex) {
          A.toast(ex.message);
          button.disabled = false;
        }
      });
      if (A.user.role === "Lecturer") loadLecturerCourses();
      else if (A.user.role === "Student") loadStudentAttendance();
    }
  });
})();
