/* Credits & results page */
(function () {
  const A = Shikshana, { esc } = A;
  let learning = null, learningError = null, learningLoading = false;

  function studentPage() {
    const faculty = A.user.faculty || "Informatics";
    const courses = A.state.courses.filter(c => c.faculty === faculty && c.semester === 1);
    const savedResults = faculty === "Informatics" ? A.state.results : [];
    const results = courses.map((course, index) => {
      const saved = savedResults.find(result => result.course === course.name);
      return saved || { course: course.name, grade: ["B", "A", "B", "C"][index % 4], credits: course.credits, status: "Passed" };
    });
    const passed = results.filter(x => x.status === "Passed");
    const credits = passed.reduce((n, x) => n + x.credits, 0);
    const creditTests = learning && learning.creditTests || [];
    return `${A.heading("Credits & results", "Review your credit-test results, grades and earned credits.")}
    <div class="panel">
      ${A.panelHead("My Semester 2 credit test results", "Each test is scored out of 10. You pass with at least 16/30 after all three test scores are recorded.",
        `<button id="refreshCreditTests" class="outline" type="button"${learningLoading ? " disabled" : ""}>Refresh</button>`)}
      ${learningError ? A.errorPanel(learningError) : ""}
      ${!learning && !learningError ? A.loadingPanel() : ""}
      ${learning && !learningError ? `<div class="table-wrap"><table>
        <thead><tr><th>Course</th><th>Credit Test 1</th><th>Credit Test 2</th><th>Credit Test 3</th><th>Total</th><th>Result</th></tr></thead>
        <tbody>${creditTests.map(result => `<tr><td>${esc(result.courseCode)} · ${esc(result.courseName)}</td>
          ${result.testScores.map(score => `<td>${score === null ? "—" : `${score} / 10`}</td>`).join("")}
          <td>${result.totalScore === null ? "— / 30" : `${result.totalScore} / 30`}</td>
          <td>${result.result === "PENDING" ? `Pending (${result.completedTests}/3)` : result.result}</td></tr>`).join("")
          || '<tr><td colspan="6" class="muted">No Semester 2 credit tests are available.</td></tr>'}</tbody>
      </table></div>` : ""}
    </div>
    <div class="notice warning"><strong>Semester 1 result</strong> · ${esc(faculty)} · Academic year 2026/2027. These are sample results for the selected faculty.</div>
    <div class="stats">
      ${A.stat("★", credits, "Earned ECTS")}
      ${A.stat("✓", passed.length, "Passed courses")}
      ${A.stat("▤", results.length, "Semester 1 results")}
      ${A.stat("◷", "2026/27", "Academic year")}
    </div>
    <div class="panel">
      ${A.panelHead("First-semester results", "Course grades and credits for your selected faculty.")}
      <div class="table-wrap"><table>
        <thead><tr><th>Course</th><th>Grade</th><th>Credits</th><th>Result</th></tr></thead>
        <tbody>${results.map(x => `<tr><td><strong>${esc(x.course)}</strong></td><td><span class="badge blue">${esc(x.grade)}</span></td><td>${x.credits} ECTS</td><td><span class="badge green">${esc(x.status)}</span></td></tr>`).join("")}</tbody>
      </table></div>
    </div>`;
  }

  function staffPage() {
    const isLecturer = A.user.role === "Lecturer" || A.user.role === "Faculty Member";
    const courses = isLecturer
      ? A.state.courses.filter(c => c.faculty === A.user.faculty)
      : A.state.courses;
    const facultyCount = new Set(A.state.courses.map(c => c.faculty)).size;
    const credits = courses.reduce((total, course) => total + course.credits, 0);
    const summary = isLecturer
      ? `${A.user.faculty} course catalogue and teaching reference. Student grades remain private to student accounts.`
      : `Academic credit catalogue across ${facultyCount} faculties. Student grades remain private to student accounts.`;
    return `${A.heading("Credits & results", summary)}
    <div class="stats">
      ${A.stat("▤", courses.length, isLecturer ? "Faculty courses" : "Courses in catalogue")}
      ${A.stat("★", credits, "ECTS on offer")}
      ${A.stat("▦", isLecturer ? A.user.faculty : facultyCount, isLecturer ? "Faculty" : "Faculties")}
      ${A.stat("◷", "Semesters 1–4", "Course coverage")}
    </div>
    <div class="panel">
      ${A.panelHead(isLecturer ? "Faculty course credits" : "Faculty credit catalogue", "ECTS values are course credits, not individual student results.")}
      <div class="table-wrap"><table>
        <thead><tr><th>Course</th><th>Faculty</th><th>Semester</th><th>Lecturer</th><th>Credits</th></tr></thead>
        <tbody>${courses.map(c => `<tr><td><strong>${esc(c.name)}</strong><br><span class="muted">${esc(c.code)}</span></td><td>${esc(c.faculty)}</td><td>Semester ${c.semester}</td><td>${esc(c.lecturer)}</td><td>${c.credits} ECTS</td></tr>`).join("")}</tbody>
      </table></div>
    </div>`;
  }

  A.start({
    page: "credits",
    render: () => A.user.role === "Student" ? studentPage() : staffPage(),
    wire(content) {
      if (A.user.role !== "Student") return;
      content.addEventListener("click", e => {
        if (e.target.closest("#refreshCreditTests") || e.target.closest("[data-retry]")) loadCreditTests();
      });
      loadCreditTests();
      const refreshWhenVisible = () => {
        if (document.visibilityState === "visible") loadCreditTests();
      };
      window.addEventListener("focus", refreshWhenVisible);
      document.addEventListener("visibilitychange", refreshWhenVisible);
      window.setInterval(refreshWhenVisible, 30000);
    }
  });

  async function loadCreditTests() {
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
