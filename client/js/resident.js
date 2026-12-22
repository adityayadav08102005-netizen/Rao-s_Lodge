requireRole("resident");

async function loadBilling() {
  const data = await api("/billing/me");
  $("due-amount").textContent = `₹${data.due}`;
  $("deposit-amount").textContent = `₹${data.deposit}`;
  $("refund-date").textContent = data.refund_date || "-";

  fillTable("deduction-rows", data.deductions, (d) => [
    d.item,
    `₹${d.amount}`,
    d.status,
    d.status === "pending"
      ? button("Dispute", async () => {
          await api(`/billing/deductions/${d.id}/dispute`, { method: "POST" });
          await loadBilling();
        })
      : "",
  ]);
  fillTable("electricity-rows", data.electricity, (e) => [e.month, e.units, `₹${e.rate}`, `₹${e.share}`]);
  fillTable("receipt-rows", data.receipts, (r) => [r.receipt_no, r.date, r.mode, `₹${r.amount}`]);
}

async function loadAccess() {
  const data = await api("/access/me");
  $("locker-number").textContent = data.locker || "-";
  $("night-contact").textContent = data.night_contact || "-";

  const decide = (id, approved) => async () => {
    await api(`/access/entry-requests/${id}/decision`, { method: "POST", body: { approved } });
    await loadAccess();
  };
  fillList("entry-request-list", data.entry_requests, (r) => [
    `${r.staff}: ${r.reason} (${r.status})`,
    ...(r.status === "pending"
      ? [button("Allow", decide(r.id, true)), button("Deny", decide(r.id, false))]
      : []),
  ]);
}

async function loadIncidents() {
  const incidents = await api("/safety/incidents");
  fillList("incident-list", incidents, (i) => `${i.date}: ${i.category} (${i.status})`);
}

async function loadCameras() {
  const cameras = await api("/safety/cameras");
  fillList("camera-list", cameras, (c) => c.location);
}

async function loadTickets() {
  const tickets = await api("/maintenance/tickets");
  fillTable("ticket-rows", tickets, (t) => [
    t.category,
    t.status,
    t.deadline,
    t.status === "resolved"
      ? button("Confirm and close", async () => {
          await api(`/maintenance/tickets/${t.id}`, { method: "PATCH", body: { status: "closed" } });
          await loadTickets();
        })
      : "",
  ]);
}

async function loadWaterSchedule() {
  const schedule = await api("/maintenance/water-schedule");
  fillList("water-schedule", schedule, (s) => `${s.time}: ${s.activity}`);
}

async function loadTenancy() {
  const [info, notices] = await Promise.all([api("/tenancy/me"), api("/tenancy/notices")]);
  $("id-status").textContent = info.id_status;
  $("consent-date").textContent = info.consent_date || "-";
  fillList("notice-list", notices, (n) => `${n.date}: ${n.message}`);
}

$("emergency-btn").addEventListener("click", async () => {
  if (!confirm("Send an emergency alert to the warden and your guardian?")) return;
  try {
    await api("/safety/emergency", { method: "POST" });
    alert("Alert recorded. If you are in danger, also call 112 now.");
  } catch {
    alert("The alert was NOT sent. Call 112 or your warden now.");
  }
});

onSubmit("late-pass-form", (data) =>
  api("/access/late-passes", { method: "POST", body: Object.fromEntries(data) }),
  "Late pass requested.");

onSubmit("incident-form", async (data) => {
  const body = { ...Object.fromEntries(data), room_change: data.has("room_change") };
  await api("/safety/incidents", { method: "POST", body });
  await loadIncidents();
}, "Report submitted.");

onSubmit("ticket-form", async (data) => {
  await api("/maintenance/tickets", { method: "POST", body: Object.fromEntries(data) });
  await loadTickets();
}, "Complaint submitted.");

$("agreement-link").addEventListener("click", (event) => {
  event.preventDefault();
  run(async () => {
    const file = await api("/tenancy/agreement", { blob: true });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(file);
    link.download = "agreement.pdf";
    link.click();
    URL.revokeObjectURL(link.href);
  });
});

$("delete-id-btn").addEventListener("click", () => run(async () => {
  if (!confirm("Request deletion of your ID document?")) return;
  await api("/tenancy/id-deletion-request", { method: "POST" });
  showMessage("Deletion requested.");
}));

// Assistant chat box
(() => {
  const make = (tag, props = {}) => Object.assign(document.createElement(tag), props);
  const box = make("section", { id: "chat-box" });
  const log = make("div");
  const form = make("form");
  const input = make("input", { placeholder: "Ask a question", maxLength: 1000, required: true });
  const send = make("button", { type: "submit", textContent: "Ask" });
  form.append(input, send);
  box.append(make("h2", { textContent: "Assistant" }), log, form);
  (document.querySelector("main") || document.body).append(box);

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const question = input.value.trim();
    if (!question) return;
    const reply = make("p", { textContent: "Thinking..." });
    log.append(make("p", { textContent: `You: ${question}` }), reply);
    input.value = "";
    send.disabled = true;
    try {
      const data = await api("/chat", { method: "POST", body: { question } });
      reply.textContent = `Assistant: ${data.answer}`;
    } catch (error) {
      reply.textContent = error.message;
    } finally {
      send.disabled = false;
    }
  });
})();
(() => {
  const box = document.createElement("section");
  const day = document.createElement("input");
  day.type = "date";
  box.append("Going away? I will return on: ", day,
    button("Save", async () => {
      await api("/tenancy/absence", { method: "POST", body: { return_date: day.value } });
      showMessage("Return date saved.");
    }),
    button("I have returned", async () => {
      await api("/tenancy/absence/return", { method: "POST" });
      showMessage("Welcome back.");
    }));
  (document.querySelector("main") || document.body).append(box);
})();

[loadBilling, loadAccess, loadIncidents, loadCameras, loadTickets, loadWaterSchedule, loadTenancy]
  .forEach(run);