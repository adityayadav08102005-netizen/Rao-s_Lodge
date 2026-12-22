requireRole("warden", "owner");

function fillSelect(id, items, toOption) {
  const select = $(id);
  const chosen = select.value;
  select.replaceChildren(new Option("Select", ""), ...items.map((item) => new Option(...toOption(item))));
  select.value = chosen;
}

async function post(path, body) {
  return api(path, { method: "POST", body });
}

async function loadRooms() {
  const rooms = await api("/listing/rooms");
  fillTable("room-rows", rooms, (r) => [
    r.number,
    `${r.occupied} / ${r.capacity}`,
    `₹${r.rent}`,
    r.verified ? "Yes" : "No",
    r.verified
      ? ""
      : button("Verify", async () => {
          await post(`/listing/rooms/${r.id}/verify`);
          await loadRooms();
        }),
  ]);

  const toOption = (r) => [`Room ${r.number}`, r.id];
  ["meter-room", "entry-room", "visitor-room"].forEach((id) => fillSelect(id, rooms, toOption));
  fillSelect("allocation-room", rooms.filter((r) => r.verified && r.occupied < r.capacity), toOption);
}

async function loadResidents() {
  const residents = await api("/tenancy/residents");
  ["payment-resident", "deduction-resident", "notice-resident"].forEach((id) =>
    fillSelect(id, residents, (r) => [`${r.name} (Room ${r.room})`, r.tenancy_id]));
}

async function loadLatePasses() {
  const passes = await api("/access/late-passes");
  const decide = (id, approved) => async () => {
    await post(`/access/late-passes/${id}/decision`, { approved });
    await loadLatePasses();
  };
  fillList("late-pass-list", passes, (p) => [
    `${p.name}: ${p.return_time}, ${p.reason} (${p.status})`,
    ...(p.status === "pending"
      ? [button("Approve", decide(p.id, true)), button("Reject", decide(p.id, false))]
      : []),
  ]);
}

async function loadEmergencies() {
  const alerts = await api("/safety/emergencies");
  fillList("emergency-list", alerts, (a) => [
    `${a.time}: ${a.name}, Room ${a.room} (${a.status})`,
    ...(a.status === "new"
      ? [button("Acknowledge", async () => {
          await post(`/safety/emergencies/${a.id}/acknowledge`);
          await loadEmergencies();
        })]
      : []),
  ]);
}

// Builds the action button that moves an item to its next status.
function advance(path, status, label, reload) {
  return button(label, async () => {
    await api(path, { method: "PATCH", body: { status } });
    await reload();
  });
}

async function loadIncidents() {
  const incidents = await api("/safety/incidents");
  fillTable("incident-rows", incidents, (i) => [
    i.date,
    i.category,
    i.details,
    i.status,
    i.status === "open"
      ? advance(`/safety/incidents/${i.id}`, "in_review", "Start review", loadIncidents)
      : i.status === "in_review"
        ? advance(`/safety/incidents/${i.id}`, "resolved", "Resolve", loadIncidents)
        : "",
  ]);
}

async function loadTickets() {
  const tickets = await api("/maintenance/tickets");
  fillTable("ticket-rows", tickets, (t) => [
    t.room,
    t.category,
    t.description,
    t.status,
    t.status === "open"
      ? advance(`/maintenance/tickets/${t.id}`, "in_progress", "Start", loadTickets)
      : t.status === "in_progress"
        ? advance(`/maintenance/tickets/${t.id}`, "resolved", "Mark resolved", loadTickets)
        : "",
  ]);
}

onSubmit("room-form", async (data) => {
  await post("/listing/rooms", {
    number: data.get("number"),
    capacity: Number(data.get("capacity")),
    rent: Number(data.get("rent")),
  });
  await loadRooms();
}, "Room added.");

onSubmit("allocation-form", async (data) => {
  const result = await post("/listing/allocations", {
    ...Object.fromEntries(data),
    deposit: Number(data.get("deposit")),
  });
  await Promise.all([loadRooms(), loadResidents()]);
  return result;
}, (result) => result.temp_password
  ? `Bed allocated. Temporary password: ${result.temp_password}`
  : "Bed allocated.");

onSubmit("payment-form", (data) =>
  post("/billing/payments", { ...Object.fromEntries(data), amount: Number(data.get("amount")) }),
  (result) => `Payment saved. Receipt no. ${result.receipt_no}`);

// Sent as FormData because it includes the meter photo.
onSubmit("meter-form", (data) => post("/billing/meter-readings", data), "Reading saved.");

onSubmit("deduction-form", (data) =>
  post("/billing/deductions", { ...Object.fromEntries(data), amount: Number(data.get("amount")) }),
  "Deduction added.");

onSubmit("entry-form", (data) => post("/access/entry-requests", Object.fromEntries(data)),
  "Request sent to the resident.");

onSubmit("visitor-form", (data) => post("/access/visitors", Object.fromEntries(data)),
  "Visitor logged.");

onSubmit("notice-form", (data) => post("/tenancy/notices", Object.fromEntries(data)),
  "Notice sent.");

  (() => {
  const isOwner = localStorage.getItem("role") === "owner";
  const main = document.querySelector("main") || document.body;
  const box = document.createElement("section");
  const list = document.createElement("ul");
  list.id = "absence-list";

  if (isOwner) {
    const text = document.createElement("textarea");
    text.value = "A new month has started. Please pay your rent by the 5th.";
    box.append("Message to all tenants: ", text, button("Send to all", async () => {
      if (!confirm("Send this to all tenants?")) return;
      const r = await api("/tenancy/notices/broadcast", { method: "POST", body: { message: text.value } });
      showMessage(`Sent to ${r.sent} tenants.`);
    }));
  }
  const title = document.createElement("h2");
  title.textContent = "Tenants away";
  box.append(title, list);
  main.append(box);

  async function load() {
    const rows = await api("/tenancy/absences");
    fillList("absence-list", rows, (a) => [
      `${a.name} (${a.phone}, guardian ${a.guardian || "-"}): due ${a.return_date}, ` +
      `${a.days_late} days late, notice: ${a.notice_date || "not sent"} `,
      ...(isOwner && a.days_late > 0 && !a.notice_date ? [button("Send notice", async () => {
        await api(`/tenancy/absences/${a.id}/notice`, { method: "POST" });
        await load();
      })] : []),
      ...(isOwner && a.notice_date ? [button("Close tenancy", async () => {
        const basis = prompt("Written surrender or court order details:");
        if (!basis) return;
        await api(`/tenancy/absences/${a.id}/close`, { method: "POST", body: { basis } });
        await load();
      })] : []),
    ]);
  }
  run(load);
})();

[loadRooms, loadResidents, loadLatePasses, loadEmergencies, loadIncidents, loadTickets].forEach(run);

// Check for new emergency alerts every 10 seconds.
setInterval(() => run(loadEmergencies), 10000);