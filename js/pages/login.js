/* Login page: checks the login ID or e-mail and password against the Flask/PostgreSQL backend */
(function () {
  const A = Shikshana, { $ } = A;
  if (A.user) { location.replace("dashboard.html"); return; }

  const role = $("#role"), faculty = $("#faculty");
  function updateFacultyOptions() {
    const adminSelected = role.value === "ADMINISTRATIVE_STAFF";
    [...faculty.options].forEach(option => {
      const valid = adminSelected ? option.value === "Administration" : option.value !== "Administration";
      option.hidden = !valid;
      option.disabled = !valid;
    });
    if (adminSelected) faculty.value = "Administration";
    else if (faculty.value === "Administration") faculty.value = "Informatics";
  }
  role.addEventListener("change", updateFacultyOptions);
  updateFacultyOptions();

  $("#loginForm").addEventListener("submit", async e => {
    e.preventDefault();
    const btn = $("#loginBtn"), err = $("#loginError");
    err.classList.add("hidden");
    btn.disabled = true;
    try {
      await A.api.login($("#loginId").value, $("#password").value, $("#role").value, $("#faculty").value);
      location.href = A.user.mustChangePassword ? "profile.html" : "dashboard.html";
    } catch (ex) {
      err.textContent = ex.message;
      err.classList.remove("hidden");
      btn.disabled = false;
    }
  });

  $("#forgotPasswordBtn").addEventListener("click", () => {
    const modal = A.openModal(`
      <h2>Reset student password</h2>
      <p>Verify your student account with your e-mail and university ID.</p>
      <form id="forgotPasswordForm">
        <div class="field"><label for="forgotEmail">E-mail address</label><input id="forgotEmail" type="email" autocomplete="username" required></div>
        <div class="field"><label for="forgotUniversityId">University ID</label><input id="forgotUniversityId" autocomplete="off" required></div>
        <p>Use exactly 8 letters and numbers, including at least one of each.</p>
        <div class="field"><label for="forgotNewPassword">New password</label><input id="forgotNewPassword" type="password" minlength="8" maxlength="8" pattern="(?=.*[A-Za-z])(?=.*[0-9])[A-Za-z0-9]{8}" title="Enter exactly 8 letters and numbers, including at least one of each." autocomplete="new-password" required></div>
        <div class="field"><label for="forgotConfirmPassword">Confirm new password</label><input id="forgotConfirmPassword" type="password" minlength="8" maxlength="8" pattern="(?=.*[A-Za-z])(?=.*[0-9])[A-Za-z0-9]{8}" title="Enter exactly 8 letters and numbers, including at least one of each." autocomplete="new-password" required></div>
        <p id="forgotError" class="form-error hidden" role="alert"></p>
        <div class="modal-actions"><button class="outline" type="button" data-close>Cancel</button><button class="primary" type="submit">Reset password</button></div>
      </form>
    `);
    const form = $("#forgotPasswordForm", modal);
    form.addEventListener("submit", async e => {
      e.preventDefault();
      const err = $("#forgotError", modal);
      err.classList.add("hidden");
      const newPassword = $("#forgotNewPassword", modal).value;
      const confirmPassword = $("#forgotConfirmPassword", modal).value;
      if (newPassword !== confirmPassword) {
        err.textContent = "New password and confirmation do not match.";
        err.classList.remove("hidden");
        return;
      }
      const submit = form.querySelector('[type="submit"]');
      submit.disabled = true;
      try {
        await A.api.forgotPassword(
          $("#forgotEmail", modal).value,
          $("#forgotUniversityId", modal).value,
          newPassword,
          confirmPassword
        );
        A.closeModal();
        A.toast("Password reset successfully. You can now sign in.");
      } catch (ex) {
        err.textContent = ex.message;
        err.classList.remove("hidden");
        submit.disabled = false;
      }
    });
  });
})();
