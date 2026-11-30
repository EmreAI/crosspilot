// Shared by the dashboard and the client widget.
const esc = t => String(t ?? "").replace(/[&<>"']/g, x => `&#${x.charCodeAt(0)};`);
const eur = v => "€" + Math.round(v).toLocaleString("en-US");
const SHORT = {Motor: "Motor", Household: "Home", Health: "Health", Life: "Life", Work: "Work"};
const KIND = {callback: "Callback", contract_end: "Contract ends"};
const CRM = {has_mortgage: "Mortgage", owns_home: "Home owner", self_employed: "Self-employed"};
const STATUS = {overdue: "Overdue", reminder: "Reminder", accept: "In progress", won: "Won", lost: "Lost", new: "New"};
const TONE = {overdue: "red", reminder: "blue", accept: "yellow", won: "green", lost: "gray", new: "outline"};

const two = n => String(n).padStart(2, "0");
const dayOf = d => `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}`;
const fmtWhen = s => new Date(s).toLocaleString("en-GB", {day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit"});
const initials = n => n.split(" ").map(x => x[0]).slice(0, 2).join("");

const PATHS = {
  check: "M20 6 9 17l-5-5", x: "M18 6 6 18M6 6l12 12", chevron: "m6 9 6 6 6-6", search: "M21 21l-4.3-4.3M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14",
  edit: "M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z",
  users: "M16 20v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M9 10a4 4 0 1 0 0-8 4 4 0 0 0 0 8M22 20v-2a4 4 0 0 0-3-3.9M16 2.1a4 4 0 0 1 0 7.8",
  calendar: "M8 2v4M16 2v4M3 10h18M5 4h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2", chart: "M4 20V10M12 20V4M20 20v-7",
  Motor: "M5 17H3v-5l2-5h14l2 5v5h-2M5 17a2 2 0 1 0 4 0 2 2 0 0 0-4 0M15 17a2 2 0 1 0 4 0 2 2 0 0 0-4 0M9 17h6M3 12h18",
  Household: "m3 11 9-8 9 8M5 9.5V21h14V9.5M10 21v-6h4v6", Health: "M12 5v14M5 12h14M4 3h16a1 1 0 0 1 1 1v16a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1",
  Life: "M12 21s-8-5-8-11a4.5 4.5 0 0 1 8-2.8A4.5 4.5 0 0 1 20 10c0 6-8 11-8 11", Work: "M3 8h18v12H3zM8 8V5a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v3M3 13h18",
};
const icon = n => `<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="${PATHS[n]}"/></svg>`;

const getClients = () => fetch("/api/clients").then(r => { if (!r.ok) throw new Error(); return r.json(); })
  .catch(() => fetch("data/clients.json").then(r => r.json()));  // static hosting: without edits

// What needs attention first decides the status of a client with several recommendations.
function recStatus(state, id, lob) {
  const s = state[`${id}:${lob}`];
  if (!s || !STATUS[s.action]) return "new";
  return s.action === "reminder" && new Date(s.when) < new Date() ? "overdue" : s.action;
}
function clientStatus(state, c) {
  const all = c.recommendations.map(r => recStatus(state, c.id, r.lob));
  return ["overdue", "reminder", "accept", "won", "lost", "new"].find(s => all.includes(s)) || "";
}
