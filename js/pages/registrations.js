/* My registrations page: history and cancellation (data from PostgreSQL via the API) */
(function () {
  const A = Shikshana, { esc, prettyDate } = A;
  let regs = null, error = null;

  function page() {
    const head = A.heading("My registrations", "Review your examination registrations and cancel if the rules allow it.");
    if (error) return head + A.errorPanel(error);
    if (!regs) return head + A.loadingPanel();
    const rows = regs.map(r => `<tr>
        <td><strong>${esc(r.name)}</strong><br><span class="muted">${esc(r.code)} · ${esc(r.examId)}</span></td>
        <td>${prettyDate(r.date)}<br><span class="muted">${esc(r.time)} · ${esc(r.room)}</span></td>
        <td>${r.status === "Active" ? '<span class="badge green">Active</span>' : '<span class="badge red">Cancelled</span>'}</td>
        <td>${r.canCancel ? `<button class="danger" data-cancel="${r.examDbId}">Cancel</button>` : '<span class="muted">—</span>'}</td>
      </tr>`).join("");
    return `${head}
    <div class="panel">
      ${A.panelHead("Registration history", `${regs.length} registration record(s)`)}
      ${regs.length
        ? `<div class="table-wrap"><table><thead><tr><th>Examination</th><th>Date &amp; time</th><th>Status</th><th>Action</th></tr></thead><tbody>${rows}</tbody></table></div>`
        : '<div class="empty-state"><div class="empty-icon">▣</div><h3>No registrations yet</h3><p>When you register for an examination, it will appear here.</p><button class="primary" data-go="exams">Browse examinations</button></div>'}
    </div>
    <div class="notice warning">Cancellation is possible until the exam's cancellation deadline, which is set by the university for each exam. The server checks this rule.</div>`;
  }

  async function load() {
    regs = null; error = null; A.render();
    try { regs = await A.api.myRegistrations(); } catch (ex) { error = ex.message; }
    A.render();
  }

  function cancelRegistration(dbId) {
    const r = regs.find(x => x.examDbId === dbId && x.status === "Active");
    if (!r) return;
    A.showModal("Cancel registration?", `Cancel your registration for <strong>${esc(r.name)}</strong>? Your seat will be released.`, "Yes, cancel", async () => {
      A.$("#modalConfirm").disabled = true;
      try {
        await A.api.cancelRegistration(dbId);
        A.closeModal();
        await load();
        A.toast("Registration cancelled.");
      } catch (ex) {
        A.closeModal();
        A.toast(ex.message);
        load();
      }
    });
  }

  A.start({
    page: "registrations", render: page,
    wire(c) {
      c.addEventListener("click", e => {
        if (e.target.closest("[data-retry]")) return load();
        const b = e.target.closest("[data-cancel]");
        if (b) cancelRegistration(Number(b.dataset.cancel));
      });
      load();
    }
  });
})();
