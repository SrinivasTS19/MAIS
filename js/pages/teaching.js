/* Lecturer workspace: assigned courses, marks and course posts. */
(function () {
  const A = Shikshana, { $, esc, prettyDate } = A;
  let courses = null, courseData = null, selectedCourseCode = "", error = null;

  function courseOptions() {
    return courses.map(course => `<option value="${esc(course.courseCode)}"${course.courseCode === selectedCourseCode ? " selected" : ""}>
      Semester ${course.semester} · ${esc(course.courseCode)} · ${esc(course.courseName)}
    </option>`).join("");
  }

  function tableRows(rows, empty, render, columns = 5) {
    return rows.length ? rows.map(render).join("") : `<tr><td colspan="${columns}" class="muted">${empty}</td></tr>`;
  }

  function courseWorkspace() {
    if (selectedCourseCode && !courseData) return A.loadingPanel();
    if (!selectedCourseCode) {
      return '<div class="panel empty-state"><h3>No courses assigned</h3><p>Contact Administration to confirm your course assignments.</p></div>';
    }
    const course = courseData.course;
    const current = course.semester === 2;
    const legacyMarks = courseData.marks.filter(mark =>
      !/^Credit Test [1-3]$/.test(mark.assessment) || mark.maxScore !== 10 || mark.creditScore > 10
    );
    const rosterOptions = courseData.students.map(student =>
      `<option value="${student.userId}">${esc(student.name)} · ${esc(student.universityId)}</option>`
    ).join("");
    const activeTools = current && courseData.students.length ? `
    <div class="panel">
      ${A.panelHead("Record credit test score", "Each of the three credit tests is scored out of 10. A total of 16/30 is required to pass.")}
      <form id="internalMarkForm">
        <div class="field-grid">
          <div class="field"><label for="markStudent">Student</label><select id="markStudent" name="studentId" required>${rosterOptions}</select></div>
          <div class="field"><label for="markTestNumber">Credit test</label><select id="markTestNumber" name="testNumber" required>
            <option value="1">Credit Test 1</option><option value="2">Credit Test 2</option><option value="3">Credit Test 3</option>
          </select></div>
          <div class="field"><label for="markTestScore">Score out of 10</label><input id="markTestScore" name="testScore" type="number" min="0" max="10" step="0.01" required></div>
        </div>
        <button class="primary" type="submit">Save test score</button>
      </form>
    </div>
    <div class="panel">
      ${A.panelHead("Post an assignment", "Give students instructions, a due date and a maximum score.")}
      <form id="assignmentForm">
        <div class="field"><label for="assignmentTitle">Title</label><input id="assignmentTitle" name="title" maxlength="160" required></div>
        <div class="field"><label for="assignmentInstructions">Instructions</label><textarea id="assignmentInstructions" name="instructions" maxlength="5000" rows="3"></textarea></div>
        <div class="field-grid">
          <div class="field"><label for="assignmentDueDate">Due date</label><input id="assignmentDueDate" name="dueDate" type="date" min="${A.todayISO()}" required></div>
          <div class="field"><label for="assignmentMaxPoints">Maximum points</label><input id="assignmentMaxPoints" name="maxPoints" type="number" min="1" max="100" value="100" required></div>
        </div>
        <button class="primary" type="submit">Post assignment</button>
      </form>
    </div>
    <div class="panel">
      ${A.panelHead("Post a course announcement", "Share a course-specific notice with enrolled students.")}
      <form id="announcementForm">
        <div class="field"><label for="announcementTitle">Title</label><input id="announcementTitle" name="title" maxlength="160" required></div>
        <div class="field"><label for="announcementMessage">Message</label><textarea id="announcementMessage" name="message" maxlength="5000" rows="3" required></textarea></div>
        <button class="primary" type="submit">Post announcement</button>
      </form>
    </div>` : `
    <div class="notice warning">Only current Semester 2 courses accept new marks, assignments or announcements. This course is read-only for the current term.</div>`;

    return `
    <div class="panel">
      ${A.panelHead(`${esc(course.courseCode)} · ${esc(course.courseName)}`, `${esc(course.faculty)} · Semester ${course.semester} · ${course.credits} ECTS`)}
      ${current ? `<p class="muted">${courseData.students.length} active students are enrolled in this course.</p>` : ""}
    </div>
    ${current ? `
    <div class="panel">
      ${A.panelHead("Credit test results", "Students pass with at least 16 points across all three tests. Results stay pending until all three scores are recorded.")}
      <div class="table-wrap"><table>
        <thead><tr><th>Student</th><th>University ID</th><th>Credit Test 1</th><th>Credit Test 2</th><th>Credit Test 3</th><th>Total</th><th>Result</th></tr></thead>
        <tbody>${tableRows(courseData.creditTests, "No students are enrolled in this course.", result =>
          `<tr><td>${esc(result.studentName)}</td><td>${esc(result.universityId)}</td>
            ${result.testScores.map(score => `<td>${score === null ? "—" : `${score} / 10`}</td>`).join("")}
            <td>${result.totalScore === null ? "— / 30" : `${result.totalScore} / 30`}</td>
            <td>${result.result === "PENDING" ? `Pending (${result.completedTests}/3)` : result.result}</td></tr>`, 7
        )}</tbody>
      </table></div>
    </div>
    ${legacyMarks.length ? `<div class="panel">
      ${A.panelHead("Previously recorded marks", "Historical marks are preserved separately and do not count toward the three credit tests.")}
      <div class="table-wrap"><table>
        <thead><tr><th>Student</th><th>University ID</th><th>Assessment</th><th>Stored mark</th><th>Credit score</th><th>Recorded</th></tr></thead>
        <tbody>${tableRows(legacyMarks, "No historical marks.", mark =>
          `<tr><td>${esc(mark.studentName)}</td><td>${esc(mark.universityId)}</td><td>${esc(mark.assessment)}</td>
            <td>${mark.score} / ${mark.maxScore}</td><td>${mark.creditScore} / 30</td>
            <td>${prettyDate(mark.recordedAt.slice(0, 10))}</td></tr>`, 6
        )}</tbody>
      </table></div>
    </div>` : ""}
    <div class="panel">
      ${A.panelHead("Assignments", "Assignments posted for this course.")}
      ${courseData.assignments.map(item => `<div class="course-row"><div class="stat-icon">▤</div><div class="row-main">
        <strong>${esc(item.title)}</strong><small>Due ${prettyDate(item.dueDate)} · ${item.maxPoints} points</small>
        <p class="muted">${esc(item.instructions)}</p></div></div>`).join("") || '<div class="empty-state"><p>No assignments posted yet.</p></div>'}
    </div>
    <div class="panel">
      ${A.panelHead("Announcements", "Recent course-specific notices.")}
      ${courseData.announcements.map(item => `<div class="course-row"><div class="stat-icon">!</div><div class="row-main">
        <strong>${esc(item.title)}</strong><small>${prettyDate(item.postedAt.slice(0, 10))}</small>
        <p class="muted">${esc(item.message)}</p></div></div>`).join("") || '<div class="empty-state"><p>No announcements posted yet.</p></div>'}
    </div>` : ""}
    ${activeTools}`;
  }

  function page() {
    const heading = A.heading("Teaching", "Manage your assigned courses, internal marks, assignments and announcements.");
    if (A.user.role !== "Lecturer") {
      return `${heading}<div class="notice warning">This workspace is available to lecturer accounts.</div>`;
    }
    if (error) return `${heading}${A.errorPanel(error)}`;
    if (!courses) return `${heading}${A.loadingPanel()}`;
    if (!courses.length) return `${heading}${courseWorkspace()}`;
    const options = courseOptions();
    return `${heading}
      <div class="panel"><div class="field"><label for="teachingCourse">My assigned courses</label>
        <select id="teachingCourse">${options}</select></div></div>
      ${courseWorkspace()}`;
  }

  async function loadCourse() {
    courseData = null;
    A.render();
    if (selectedCourseCode) {
      try { courseData = await A.api.lecturerCourse(selectedCourseCode); }
      catch (ex) { error = ex.message; }
    }
    A.render();
  }

  async function refreshCourse(message) {
    await loadCourse();
    A.toast(message);
  }

  async function load() {
    error = null;
    A.render();
    try {
      courses = await A.api.lecturerCourses();
      const currentCourse = courses.find(course => course.semester === 2);
      selectedCourseCode = currentCourse ? currentCourse.courseCode
        : courses.length ? courses[0].courseCode : "";
      await loadCourse();
    } catch (ex) {
      error = ex.message;
      A.render();
    }
  }

  A.start({
    page: "teaching",
    render: page,
    wire(content) {
      content.addEventListener("change", async e => {
        if (e.target.id !== "teachingCourse") return;
        selectedCourseCode = e.target.value;
        error = null;
        await loadCourse();
      });
      content.addEventListener("submit", async e => {
        const form = e.target.closest("#internalMarkForm, #assignmentForm, #announcementForm");
        if (!form) return;
        e.preventDefault();
        const data = Object.fromEntries(new FormData(form).entries());
        const button = form.querySelector('[type="submit"]');
        button.disabled = true;
        try {
          if (form.id === "internalMarkForm") {
            data.studentId = Number(data.studentId);
            data.testNumber = Number(data.testNumber);
            data.testScore = Number(data.testScore);
            await A.api.saveInternalMark(selectedCourseCode, data);
            await refreshCourse("Credit test score saved.");
          } else if (form.id === "assignmentForm") {
            data.maxPoints = Number(data.maxPoints);
            await A.api.createAssignment(selectedCourseCode, data);
            await refreshCourse("Assignment posted.");
          } else {
            await A.api.createAnnouncement(selectedCourseCode, data);
            await refreshCourse("Announcement posted.");
          }
        } catch (ex) {
          A.toast(ex.message);
          button.disabled = false;
        }
      });
      content.addEventListener("click", e => {
        if (e.target.closest("[data-retry]")) load();
      });
      load();
    }
  });
})();
