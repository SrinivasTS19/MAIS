/* Feedback page (new): students send feedback, staff review it */
(function () {
  const A = Shikshana, { $, esc } = A;
  const CATEGORIES = ["Teaching", "Course content", "Workload", "Facilities", "Portal and website", "Other"];
  const MAX = 500;
  let staffFilter = "All";

  const targetLabel = code => {
    if (code === "GENERAL") return "General (not course-specific)";
    const c = A.courseByCode(code);
    return c ? `${c.code} · ${c.name}` : code;
  };
  const when = iso => new Date(iso).toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" });

  function item(f, showWho) {
    const who = showWho ? `<span>${f.anonymous ? "Anonymous" : esc(f.studentName)}</span> · ` : "";
    return `<article class="fb-item">
      <div class="fb-top"><div><strong>${esc(targetLabel(f.target))}</strong><small>${who}${esc(f.category)} · ${when(f.createdAt)}</small></div>
        <span class="badge ${f.status === "Reviewed" ? "green" : "blue"}">${esc(f.status)}</span></div>
      <div class="fb-stars" role="img" aria-label="Rated ${f.rating} out of 5">${A.stars(f.rating)}</div>
      <p>${esc(f.comment)}</p>
      ${showWho ? `<button class="outline" data-review="${esc(f.id)}">${f.status === "Reviewed" ? "Mark as not reviewed" : "Mark as reviewed"}</button>` : ""}
    </article>`;
  }

  /* ----- student view ----- */
  function studentPage() {
    const mine = A.state.feedback.filter(f => f.studentId === A.user.id).sort((a, b) => b.createdAt.localeCompare(a.createdAt));
    const courses = A.state.courses.filter(c => c.faculty === A.user.faculty)
      .map(c => `<option value="${esc(c.code)}">${esc(c.code)} · ${esc(c.name)}</option>`).join("");
    const stars = [5, 4, 3, 2, 1].map(n => `<input type="radio" name="rating" id="star${n}" value="${n}"><label for="star${n}" title="${n} star${n > 1 ? "s" : ""}"><span class="sr-only">${n} star${n > 1 ? "s" : ""}</span>★</label>`).join("");
    return `${A.heading("Feedback", "Tell the university what is working and what could be better.")}
    <div class="grid-2 feedback-grid">
      <section class="panel">
        ${A.panelHead("Send feedback", "Your comments help improve courses and services.")}
        <form id="feedbackForm" novalidate>
          <div class="field"><label for="fbTarget">What is your feedback about?</label>
            <select id="fbTarget" name="target"><optgroup label="Courses">${courses}</optgroup><option value="GENERAL">General (not course-specific)</option></select></div>
          <div class="field"><label for="fbCategory">Topic</label>
            <select id="fbCategory" name="category">${CATEGORIES.map(c => `<option>${c}</option>`).join("")}</select></div>
          <div class="field"><span class="label-text" id="ratingLabel">Overall rating</span>
            <div class="stars" role="radiogroup" aria-labelledby="ratingLabel">${stars}</div></div>
          <div class="field"><label for="fbComment">Your comments</label>
            <textarea id="fbComment" name="comment" rows="5" maxlength="${MAX}" placeholder="What went well? What should change?"></textarea>
            <small class="muted counter" id="fbCounter">0 / ${MAX}</small></div>
          <label class="check"><input type="checkbox" name="anonymous"> Hide my name from staff</label>
          <button class="primary" type="submit">Submit feedback</button>
        </form>
      </section>
      <section class="panel">
        ${A.panelHead("Your feedback", `${mine.length} submission(s)`)}
        ${mine.length ? mine.map(f => item(f, false)).join("") : '<div class="empty-state"><div class="empty-icon">✎</div><h3>Nothing sent yet</h3><p>Feedback you submit will appear here.</p></div>'}
      </section>
    </div>
    <div class="notice warning">Prototype only: feedback is stored in this browser and is not sent to a real university system.</div>`;
  }

  function submit(form) {
    const fd = new FormData(form);
    const rating = Number(fd.get("rating"));
    const comment = String(fd.get("comment") || "").trim();
    if (!rating) return A.toast("Choose a star rating before submitting.");
    if (comment.length < 10) return A.toast("Write at least 10 characters so staff can act on your feedback.");
    A.state.feedback.push({
      id: "FB-" + Date.now(), studentId: A.user.id, studentName: A.user.name, anonymous: fd.get("anonymous") === "on",
      target: fd.get("target"), category: fd.get("category"), rating, comment, createdAt: new Date().toISOString(), status: "Submitted"
    });
    A.save(); A.render(); A.toast("Feedback submitted. Thank you.");
  }

  /* ----- staff view ----- */
  function staffPage() {
    const all = A.state.feedback.slice().sort((a, b) => b.createdAt.localeCompare(a.createdAt));
    const shown = all.filter(f => staffFilter === "All" || f.target === staffFilter);
    const avg = list => list.length ? (list.reduce((n, f) => n + f.rating, 0) / list.length) : 0;
    const pending = all.filter(f => f.status !== "Reviewed").length;
    const targets = A.state.courses.map(c => c.code).concat("GENERAL");
    const summary = targets.map(code => {
      const list = all.filter(f => f.target === code);
      return `<div class="course-row"><div class="course-code">${esc(code === "GENERAL" ? "ALL" : code)}</div><div class="row-main"><strong>${esc(targetLabel(code))}</strong><small>${list.length ? `${list.length} response(s)` : "No responses yet"}</small>${list.length ? `<div class="progress"><span style="width:${avg(list) / 5 * 100}%"></span></div>` : ""}</div><div class="row-end"><strong>${list.length ? avg(list).toFixed(1) : "—"}</strong><small>out of 5</small></div></div>`;
    }).join("");
    const opts = ['<option value="All">All feedback</option>'].concat(targets.map(t => `<option value="${esc(t)}"${t === staffFilter ? " selected" : ""}>${esc(targetLabel(t))}</option>`)).join("");
    return `${A.heading("Feedback", "Review feedback submitted by students.")}
    <div class="stats">
      ${A.stat("✎", all.length, "Responses received")}
      ${A.stat("★", all.length ? avg(all).toFixed(1) : "—", "Average rating")}
      ${A.stat("!", pending, "Waiting for review")}
      ${A.stat("✓", all.length - pending, "Reviewed")}
    </div>
    <div class="grid-2 feedback-grid">
      <section class="panel">${A.panelHead("Ratings by course", "Average rating out of 5.")}${summary}</section>
      <section class="panel">
        ${A.panelHead("Responses", `${shown.length} shown`)}
        <div class="toolbar tight"><select id="fbFilter" aria-label="Filter feedback">${opts}</select></div>
        ${shown.length ? shown.map(f => item(f, true)).join("") : '<div class="empty-state"><h3>No feedback found</h3><p>Try another course.</p></div>'}
      </section>
    </div>
    <div class="notice warning">Prototype only: feedback is stored in this browser. Names are hidden for responses sent anonymously.</div>`;
  }

  A.start({
    page: "feedback", render: () => A.isStaff() ? staffPage() : studentPage(),
    wire(c) {
      c.addEventListener("submit", e => { if (e.target.id === "feedbackForm") { e.preventDefault(); submit(e.target); } });
      c.addEventListener("input", e => { if (e.target.id === "fbComment") $("#fbCounter").textContent = `${e.target.value.length} / ${MAX}`; });
      c.addEventListener("change", e => { if (e.target.id === "fbFilter") { staffFilter = e.target.value; A.render(); $("#fbFilter").focus(); } });
      c.addEventListener("click", e => {
        const b = e.target.closest("[data-review]");
        if (!b) return;
        const f = A.state.feedback.find(x => x.id === b.dataset.review);
        if (!f) return;
        f.status = f.status === "Reviewed" ? "Submitted" : "Reviewed";
        A.save(); A.render(); A.toast(f.status === "Reviewed" ? "Marked as reviewed." : "Marked as not reviewed.");
      });
    }
  });
})();
