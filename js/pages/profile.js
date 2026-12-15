/* My profile page */
(function () {
  const A = Shikshana, { esc } = A;

  function page() {
    const u = A.user;
    const faculty = u.faculty || "Informatics";
    const student = u.role === "Student";
    const lecturer = u.role === "Lecturer" || u.role === "Faculty Member";
    const facultyCourses = A.state.courses.filter(c => c.faculty === faculty);
    const info = [
      ["Full name", u.name],
      ["Role", u.role],
      ["University ID", u.id],
      ["Email address", u.email],
      ["Faculty / department", faculty === "Administration" ? "Central Administration" : faculty],
      [student ? "Programme" : lecturer ? "Academic appointment" : "Office", student ? "Masters" : lecturer ? "Teaching and academic services" : "University Administration"],
      ...(student ? [["Current semester", "Semester 2"]] : lecturer ? [["Teaching scope", `${facultyCourses.length} faculty courses`]] : [["Access area", "Examinations, accounts and university services"]]),
      ["Academic year", "2026/2027"],
      ["Account status", "Active"]
    ];
    const workspace = student
      ? "Student services include semester courses, timetable, attendance, examination registration and personal results."
      : lecturer
        ? `Faculty teaching reference for ${faculty}: course catalogue, timetables, examination sessions and academic credit totals.`
        : "Administrative workspace for examination operations, portal accounts and faculty-wide academic services.";
    const passwordPanel = `<div class="panel">
      ${A.panelHead(u.mustChangePassword ? "Set a new password" : "Change password", "Use exactly 8 letters and numbers, including at least one of each.")}
      <form id="changePasswordForm" autocomplete="off">
        <div class="field"><label for="currentPassword">Current password</label><input id="currentPassword" name="currentPassword" type="password" autocomplete="current-password" required></div>
        <div class="field"><label for="newPassword">New password</label><input id="newPassword" name="newPassword" type="password" minlength="8" maxlength="8" pattern="(?=.*[A-Za-z])(?=.*[0-9])[A-Za-z0-9]{8}" title="Enter exactly 8 letters and numbers, including at least one of each." autocomplete="new-password" required></div>
        <div class="field"><label for="confirmPassword">Confirm new password</label><input id="confirmPassword" name="confirmPassword" type="password" minlength="8" maxlength="8" pattern="(?=.*[A-Za-z])(?=.*[0-9])[A-Za-z0-9]{8}" title="Enter exactly 8 letters and numbers, including at least one of each." autocomplete="new-password" required></div>
        <button class="primary" type="submit">Change password</button>
      </form>
    </div>`;
    const resetNotice = u.mustChangePassword
      ? '<div class="notice warning">You are using your account default or a temporary password. Set a new password before continuing to the portal.</div>'
      : "";
    return `${A.heading("My profile", "View your portal identity and account information.")}${resetNotice}
    <div class="profile-card"><div class="profile-avatar">${esc(A.initials(u.name))}</div><div><h2>${esc(u.name)}</h2><p>${esc(u.role)} · ${esc(faculty === "Administration" ? "Central Administration" : faculty)} · ${esc(u.id)}</p><div style="margin-top:10px"><span class="badge green">● Active account</span></div></div></div>
    <div class="panel">
      ${A.panelHead(student ? "Student information" : lecturer ? "Academic staff information" : "Administration profile", "Role-specific portal details for the selected faculty or department.")}
      <div class="profile-info">${info.map(([k, v]) => `<div class="info-item"><span>${k}</span><strong>${esc(v)}</strong></div>`).join("")}</div>
    </div>
    <div class="panel">${A.panelHead("Portal workspace", workspace)}<p class="muted" style="margin:0">Your account is assigned to one faculty or department, and your sign-in role controls the available services.</p></div>
    ${passwordPanel}
    <div class="panel">
      ${A.panelHead("Sample data", "Course progress, results and feedback samples are saved in this browser.")}
      <p class="muted" style="margin:0 0 14px">Reset restores browser sample data. Attendance, timetable, exams, users and registrations are stored in PostgreSQL and are not affected.</p>
      <button class="outline" id="resetData">Reset sample data</button>
    </div>
    <div class="notice warning">Sign-in is checked by the Flask server against PostgreSQL. This is still a coursework prototype: do not use real passwords or personal data.</div>`;
  }

  A.start({
    page: "profile", render: page,
    wire(c) {
      const passwordForm = c.querySelector("#changePasswordForm");
      if (passwordForm) {
        passwordForm.addEventListener("submit", async e => {
          e.preventDefault();
          const currentPassword = c.querySelector("#currentPassword").value;
          const newPassword = c.querySelector("#newPassword").value;
          const confirmPassword = c.querySelector("#confirmPassword").value;
          if (newPassword !== confirmPassword) {
            A.toast("New password and confirmation do not match.");
            return;
          }
          const submit = passwordForm.querySelector('[type="submit"]');
          submit.disabled = true;
          try {
            const wasRequired = A.user.mustChangePassword;
            await A.api.changePassword(currentPassword, newPassword, confirmPassword);
            if (wasRequired) A.setUser(Object.assign({}, A.user, { mustChangePassword: false }));
            passwordForm.reset();
            A.toast(wasRequired ? "Temporary password changed. You can now use the portal." : "Password changed successfully.");
          } catch (ex) {
            A.toast(ex.message);
          } finally {
            submit.disabled = false;
          }
        });
      }
      c.addEventListener("click", e => {
        if (!e.target.closest("#resetData")) return;
        A.showModal("Reset sample data?", "This restores course progress, results and feedback samples stored in this browser. Attendance, timetable and other database records are not affected.", "Reset data", () => {
          A.resetState();
          A.closeModal();
          A.render();
          A.toast("Sample data restored.");
        });
      });
    }
  });
})();
