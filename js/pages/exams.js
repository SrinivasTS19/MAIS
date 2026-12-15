/* Examinations page: browse, search, filter and register (data from PostgreSQL via the API) */
(function () {
  const A = Shikshana, { $, esc, prettyDate } = A;
  let exams = null, error = null, query = "", filter = "All", loading = false;

  function unavailableLabel(e) {
    if (e.status === "Cancelled") return "Cancelled";
    if (e.status === "Completed" || new Date(e.dateTime) <= new Date()) return "Past exam";
    if (new Date(e.deadlineAt) < new Date()) return "Deadline passed";
    if (e.placesRemaining <= 0) return "Full";
    return "Unavailable";
  }

  function card(e) {
    const action = A.isStaff() ? '<span class="muted small-text">Students register here</span>'
      : e.registeredByMe ? '<span class="badge blue">✓ Registered</span>'
      : e.canRegister ? `<button class="primary" data-register="${e.dbId}">Register →</button>`
      : `<button class="outline" disabled>${unavailableLabel(e)}</button>`;
    return `<article class="exam-card">
      <div class="exam-card-top"><div><h3>${esc(e.name)}</h3><span class="course-id">${esc(e.code)} · ${esc(e.id)}</span></div>${A.examBadge(e)}</div>
      <div class="exam-meta">
        <div><span class="meta-label">Exam date</span><span class="meta-value">▦ &nbsp;${prettyDate(e.date)}</span></div>
        <div><span class="meta-label">Time</span><span class="meta-value">◷ &nbsp;${esc(e.time)}</span></div>
        <div><span class="meta-label">Location</span><span class="meta-value">⌖ &nbsp;${esc(e.room)}</span></div>
        <div><span class="meta-label">Registration deadline</span><span class="meta-value">${prettyDate(e.deadline)}</span></div>
      </div>
      <div class="exam-footer"><span class="muted small-text">${Math.max(0, e.placesRemaining)} places remaining</span>${action}</div>
    </article>`;
  }

  function visible() {
    const q = query.toLowerCase();
    return exams.filter(e =>
      (e.name + " " + e.code + " " + e.id).toLowerCase().includes(q) &&
      (filter === "All" || (filter === "Open" && e.canRegister) || (filter === "Full" && e.status === "Full") || (filter === "Registered" && e.registeredByMe)));
  }

  function listHtml() {
    const list = visible();
    return list.length ? list.map(card).join("")
      : '<div class="panel empty-state"><div class="empty-icon">⌕</div><h3>No exams found</h3><p>Try changing your search or filter.</p></div>';
  }

  function page() {
    const head = A.heading("Examinations", A.user.role === "Lecturer"
      ? "View exam sessions for subjects assigned to your lecturer account."
      : "Students can register for examinations offered by their faculty.");
    if (error) return head + A.errorPanel(error);
    if (!exams) return head + A.loadingPanel();
    const opts = [["All", "All exams"], ["Open", "Open for registration"], ["Registered", "My registered exams"], ["Full", "Full exams"]];
    return `${head}
    <div class="toolbar">
      <div class="search-wrap"><input class="search-input" id="examSearch" placeholder="Search exams by name or course code..." aria-label="Search exams" value="${esc(query)}"></div>
      <select id="examFilter" aria-label="Filter exams">${opts.map(([v, l]) => `<option value="${v}"${v === filter ? " selected" : ""}>${l}</option>`).join("")}</select>
    </div>
    <div id="examList" class="exam-grid">${listHtml()}</div>`;
  }

  async function load() {
    if (loading) return;
    loading = true;
    exams = null; error = null; A.render();
    try { exams = await A.api.exams(); } catch (ex) { error = ex.message; }
    finally {
      loading = false;
      A.render();
    }
  }

  function confirmRegister(dbId) {
    const e = exams.find(x => x.dbId === dbId);
    if (!e) return;
    A.showModal("Confirm exam registration",
      `You are registering for <strong>${esc(e.name)}</strong> on ${prettyDate(e.date)} at ${esc(e.time)} in room ${esc(e.room)}. Please check the details before confirming.`,
      "Confirm registration", async () => {
        $("#modalConfirm").disabled = true;
        try {
          await A.api.register(dbId);
          A.flash("Exam registration confirmed.");
          location.href = "registrations.html";
        } catch (ex) {
          A.closeModal();
          A.toast(ex.message);
          load();                    // seats or deadlines may have changed: show the current state
        }
      });
  }

  A.start({
    page: "exams", render: page,
    wire(c) {
      c.addEventListener("input", e => { if (e.target.id === "examSearch") { query = e.target.value; $("#examList").innerHTML = listHtml(); } });
      c.addEventListener("change", e => { if (e.target.id === "examFilter") { filter = e.target.value; $("#examList").innerHTML = listHtml(); } });
      c.addEventListener("click", e => {
        if (e.target.closest("[data-retry]")) return load();
        const b = e.target.closest("[data-register]");
        if (b) confirmRegister(Number(b.dataset.register));
      });
      load();
      if (A.user.role === "Student") {
        const refreshWhenVisible = () => {
          if (document.visibilityState === "visible") load();
        };
        window.addEventListener("focus", refreshWhenVisible);
        document.addEventListener("visibilitychange", refreshWhenVisible);
        window.setInterval(refreshWhenVisible, 30000);
      }
    }
  });
})();
