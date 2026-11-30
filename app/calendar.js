// Month calendar of the reminders set in customer.html (state from /api/feedback).
const CAL_KIND = {callback: "Callback", contract_end: "Contract ends"};
const calEsc = t => String(t).replace(/[&<>"']/g, x => `&#${x.charCodeAt(0)};`);
const calDay = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
let calMonth = new Date(new Date().getFullYear(), new Date().getMonth(), 1);

function calReminders(state, clients) {
  return Object.entries(state).filter(([, s]) => s.action === "reminder").map(([key, s]) => {
    const [id, lob] = key.split(":");
    return {...s, lob, c: clients.find(c => c.id === Number(id))};
  }).filter(r => r.c).sort((a, b) => a.when.localeCompare(b.when));
}

function renderCalendar(el, state, clients, ok) {
  const all = calReminders(state, clients), now = new Date(), today = calDay(now);
  const y = calMonth.getFullYear(), m = calMonth.getMonth();
  const lead = (calMonth.getDay() + 6) % 7, len = new Date(y, m + 1, 0).getDate();  // weeks start on Monday
  const item = r => `<button class="cal-item ${r.kind} " onclick="openClient(${r.c.id})" title="${calEsc(r.note || "")}">
    <span class="small">${r.when.slice(11)} ${CAL_KIND[r.kind]}</span><b>${calEsc(r.c.name)}</b><span class="small">${calEsc(r.lob)}</span>${new Date(r.when) < now ? `<span class="small late">Overdue</span>` : ""}</button>`;
  let cells = "";
  for (let i = 0; i < Math.ceil((lead + len) / 7) * 7; i++) {
    const d = new Date(y, m, i - lead + 1), day = calDay(d), list = all.filter(r => r.when.startsWith(day));
    cells += `<div class="cal-day ${d.getMonth() !== m ? "out" : ""} ${day === today ? "today" : ""} ${list.length ? "" : "empty"}">
      <div class="cal-num"><span class="cal-wd">${d.toLocaleDateString("en-GB", {weekday: "short"})} </span><span class="n">${d.getDate()}</span></div>${list.map(item).join("")}</div>`;
  }
  const inMonth = all.filter(r => r.when.startsWith(calDay(calMonth).slice(0, 7))).length;
  const next = all.find(r => new Date(r.when) >= now);
  el.innerHTML = `
    ${ok ? "" : `<div class="banner warn">Reminders could not be loaded. Is the server running?</div>`}
    <div class="cal-head"><h2>${calMonth.toLocaleDateString("en-GB", {month: "long", year: "numeric"})}</h2>
      <div class="cal-legend small muted"><span class="dot callback"></span>Callback <span class="dot contract_end"></span>Contract ends</div>
      <div class="cal-nav"><button data-go="-1" aria-label="Previous month">&lsaquo;</button><button data-go="0">Today</button><button data-go="1" aria-label="Next month">&rsaquo;</button></div></div>
    ${inMonth || !ok ? "" : `<p class="muted small">No reminders this month.${next ? ` Next: <a href="#" data-month="${next.when.slice(0, 7)}">${calEsc(next.c.name)}, ${new Date(next.when).toLocaleDateString("en-GB", {day: "numeric", month: "short", year: "numeric"})}</a>` : ""}</p>`}
    <div class="cal-grid cal-week small muted">${["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map(d => `<div>${d}</div>`).join("")}</div>
    <div class="cal-grid">${cells}</div>`;
  el.onclick = e => {
    const go = e.target.closest("[data-go]"), link = e.target.closest("[data-month]");
    if (!go && !link) return;
    e.preventDefault();
    const t = new Date();
    if (link) { const [yy, mm] = link.dataset.month.split("-").map(Number); calMonth = new Date(yy, mm - 1, 1); }
    else calMonth = go.dataset.go === "0" ? new Date(t.getFullYear(), t.getMonth(), 1) : new Date(y, m + Number(go.dataset.go), 1);
    renderCalendar(el, state, clients, ok);
  };
}
