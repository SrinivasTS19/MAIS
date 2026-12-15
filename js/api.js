/* SHIKSHANA API client — talks to the Flask backend (PostgreSQL). Loaded after core.js on every page.
   The pages must use the app's origin so the login cookie and API share one address. */
(function () {
  "use strict";
  const A = Shikshana;

  class ApiError extends Error {
    constructor(message, status) { super(message); this.status = status; }
  }

  const ROLE_LABELS = { STUDENT: "Student", LECTURER: "Lecturer", ADMINISTRATIVE_STAFF: "Administrative Staff", FACULTY_MEMBER: "Faculty Member" };

  async function request(method, url, body) {
    if (location.protocol === "file:") {
      throw new ApiError("Open the site through the app server instead of double-clicking the file.", 0);
    }
    let res;
    try {
      res = await fetch(url, {
        method, credentials: "same-origin",
        headers: Object.assign({ "X-Requested-With": "shikshana" }, body ? { "Content-Type": "application/json" } : {}),
        body: body ? JSON.stringify(body) : undefined
      });
    } catch (e) {
      throw new ApiError("Cannot reach the server. Check that the Flask server is running.", 0);
    }
    let data = null;
    try { data = await res.json(); } catch (e) { /* non-JSON body */ }
    if (res.status === 403 && data && data.error === "You must change your password before continuing.") {
      if (A.user) A.setUser(Object.assign({}, A.user, { mustChangePassword: true }));
      location.replace("profile.html");
      throw new ApiError(data.error, 403);
    }
    if (res.status === 401 && url !== "/api/auth/login") {            // session expired or signed out elsewhere
      A.clearSession(); A.user = null; location.replace("login.html");
      throw new ApiError("Please sign in again.", 401);
    }
    if (!res.ok) throw new ApiError((data && data.error) || `Request failed (${res.status}).`, res.status);
    return data;
  }

  // ISO timestamp from the server → local date/time strings used by the pages
  const pad = n => String(n).padStart(2, "0");
  const localDate = iso => { const d = new Date(iso); return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`; };
  const localTime = iso => { const d = new Date(iso); return `${pad(d.getHours())}:${pad(d.getMinutes())}`; };

  function toExam(x) {
    const status = x.status === "CANCELLED" ? "Cancelled" : x.status === "COMPLETED" ? "Completed" : x.placesRemaining <= 0 ? "Full" : "Open";
    return {
      dbId: x.id, id: x.examCode, code: x.courseCode, name: x.name, room: x.room, capacity: x.capacity,
      registered: x.registered, placesRemaining: x.placesRemaining, status,
      dateTime: x.dateTime, date: localDate(x.dateTime), time: localTime(x.dateTime),
      deadlineAt: x.registrationDeadline, deadline: localDate(x.registrationDeadline),
      cancelDeadline: localDate(x.cancellationDeadline),
      canRegister: x.canRegister, registeredByMe: x.registeredByMe
    };
  }

  function toRegistration(x) {
    return {
      registrationId: x.registrationId, status: x.status === "ACTIVE" ? "Active" : "Cancelled", examDbId: x.examId,
      examId: x.examCode, code: x.courseCode, name: x.name, room: x.room, dateTime: x.dateTime,
      date: localDate(x.dateTime), time: localTime(x.dateTime), canCancel: x.canCancel
    };
  }

  const post = (url, body) => request("POST", url, body || undefined);
  const put = (url, body) => request("PUT", url, body);

  A.api = {
    ApiError,
    async login(loginId, password, role, faculty) {
      const d = await post("/api/auth/login", { loginId, password, role, faculty });
      const u = d.user;
      A.setUser({
        userId: u.userId, id: u.universityId, name: u.name, email: u.email,
        role: ROLE_LABELS[u.role] || u.role, faculty: u.faculty,
        mustChangePassword: u.mustChangePassword === true
      });
    },
    logout: () => post("/api/auth/logout"),
    forgotPassword: (email, universityId, newPassword, confirmPassword) =>
      post("/api/auth/forgot-password", { email, universityId, newPassword, confirmPassword }),
    changePassword: (currentPassword, newPassword, confirmPassword) =>
      post("/api/auth/change-password", { currentPassword, newPassword, confirmPassword }),
    exams: async () => (await request("GET", "/api/exams")).exams.map(toExam),
    myRegistrations: async () => (await request("GET", "/api/registrations/mine")).registrations.map(toRegistration),
    register: examDbId => post("/api/registrations", { examId: examDbId }),
    cancelRegistration: examDbId => post(`/api/registrations/${examDbId}/cancel`),
    users: async () => (await request("GET", "/api/users")).users,
    attendance: async () => request("GET", "/api/attendance"),
    studentLearning: async () => request("GET", "/api/learning"),
    adminAttendance: async () => request("GET", "/api/admin/attendance"),
    createAdminAccount: data => post("/api/admin/accounts", data),
    updateAdminAccount: (userId, data) => put(`/api/admin/accounts/${userId}`, data),
    resetAdminAccountPassword: userId => post(`/api/admin/accounts/${userId}/reset-password`, {}),
    deactivateAdminAccount: userId => request("DELETE", `/api/admin/accounts/${userId}`),
    lecturerAccounts: async () => request("GET", "/api/admin/lecturers"),
    provisionLecturers: () => post("/api/admin/lecturers/provision", {}),
    lecturerCourses: async () => (await request("GET", "/api/teaching/courses")).courses,
    lecturerCourse: async code => request("GET", `/api/teaching/courses/${encodeURIComponent(code)}`),
    saveInternalMark: (code, data) => post(`/api/teaching/courses/${encodeURIComponent(code)}/marks`, data),
    saveClassAttendance: (code, data) => post(`/api/teaching/courses/${encodeURIComponent(code)}/attendance`, data),
    createAssignment: (code, data) => post(`/api/teaching/courses/${encodeURIComponent(code)}/assignments`, data),
    createAnnouncement: (code, data) => post(`/api/teaching/courses/${encodeURIComponent(code)}/announcements`, data),
    saveStudentAttendance: data => post("/api/admin/attendance/student", data),
    saveLecturerWorkAttendance: data => post("/api/admin/attendance/lecturer-workday", data),
    saveLecturerClassAttendance: data => post("/api/admin/attendance/lecturer-class", data),
    timetable: async () => (await request("GET", "/api/timetable")).classes,
    createTimetableClass: async data => (await post("/api/timetable", data)).classItem,
    deleteTimetableClass: classId => request("DELETE", `/api/timetable/${classId}`),
    // form: { name, courseCode, room, capacity, date, time, deadline, cancelDeadline? } with dates as YYYY-MM-DD in local time
    createExam(f) {
      const endOfDay = d => new Date(d + "T23:59:00").toISOString();
      return post("/api/exams", {
        name: f.name, courseCode: f.courseCode, room: f.room, capacity: f.capacity,
        dateTime: new Date(f.date + "T" + f.time).toISOString(),
        registrationDeadline: endOfDay(f.deadline),
        cancellationDeadline: f.cancelDeadline ? endOfDay(f.cancelDeadline) : undefined
      });
    },
    cancelExam: examDbId => post(`/api/exams/${examDbId}/cancel`),
    reopenExam: examDbId => post(`/api/exams/${examDbId}/reopen`)
  };

  // Shared loading / error blocks for pages that fetch data
  A.loadingPanel = () => '<div class="panel empty-state" role="status"><h3>Loading…</h3></div>';
  A.errorPanel = msg => `<div class="panel empty-state" role="alert"><div class="empty-icon">!</div><h3>Couldn't load data</h3><p>${A.esc(msg)}</p><button class="primary" data-retry>Try again</button></div>`;
})();
