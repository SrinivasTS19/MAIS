/* Administration page (staff roles): exam sessions and user list, stored in PostgreSQL via the API.
   The server checks the role on every request; hiding this page from students is only for convenience. */
(function () {
  const A = Shikshana, { $, esc, prettyDate } = A;
  let exams = null, users = null, attendanceData = null, timetableClasses = null, lecturerData = null, error = null;
  let userFacultyFilter = "All", userSearch = "";
  let createdCredential = null, createdLecturerCredentials = null, resetCredential = null;
  let editingAccountId = null;
  const ROLE_NAMES = { STUDENT: "Student", LECTURER: "Lecturer", ADMINISTRATIVE_STAFF: "Administrative Staff", FACULTY_MEMBER: "Faculty Member" };

  function page() {
    if (!A.isStaff()) {
      return `${A.heading("Administration", "Access restricted.")}<div class="notice warning">This area is intended for university staff.</div>`;
    }
    const head = A.heading("Administration", "Manage exam sessions, accounts, and student and lecturer attendance.", '<button class="primary" data-action="new-exam">+ Add exam</button>');
    if (error) return head + A.errorPanel(error);
    if (!exams || !users) return head + A.loadingPanel();
    const isLecturer = A.user.role === "Lecturer";
    const studentUsers = users.filter(p => p.role === "STUDENT");
    const directoryFaculties = isLecturer ? [A.user.faculty] : ["Informatics", "Mechanics", "Economics", "Electrical"];
    const facultyCounts = directoryFaculties.map(faculty => ({
      faculty,
      count: studentUsers.filter(p => p.faculty === faculty).length
    }));
    const visibleUsers = users.filter(p => {
      const facultyMatches = isLecturer || userFacultyFilter === "All" || p.faculty === userFacultyFilter;
      const haystack = `${p.name} ${p.email} ${p.universityId} ${p.faculty} ${ROLE_NAMES[p.role] || p.role}`.toLowerCase();
      return facultyMatches && (!userSearch || haystack.includes(userSearch.toLowerCase()));
    });
    const management = A.user.role === "Administrative Staff"
      ? managementPanels(users, attendanceData, timetableClasses, lecturerData)
      : "";
    return `${head}
    <div class="panel">
      ${A.panelHead("Examination sessions", "Staff can add, cancel and reopen exam sessions.")}
      <div class="table-wrap"><table>
        <thead><tr><th>Exam</th><th>Date</th><th>Seats taken</th><th>Status</th><th>Action</th></tr></thead>
        <tbody>${exams.map(e => `<tr>
          <td><strong>${esc(e.name)}</strong><br><span class="muted">${esc(e.code)} · ${esc(e.id)}</span></td>
          <td>${prettyDate(e.date)}</td><td>${e.registered}/${e.capacity}</td><td>${A.examBadge(e)}</td>
          <td>${e.status === "Cancelled" ? `<button class="outline" data-reopen="${e.dbId}">Reopen</button>`
            : e.status === "Completed" || new Date(e.dateTime) <= new Date() ? '<span class="muted">—</span>'
            : `<button class="outline" data-cancel-exam="${e.dbId}">Cancel exam</button>`}</td>
        </tr>`).join("")}</tbody>
      </table></div>
    </div>
    <div class="panel">
      ${A.panelHead("Student faculty directory", isLecturer
        ? `Students in your ${esc(A.user.faculty)} faculty.`
        : "Use this directory to identify each student's assigned faculty.")}
      <div class="stats">
        ${facultyCounts.map(({ faculty, count }) =>
          `<div class="stat-card"><div class="stat-label">${esc(faculty)}</div><strong style="font-size:24px">${count} students</strong></div>`
        ).join("")}
      </div>
      <div class="toolbar tight">
        <input id="userSearch" type="search" placeholder="Search name, email or university ID" value="${esc(userSearch)}" aria-label="Search portal users">
        ${isLecturer ? `<span class="muted">Faculty: ${esc(A.user.faculty)}</span>` : `
          <select id="userFacultyFilter" aria-label="Filter users by faculty">
            ${["All", "Informatics", "Mechanics", "Economics", "Electrical", "Administration"].map(faculty =>
              `<option value="${faculty}"${userFacultyFilter === faculty ? " selected" : ""}>${faculty === "All" ? "All faculties / departments" : esc(faculty)}</option>`
            ).join("")}
          </select>`}
      </div>
      <div class="table-wrap"><table>
        <thead><tr><th>Name</th><th>Role</th><th>Faculty / department</th><th>University ID</th><th>Status</th></tr></thead>
        <tbody>${visibleUsers.map(p => `<tr><td><strong>${esc(p.name)}</strong><br><span class="muted">${esc(p.email)}</span></td><td>${esc(ROLE_NAMES[p.role] || p.role)}</td><td><span class="badge ${p.faculty === "Administration" ? "orange" : "blue"}">${esc(p.faculty)}</span></td><td><strong>${esc(p.universityId)}</strong></td><td><span class="badge ${p.status === "ACTIVE" ? "green" : "orange"}">${esc(p.status.charAt(0) + p.status.slice(1).toLowerCase())}</span></td></tr>`).join("")}</tbody>
      </table></div>
      ${visibleUsers.length ? "" : '<div class="empty-state"><h3>No matching users</h3><p>Change the faculty or search text.</p></div>'}
    </div>${management}`;
  }

  function managementPanels(userList, attendance, classes, courseLecturers) {
    if (!attendance || !classes || !courseLecturers) return '<div class="panel empty-state"><h3>Loading account and attendance management…</h3></div>';
    const students = userList.filter(u => u.role === "STUDENT" && u.status === "ACTIVE");
    const lecturers = userList.filter(u => u.role === "LECTURER" && u.status === "ACTIVE");
    const courses = A.state.courses;
    const studentOptions = students.map(u => `<option value="${u.userId}">${esc(u.name)} · ${esc(u.universityId)} · ${esc(u.faculty)}</option>`).join("");
    const lecturerOptions = lecturers.map(u => `<option value="${u.userId}">${esc(u.name)} · ${esc(u.faculty)}</option>`).join("");
    const courseOptions = courses.map(c => `<option value="${esc(c.code)}">${esc(c.code)} · ${esc(c.name)} · Semester ${c.semester} · ${esc(c.faculty)}</option>`).join("");
    const classOptions = classes.map(c => `<option value="${c.id}">${esc(c.code)} · ${esc(c.courseName)} · ${esc(c.faculty)} · ${A.DAYS[c.day]} ${A.SLOTS[c.slot]}</option>`).join("");
    const today = new Date();
    const todayValue = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, "0")}-${String(today.getDate()).padStart(2, "0")}`;
    const currentYear = today.getFullYear();
    const credential = createdCredential
      ? `<div class="notice warning"><strong>Copy this role's default password now; it will not be shown again.</strong><br>
          University ID: <code>${esc(createdCredential.user.universityId)}</code><br>
          Default password: <code>${esc(createdCredential.temporaryPassword)}</code><br>
          The user must change it at first sign-in.</div>`
      : "";
    const resetCredentialNotice = resetCredential
      ? `<div class="notice warning"><strong>Copy this role's default password and give it to the account holder securely; it will not be shown again.</strong><br>
          Account: ${esc(resetCredential.user.name)} · ${esc(resetCredential.user.email)}<br>
          University ID: <code>${esc(resetCredential.user.universityId)}</code><br>
          Default password: <code>${esc(resetCredential.temporaryPassword)}</code><br>
          The user must change it at next sign-in.</div>`
      : "";
    const lecturerCredentialNotice = createdLecturerCredentials
      ? `<div class="notice warning"><strong>Copy these lecturer login IDs and the shared default password now; credentials are shown only once.</strong><br>
          Shared default password: <code>${esc(createdLecturerCredentials.temporaryPassword)}</code><br>
          Each lecturer should sign in and change it in My profile.
          <div class="table-wrap" style="margin-top:12px"><table>
            <thead><tr><th>Lecturer</th><th>Faculty</th><th>Login ID</th><th>E-mail</th><th>Semester 2 course</th></tr></thead>
            <tbody>${createdLecturerCredentials.accounts.map(lecturer => `<tr>
              <td>${esc(lecturer.name)}</td><td>${esc(lecturer.faculty)}</td>
              <td><code>${esc(lecturer.universityId)}</code></td><td>${esc(lecturer.email)}</td>
              <td>${lecturer.courses.filter(c => c.semester === 2).map(c => `${esc(c.courseCode)} · ${esc(c.courseName)}`).join("<br>") || "No Semester 2 course"}</td>
            </tr>`).join("")}</tbody>
          </table></div></div>`
      : "";
    const lecturerRows = courseLecturers.lecturers.map(lecturer => `<tr>
      <td>${esc(lecturer.name)}</td><td>${esc(lecturer.faculty)}</td>
      <td>${lecturer.universityId ? `<code>${esc(lecturer.universityId)}</code><br><span class="muted">${esc(lecturer.email)}</span>` : '<span class="badge orange">Account not created</span>'}</td>
      <td>${lecturer.courses.map(c => `<span class="badge blue">${esc(c.courseCode)} · S${c.semester}</span>`).join(" ")}</td>
    </tr>`).join("");
    const managedAccounts = userList.filter(user => user.role === "STUDENT" || user.role === "LECTURER");
    const editingAccount = managedAccounts.find(user => user.userId === editingAccountId);
    const editAccountForm = editingAccount
      ? `<form id="editAccountForm" data-user-id="${editingAccount.userId}">
          <p class="muted">Name and e-mail can be changed. University ID, role, faculty and enrollment year remain unchanged to preserve linked academic records.</p>
          <div class="field-grid">
            <div class="field"><label for="editAccountName">Full name</label><input id="editAccountName" name="name" maxlength="120" value="${esc(editingAccount.name)}" required></div>
            <div class="field"><label for="editAccountEmail">E-mail</label><input id="editAccountEmail" name="email" type="email" maxlength="255" value="${esc(editingAccount.email)}" required></div>
          </div>
          <div class="modal-actions"><button class="primary" type="submit">Save changes</button><button class="outline" type="button" data-cancel-account-edit>Cancel</button></div>
        </form>`
      : "";
    const accountRows = managedAccounts.map(user => `<tr>
      <td><strong>${esc(user.name)}</strong><br><span class="muted">${esc(user.email)}</span></td>
      <td>${esc(ROLE_NAMES[user.role])}</td><td>${esc(user.faculty)}</td>
      <td><code>${esc(user.universityId)}</code></td>
      <td><span class="badge ${user.status === "ACTIVE" ? "green" : "orange"}">${esc(user.status.charAt(0) + user.status.slice(1).toLowerCase())}</span>
        ${user.mustChangePassword ? '<br><span class="badge orange">Password change required</span>' : ""}</td>
      <td><button class="outline" data-edit-account="${user.userId}">Edit</button>
        ${user.status === "ACTIVE" ? `<button class="outline" data-reset-password="${user.userId}">Reset password</button><button class="outline" data-deactivate-account="${user.userId}">Deactivate</button>` : ""}</td>
    </tr>`).join("");
    return `
    <div class="panel">
      ${A.panelHead("Manage student and lecturer accounts", "Edit details, reset passwords or deactivate accounts. Password resets use the role default and must be changed at next sign-in.")}
      ${resetCredentialNotice}
      ${editAccountForm}
      <div class="table-wrap"><table>
        <thead><tr><th>Name / e-mail</th><th>Role</th><th>Faculty</th><th>University ID</th><th>Status</th><th>Actions</th></tr></thead>
        <tbody>${accountRows || '<tr><td colspan="6" class="muted">No student or lecturer accounts.</td></tr>'}</tbody>
      </table></div>
    </div>
    <div class="panel">
      ${A.panelHead("Course lecturer accounts", "Create a separate sign-in for every instructor listed in the course catalogue. All start with the shared lecturer default password and must change it at first sign-in.")}
      ${courseLecturers.provisioned
        ? `${lecturerCredentialNotice || '<div class="notice success">Lecturer accounts are provisioned. The shared default password was shown only once.</div>'}`
        : `<button class="primary" data-action="provision-lecturers">Create ${courseLecturers.lecturers.length} lecturer accounts</button>`}
      <div class="table-wrap" style="margin-top:16px"><table>
        <thead><tr><th>Lecturer</th><th>Faculty</th><th>Login account</th><th>Assigned courses</th></tr></thead>
        <tbody>${lecturerRows}</tbody>
      </table></div>
    </div>
    <div class="panel">
      ${A.panelHead("Create student or lecturer account", "The account starts with the role default password. Give it to the person securely; they must change it at first sign-in.")}
      ${credential}
      <form id="createAccountForm">
        <div class="field-grid">
          <div class="field"><label for="accountName">Full name</label><input id="accountName" name="name" maxlength="120" required></div>
          <div class="field"><label for="accountEmail">E-mail</label><input id="accountEmail" name="email" type="email" maxlength="255" required></div>
          <div class="field"><label for="accountRole">Account type</label><select id="accountRole" name="role"><option value="STUDENT">Student</option><option value="LECTURER">Lecturer</option></select></div>
          <div class="field"><label for="accountFaculty">Faculty</label><select id="accountFaculty" name="faculty">${["Informatics", "Mechanics", "Economics", "Electrical"].map(f => `<option>${f}</option>`).join("")}</select></div>
          <div class="field" id="studentEnrollmentYear"><label for="accountEnrollmentYear">Enrollment year</label><input id="accountEnrollmentYear" name="enrollmentYear" type="number" min="2000" max="2099" step="1" value="${currentYear}" required></div>
        </div>
        <button class="primary" type="submit">Create account</button>
      </form>
    </div>
    <div class="panel">
      ${A.panelHead("Student course attendance", "Record or update attended and scheduled class totals for a student and course.")}
      <form id="studentAttendanceForm">
        <div class="field-grid">
          <div class="field"><label for="attendanceStudent">Student</label><select id="attendanceStudent" name="studentId" required>${studentOptions}</select></div>
          <div class="field"><label for="attendanceCourse">Course</label><select id="attendanceCourse" name="courseCode" required>${courseOptions}</select></div>
          <div class="field"><label for="attendanceTerm">Academic term</label><select id="attendanceTerm" name="term">${[1, 2, 3, 4].map(s => `<option value="2026/2027 Semester ${s}"${s === 2 ? " selected" : ""}>2026/2027 Semester ${s}</option>`).join("")}</select></div>
          <div class="field-grid">
            <div class="field"><label for="classesAttended">Classes attended</label><input id="classesAttended" name="attended" type="number" min="0" required value="0"></div>
            <div class="field"><label for="classesTotal">Classes scheduled</label><input id="classesTotal" name="total" type="number" min="1" required value="1"></div>
          </div>
        </div>
        <button class="primary" type="submit">Save student attendance</button>
      </form>
      <div class="table-wrap" style="margin-top:16px"><table>
        <thead><tr><th>Student</th><th>Faculty</th><th>Course</th><th>Term</th><th>Attendance</th></tr></thead>
        <tbody>${attendance.studentAttendance.slice(0, 100).map(r => `<tr><td>${esc(r.studentName)}<br><span class="muted">${esc(r.universityId || r.email)}</span></td><td>${esc(r.faculty)}</td><td>${esc(r.courseCode)} · ${esc(r.courseName)}</td><td>${esc(r.term)}</td><td>${r.attended}/${r.total} (${Math.round(r.attended / r.total * 100)}%)</td></tr>`).join("") || '<tr><td colspan="5" class="muted">No student attendance recorded.</td></tr>'}</tbody>
      </table></div>
    </div>
    <div class="panel">
      ${A.panelHead("Lecturer workday attendance", "Record a lecturer as present, absent or on leave for a workday.")}
      <form id="lecturerWorkAttendanceForm">
        <div class="field-grid">
          <div class="field"><label for="workLecturer">Lecturer</label><select id="workLecturer" name="lecturerId" required>${lecturerOptions}</select></div>
          <div class="field"><label for="workDate">Work date</label><input id="workDate" name="date" type="date" value="${todayValue}" required></div>
          <div class="field"><label for="workStatus">Status</label><select id="workStatus" name="status"><option value="PRESENT">Present</option><option value="ABSENT">Absent</option><option value="LEAVE">Leave</option></select></div>
          <div class="field"><label for="workNotes">Notes</label><input id="workNotes" name="notes" maxlength="500"></div>
        </div>
        <button class="primary" type="submit">Save workday attendance</button>
      </form>
      <div class="table-wrap" style="margin-top:16px"><table>
        <thead><tr><th>Lecturer</th><th>Faculty</th><th>Date</th><th>Status</th><th>Notes</th></tr></thead>
        <tbody>${attendance.workAttendance.map(r => `<tr><td>${esc(r.lecturerName)}<br><span class="muted">${esc(r.email)}</span></td><td>${esc(r.faculty)}</td><td>${esc(r.date)}</td><td>${esc(r.status)}</td><td>${esc(r.notes)}</td></tr>`).join("") || '<tr><td colspan="5" class="muted">No lecturer workday attendance recorded.</td></tr>'}</tbody>
      </table></div>
    </div>
    <div class="panel">
      ${A.panelHead("Lecturer class attendance", "Record whether a scheduled class was held, missed or cancelled.")}
      <form id="lecturerClassAttendanceForm">
        <div class="field-grid">
          <div class="field"><label for="classLecturer">Lecturer</label><select id="classLecturer" name="lecturerId" required>${lecturerOptions}</select></div>
          <div class="field"><label for="classSchedule">Scheduled class</label><select id="classSchedule" name="classId" required>${classOptions}</select></div>
          <div class="field"><label for="classDate">Class date</label><input id="classDate" name="date" type="date" value="${todayValue}" required></div>
          <div class="field"><label for="classStatus">Status</label><select id="classStatus" name="status"><option value="PRESENT">Present / held</option><option value="ABSENT">Absent / not held</option><option value="CANCELLED">Cancelled</option></select></div>
        </div>
        <button class="primary" type="submit">Save class attendance</button>
      </form>
      <div class="table-wrap" style="margin-top:16px"><table>
        <thead><tr><th>Lecturer</th><th>Faculty</th><th>Class</th><th>Date</th><th>Status</th></tr></thead>
        <tbody>${attendance.classAttendance.map(r => `<tr><td>${esc(r.lecturerName)}</td><td>${esc(r.faculty)}</td><td>${esc(r.courseCode)} · ${esc(r.courseName)}</td><td>${esc(r.date)}</td><td>${esc(r.status)}</td></tr>`).join("") || '<tr><td colspan="5" class="muted">No lecturer class attendance recorded.</td></tr>'}</tbody>
      </table></div>
    </div>`;
  }

  async function load() {
    exams = users = null; attendanceData = timetableClasses = lecturerData = null; error = null; A.render();
    try {
      [exams, users] = await Promise.all([A.api.exams(), A.api.users()]);
      if (A.user.role === "Administrative Staff") {
        [attendanceData, timetableClasses, lecturerData] = await Promise.all([
          A.api.adminAttendance(), A.api.timetable(), A.api.lecturerAccounts()
        ]);
      }
    } catch (ex) { error = ex.message; }
    A.render();
  }

  function newExamModal() {
    const today = A.todayISO();
    const examCourses = A.state.courses;
    const examCourseOptions = examCourses.map(course =>
      `<option value="${esc(course.code)}">${esc(course.name)} · ${esc(course.code)} · ${esc(course.faculty)} · Semester ${course.semester}</option>`
    ).join("");
    const back = A.openModal(`<h2>Add examination session</h2><p>Students can register until the registration deadline and cancel until the cancellation deadline.</p>
      <form id="newExamForm">
        <div class="field"><label for="fName">Exam name</label><input id="fName" name="name" required maxlength="180" placeholder="e.g. Database Systems"></div>
        <div class="field-grid">
          <div class="field"><label for="fCode">Course subject · faculty · semester</label><select id="fCode" name="code" required>
            <option value="" disabled selected>Select a course</option>${examCourseOptions}
          </select></div>
          <div class="field"><label for="fRoom">Room</label><input id="fRoom" name="room" required maxlength="80" placeholder="B301"></div>
          <div class="field"><label for="fDate">Exam date</label><input id="fDate" name="date" type="date" required min="${today}"></div>
          <div class="field"><label for="fTime">Time</label><input id="fTime" name="time" type="time" required value="09:00"></div>
          <div class="field"><label for="fDead">Registration deadline</label><input id="fDead" name="deadline" type="date" required min="${today}"></div>
          <div class="field"><label for="fCancel">Cancellation deadline <span class="muted">(optional)</span></label><input id="fCancel" name="cancelDeadline" type="date" min="${today}"></div>
          <div class="field"><label for="fCap">Capacity</label><input id="fCap" name="capacity" type="number" min="1" max="1000" required value="25"></div>
        </div>
        <div class="modal-actions"><button type="button" class="outline" data-close>Cancel</button><button class="primary" type="submit" id="saveExam">Save exam</button></div>
      </form>`);
    $("#newExamForm", back).addEventListener("submit", async e => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const date = fd.get("date"), deadline = fd.get("deadline"), cancelDeadline = fd.get("cancelDeadline");
      if (deadline > date || (cancelDeadline && cancelDeadline > date)) return A.toast("Deadlines must be on or before the exam date.");
      $("#saveExam").disabled = true;
      try {
        await A.api.createExam({ name: fd.get("name").trim(), courseCode: fd.get("code").trim(), room: fd.get("room").trim(),
          capacity: Number(fd.get("capacity")), date, time: fd.get("time"), deadline, cancelDeadline });
        A.closeModal(); await load(); A.toast("Examination added.");
      } catch (ex) { $("#saveExam").disabled = false; A.toast(ex.message); }
    });
    $("#fDate", back).addEventListener("change", e => {
      $("#fDead", back).max = e.target.value;
      $("#fCancel", back).max = e.target.value;
    });
  }

  async function change(action, dbId, message) {
    try { await action(dbId); await load(); A.toast(message); } catch (ex) { A.toast(ex.message); load(); }
  }

  A.start({
    page: "administration", render: page,
    wire(c) {
      c.addEventListener("submit", async e => {
        const form = e.target.closest(
          "#createAccountForm, #editAccountForm, #studentAttendanceForm, #lecturerWorkAttendanceForm, #lecturerClassAttendanceForm"
        );
        if (!form) return;
        e.preventDefault();
        const data = Object.fromEntries(new FormData(form).entries());
        const button = form.querySelector('[type="submit"]');
        button.disabled = true;
        try {
          if (form.id === "createAccountForm") {
            if (data.role === "STUDENT") data.enrollmentYear = Number(data.enrollmentYear);
            createdCredential = await A.api.createAdminAccount(data);
            await load();
            A.toast("Account created. Copy its default password from the notice.");
          } else if (form.id === "editAccountForm") {
            await A.api.updateAdminAccount(Number(form.dataset.userId), data);
            editingAccountId = null;
            await load();
            A.toast("Account updated.");
          } else if (form.id === "studentAttendanceForm") {
            data.studentId = Number(data.studentId);
            data.attended = Number(data.attended);
            data.total = Number(data.total);
            await A.api.saveStudentAttendance(data);
            await load();
            A.toast("Student attendance saved.");
          } else if (form.id === "lecturerWorkAttendanceForm") {
            data.lecturerId = Number(data.lecturerId);
            await A.api.saveLecturerWorkAttendance(data);
            await load();
            A.toast("Lecturer workday attendance saved.");
          } else {
            data.lecturerId = Number(data.lecturerId);
            data.classId = Number(data.classId);
            await A.api.saveLecturerClassAttendance(data);
            await load();
            A.toast("Lecturer class attendance saved.");
          }
        } catch (ex) {
          A.toast(ex.message);
          button.disabled = false;
        }
      });
      c.addEventListener("change", e => {
        if (e.target.id !== "accountRole") return;
        const yearField = c.querySelector("#studentEnrollmentYear");
        const yearInput = c.querySelector("#accountEnrollmentYear");
        const isStudent = e.target.value === "STUDENT";
        yearField.classList.toggle("hidden", !isStudent);
        yearInput.required = isStudent;
      });
      c.addEventListener("input", e => {
        if (e.target.id !== "userSearch") return;
        userSearch = e.target.value;
        A.render();
        const search = $("#userSearch");
        if (search) { search.focus(); search.setSelectionRange(search.value.length, search.value.length); }
      });
      c.addEventListener("change", e => {
        if (e.target.id !== "userFacultyFilter") return;
        userFacultyFilter = e.target.value;
        A.render();
      });
      c.addEventListener("click", e => {
        if (e.target.closest("[data-retry]")) return load();
        if (e.target.closest('[data-action="new-exam"]')) return newExamModal();
        const editAccount = e.target.closest("[data-edit-account]");
        if (editAccount) {
          editingAccountId = Number(editAccount.dataset.editAccount);
          A.render();
          return;
        }
        const resetPasswordButton = e.target.closest("[data-reset-password]");
        if (resetPasswordButton) {
          const userId = Number(resetPasswordButton.dataset.resetPassword);
          const account = users.find(user => user.userId === userId);
          if (!account || !window.confirm(`Reset the password for ${account.name} to the role default? They must change it at next sign-in.`)) return;
          resetPasswordButton.disabled = true;
          A.api.resetAdminAccountPassword(userId)
            .then(async credentials => {
              resetCredential = credentials;
              await load();
              A.toast("Password reset to the role default. Copy it now.");
            })
            .catch(ex => { A.toast(ex.message); resetPasswordButton.disabled = false; });
          return;
        }
        if (e.target.closest("[data-cancel-account-edit]")) {
          editingAccountId = null;
          A.render();
          return;
        }
        const deactivateAccount = e.target.closest("[data-deactivate-account]");
        if (deactivateAccount) {
          if (!window.confirm("Deactivate this account? The user will lose access, but their academic records will be preserved.")) return;
          const userId = Number(deactivateAccount.dataset.deactivateAccount);
          deactivateAccount.disabled = true;
          A.api.deactivateAdminAccount(userId)
            .then(async () => {
              if (editingAccountId === userId) editingAccountId = null;
              await load();
              A.toast("Account deactivated.");
            })
            .catch(ex => { A.toast(ex.message); deactivateAccount.disabled = false; });
          return;
        }
        const provisionButton = e.target.closest('[data-action="provision-lecturers"]');
        if (provisionButton) {
          provisionButton.disabled = true;
          A.api.provisionLecturers()
            .then(async credentials => {
              createdLecturerCredentials = credentials;
              await load();
              A.toast("Course lecturer accounts created. Copy the shared default password now.");
            })
            .catch(ex => { A.toast(ex.message); provisionButton.disabled = false; });
          return;
        }
        const cancel = e.target.closest("[data-cancel-exam]"), reopen = e.target.closest("[data-reopen]");
        if (cancel) change(A.api.cancelExam, Number(cancel.dataset.cancelExam), "Exam cancelled.");
        if (reopen) change(A.api.reopenExam, Number(reopen.dataset.reopen), "Exam reopened.");
      });
      if (A.isStaff()) load();
    }
  });
})();
