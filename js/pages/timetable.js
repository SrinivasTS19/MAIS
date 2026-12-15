/* Timetable page (new): weekly grid, today's classes, staff can add/remove classes */
(function () {
  const A = Shikshana, { $, esc } = A;
  const TYPES = ["Lecture", "Seminar", "Lab"];
  let facultyFilter = "All";
  let courseFilter = "All";
  let dayFilter = "All";
  let classes = null, loadError = null;

  const isAdmin = () => A.user.role === "Administrative Staff";
  const facultyCourses = () => isAdmin()
    ? A.state.courses
    : A.state.courses.filter(c => c.faculty === A.user.faculty);
  const availableCourses = () => facultyCourses().filter(c => !isAdmin() || facultyFilter === "All" || c.faculty === facultyFilter);
  const courseKey = (faculty, code) => `${faculty}::${code}`;
  const facultyTimetable = () => classes || [];
  const filteredTimetable = () => facultyTimetable().filter(t =>
    (facultyFilter === "All" || t.faculty === facultyFilter) &&
    (courseFilter === "All" || courseKey(t.faculty, t.code) === courseFilter)
  );
  const courseName = item => item.courseName || (A.courseByCode(item.code) || {}).name || item.code;
  const lecturer = item => item.lecturer || (A.courseByCode(item.code) || {}).lecturer || "";

  function classCard(t) {
    const remove = A.isStaff() ? `<button class="tt-remove" data-remove-class="${esc(t.id)}" aria-label="Remove ${esc(t.code)} ${esc(t.type)}">×</button>` : "";
    return `<div class="tt-class ${esc(t.type.toLowerCase())}" title="${esc(courseName(t))} — ${esc(lecturer(t))}">
      <strong>${esc(t.code)}</strong><span>${t.semester ? `Semester ${esc(t.semester)} · ` : ""}${esc(t.type)} · ${esc(t.room)}</span>${remove}</div>`;
  }

  function grid() {
    const list = filteredTimetable();
    const today = A.todayIndex();
    const days = A.DAYS.map((day, index) => ({ day, index }))
      .filter(({ index }) => dayFilter === "All" || dayFilter === index);
    const head = days.map(({ day, index }) => `<th class="${index === today ? "today" : ""}">${day}${index === today ? "<small>Today</small>" : ""}</th>`).join("");
    const body = A.SLOTS.map((s, si) =>
      `<tr><th class="tt-slot" scope="row">${s}</th>${days.map(({ index }) =>
        `<td class="${index === today ? "today" : ""}">${list.filter(t => t.day === index && t.slot === si).map(classCard).join("")}</td>`).join("")}</tr>`).join("");
    return `<div class="table-wrap"><table class="tt"><thead><tr><th><span class="sr-only">Time</span></th>${head}</tr></thead><tbody>${body}</tbody></table></div>`;
  }

  function todayPanel() {
    const idx = A.todayIndex();
    const list = idx > 4 ? [] : filteredTimetable().filter(t => t.day === idx).sort((a, b) => a.slot - b.slot);
    return `<section class="panel">${A.panelHead("Today", idx > 4 ? "It's the weekend — no classes are scheduled." : `${A.DAYS[idx]}'s classes`)}
      ${list.length ? list.map(t => `<div class="course-row"><div class="course-code">${esc(t.code)}</div><div class="row-main"><strong>${esc(courseName(t))}</strong><small>${isAdmin() ? `${esc(t.faculty)} · ` : ""}${A.SLOTS[t.slot]} · ${esc(t.type)} · Room ${esc(t.room)} · ${esc(lecturer(t))}</small></div></div>`).join("")
        : '<div class="empty-state"><h3>No classes today</h3><p>Check the weekly timetable below for your next class.</p></div>'}
    </section>`;
  }

  function page() {
    const heading = A.heading("Timetable", "Your weekly schedule of lectures, seminars and labs.",
      A.isStaff() && classes && !loadError ? '<button class="primary" data-action="new-class">+ Add class</button>' : "");
    if (loadError) return `${heading}${A.errorPanel(loadError)}`;
    if (!classes) return `${heading}${A.loadingPanel()}`;

    const courses = availableCourses();
    const facultyOptions = [...new Set(facultyCourses().map(c => c.faculty))].sort();
    const opts = ['<option value="All">All subjects</option>'].concat(courses.map(c => {
      const key = courseKey(c.faculty, c.code);
      const facultyLabel = isAdmin() && facultyFilter === "All" ? `${esc(c.faculty)} · ` : "";
      return `<option value="${esc(key)}"${key === courseFilter ? " selected" : ""}>${facultyLabel}${esc(c.code)} · ${esc(c.name)}</option>`;
    })).join("");
    const facultyFilterControl = isAdmin()
      ? `<select id="ttFacultyFilter" aria-label="Filter timetable by faculty">
          ${["All", ...facultyOptions].map(faculty => `<option value="${esc(faculty)}"${faculty === facultyFilter ? " selected" : ""}>${faculty === "All" ? "All faculties" : esc(faculty)}</option>`).join("")}
        </select>`
      : "";
    return `${heading}
    ${todayPanel()}
    <section class="panel">
      ${A.panelHead("Weekly timetable", isAdmin()
        ? "Choose a faculty and subject to view its schedule."
        : "Classes are loaded from PostgreSQL. Hover or focus a class to see course details.")}
      <div class="toolbar tight">${facultyFilterControl}<select id="ttFilter" aria-label="Filter timetable by subject">${opts}</select>
        <div class="legend"><span><i class="dot lecture"></i>Lecture</span><span><i class="dot seminar"></i>Seminar</span><span><i class="dot lab"></i>Lab</span></div></div>
      <div class="tt-day-filters" role="group" aria-label="Filter timetable by day">
        <button type="button" class="${dayFilter === "All" ? "primary" : "outline"}" data-day-filter="All" aria-pressed="${dayFilter === "All"}">All days</button>
        ${A.DAYS.map((day, index) => `<button type="button" class="${dayFilter === index ? "primary" : "outline"}" data-day-filter="${index}" aria-pressed="${dayFilter === index}">${day}</button>`).join("")}
      </div>
      ${grid()}
    </section>
    <div class="notice warning">The timetable is stored in PostgreSQL. Seeded classes are illustrative sample data.</div>`;
  }

  function newClassModal() {
    const back = A.openModal(`<h2>Add class</h2><p>Place a class in the weekly timetable.</p>
      <form id="newClassForm">
        <div class="field"><label for="tCourse">Subject / course</label><select id="tCourse" name="course">${availableCourses().map(c => `<option value="${esc(courseKey(c.faculty, c.code))}">${isAdmin() ? `${esc(c.faculty)} · ` : ""}${esc(c.code)} · ${esc(c.name)}</option>`).join("")}</select></div>
        <div class="field-grid">
          <div class="field"><label for="tType">Type</label><select id="tType" name="type">${TYPES.map(t => `<option>${t}</option>`).join("")}</select></div>
          <div class="field"><label for="tRoom">Room</label><input id="tRoom" name="room" required placeholder="B302"></div>
          <div class="field"><label for="tDay">Day</label><select id="tDay" name="day">${A.DAYS.map((d, i) => `<option value="${i}">${d}</option>`).join("")}</select></div>
          <div class="field"><label for="tSlot">Time</label><select id="tSlot" name="slot">${A.SLOTS.map((s, i) => `<option value="${i}">${s}</option>`).join("")}</select></div>
        </div>
        <div class="modal-actions"><button type="button" class="outline" data-close>Cancel</button><button class="primary" type="submit">Add class</button></div>
      </form>`);
    $("#newClassForm", back).addEventListener("submit", e => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const course = availableCourses().find(c => courseKey(c.faculty, c.code) === fd.get("course"));
      if (!course) {
        A.toast("Select a valid subject and faculty.");
        return;
      }
      const day = Number(fd.get("day")), slot = Number(fd.get("slot"));
      const submit = $("button[type=submit]", e.target);
      submit.disabled = true;
      A.api.createTimetableClass({
        courseCode: course.code, faculty: course.faculty, day, slot, type: fd.get("type"), room: fd.get("room").trim()
      }).then(item => {
        classes.push(item);
        A.closeModal(); A.render(); A.toast("Class added to the timetable.");
      }).catch(ex => {
        submit.disabled = false;
        A.toast(ex.message);
      });
    });
  }

  function load() {
    classes = null;
    loadError = null;
    A.render();
    A.api.timetable()
      .then(items => { classes = items; })
      .catch(ex => { loadError = ex.message; })
      .finally(A.render);
  }

  A.start({
    page: "timetable", render: page,
    wire(c) {
      c.addEventListener("change", e => {
        if (e.target.id === "ttFacultyFilter") {
          facultyFilter = e.target.value;
          courseFilter = "All";
          A.render();
          $("#ttFacultyFilter").focus();
        }
        if (e.target.id === "ttFilter") {
          courseFilter = e.target.value;
          A.render();
          $("#ttFilter").focus();
        }
      });
      c.addEventListener("click", e => {
        if (e.target.closest("[data-retry]")) return load();
        if (e.target.closest('[data-action="new-class"]')) return newClassModal();
        const dayButton = e.target.closest("[data-day-filter]");
        if (dayButton) {
          dayFilter = dayButton.dataset.dayFilter === "All" ? "All" : Number(dayButton.dataset.dayFilter);
          A.render();
          const selectedDayButton = c.querySelector(`[data-day-filter="${dayButton.dataset.dayFilter}"]`);
          if (selectedDayButton) selectedDayButton.focus();
          return;
        }
        const r = e.target.closest("[data-remove-class]");
        if (!r) return;
        const t = classes.find(x => String(x.id) === r.dataset.removeClass);
        if (!t) return;
        A.showModal("Remove class?", `Remove <strong>${esc(t.code)} ${esc(t.type)}</strong> on ${A.DAYS[t.day]} (${A.SLOTS[t.slot]}) from the timetable?`, "Remove class", () => {
          A.api.deleteTimetableClass(t.id).then(() => {
            classes = classes.filter(x => x.id !== t.id);
            A.closeModal(); A.render(); A.toast("Class removed.");
          }).catch(ex => {
            A.closeModal();
            A.toast(ex.message);
            load();
          });
        });
      });
      load();
    }
  });
})();
