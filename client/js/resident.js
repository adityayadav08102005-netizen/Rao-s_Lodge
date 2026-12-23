// resident.js clinet part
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
  const suggestions = [
    "What time does the main gate close?",
    "How much do I owe right now?",
    "What are the lodge rules?",
  ];

  const box = make("section", { id: "chat-box" });
  const card = make("div", { className: "card" });
  const head = make("div", { className: "chat-head" });
  const clear = make("button", { type: "button", textContent: "Clear chat" });
  const log = make("div", { className: "chat-log" });
  const chips = make("div", { className: "chat-suggestions" });
  const form = make("form");
  const input = make("input", { placeholder: "Ask a question", maxLength: 1000, required: true, autocomplete: "off" });
  const send = make("button", { type: "submit", textContent: "Ask" });
  log.setAttribute("role", "log");
  input.setAttribute("aria-label", "Ask the assistant");

  let busy = false;

  const showEmpty = () => {
    log.replaceChildren(make("p", { className: "chat-empty", textContent: "Ask about rent, gate timing or lodge rules." }));
    clear.hidden = true;
  };

  const addMessage = (who, text) => {
    log.querySelector(".chat-empty")?.remove();
    const message = make("p", { className: `chat-msg ${who}`, textContent: text });
    log.append(message);
    log.scrollTop = log.scrollHeight;
    clear.hidden = false;
    return message;
  };

  // Shows only file names, never full folder paths
  const sourceNames = (sources = []) => {
    const names = sources
      .map((s) => (typeof s === "string" ? s : s.path || s.source || s.file_path || ""))
      .map((s) => s.split(/[\\/]/).pop())
      .filter(Boolean);
    return [...new Set(names)];
  };

  const setBusy = (value) => {
    busy = value;
    for (const element of [send, clear, ...chips.children]) element.disabled = value;
  };

  const ask = async (question) => {
    if (busy || !question) return;
    setBusy(true);
    addMessage("you", question);
    const reply = addMessage("bot typing", "Checking lodge rules...");
    try {
      const data = await api("/chat", { method: "POST", body: { question } });
      reply.textContent = data.answer;
      const names = sourceNames(data.sources);
      if (names.length) {
        reply.append(make("span", { className: "chat-source", textContent: `Source: ${names.join(", ")}` }));
      }
    } catch (error) {
      reply.textContent = error.message;
      reply.classList.add("failed");
    } finally {
      reply.classList.remove("typing");
      log.scrollTop = log.scrollHeight;
      setBusy(false);
    }
  };

  for (const text of suggestions) {
    const chip = make("button", { type: "button", textContent: text });
    chip.addEventListener("click", () => ask(text));
    chips.append(chip);
  }

  clear.addEventListener("click", showEmpty);

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const question = input.value.trim();
    if (busy || !question) return;
    form.reset(); // also removes the red "required" border
    ask(question);
  });

  head.append(make("h3", { textContent: "Ask about your stay" }), clear);
  form.append(input, send);
  card.append(head, log, chips, form);
  box.append(make("h2", { textContent: "Assistant" }), card);
  (document.querySelector("main") || document.body).append(box);
  showEmpty();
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