// Hard facts per product: what the client already meets and what is still open.
// Sources: the product page or sheet linked in data/products_pt.json, read 30 Nov 2026.
// info = fact about the product. open = must be clarified. check = [label, test(client) -> true | false | null (open)].
const FACTS = {
  ageas_ritmo: {info: ["Cover up to 85 (Top option: 70)"], open: ["No illness that showed before joining"]},
  ageas_viva_plus: {info: ["Includes 27 critical illnesses", "Death cover up to 70"], open: ["Minimum amount: page states both €10,000 and €200,000"]},
  zurich_protecao_total: {info: ["No medical formalities up to €180,000", "Death cover up to 80"], check: [["Extra covers: up to 65", c => c.age <= 65]]},
  gamalife_vida: {info: ["Death cover up to 70"], check: [["Disability and critical illness: up to 60", c => c.age <= 60]], open: ["Medical questionnaire, if requested"]},
  fidelidade_geracoes: {info: ["From €10,000, up to 2 people"], open: ["Joining age limit", "Risk assessment"], check: [["Not for use as mortgage security", c => c.has_mortgage === false ? true : null]]},
  fidelidade_vital65: {info: ["Funeral cover, not a payout to the family"], open: ["Lives in Portugal"]},
  ageas_casa: {info: ["Owners and tenants", "28 base covers"], open: ["Earthquake cover"]},
  allianz_casa: {info: ["Building, contents or both", "Earthquake optional, 5% excess"]},
  fidelidade_casa: {info: ["Owners and tenants", "Earthquake optional"], check: [["Casa 1 plan: only without a mortgage", c => c.has_mortgage == null ? null : !c.has_mortgage]]},
  mapfre_casa: {info: ["Main home, second home or long-term let", "Earthquake: 5% excess"]},
  generali_multirrisco: {info: ["Earthquake available"], open: ["Product still sold (sheet from 2022)"]},
  mapfre_at: {info: ["Private accidents and legal protection included"]},
  medis_vintage: {info: ["Fixed price", "No medical questionnaire"]},
  multicare60_1: {info: ["Out-of-network use allowed"]},
  mgen_essencial: {open: ["Whole household must join"]},
  mgen_ideal: {open: ["Whole household must join"]},
  montepio_vital: {open: ["Montepio Saúde membership"]},
};
// Applies to every product of a line.
const LINE_FACTS = {
  Household: {check: [["Property to insure", c => c.owns_home || c.has_mortgage ? true : null]], open: ["Size, year and rebuild value"]},
  Life: {open: ["Amount and beneficiary"]},
  Health: {open: ["Waiting periods and exclusions"]},
  Work: {check: [["Self-employed", c => !!c.self_employed]], open: ["Activity and income to insure"]},
};

function ageCheck(c, p, lob) {
  const {min_age: a, max_age: b} = p;
  if (a == null && b == null) return [];
  const label = b == null ? `Joining age: ${a} or older` : `Joining age: ${a}–${b}`;
  if ((a != null && c.age < a) || (b != null && c.age > b)) return [{s: "no", t: label, d: `Client is ${c.age}`}];
  // life insurers often count the nearest or next birthday, so the last year is not a safe yes
  if (lob === "Life" && b != null && c.age === b) return [{s: "open", t: label, d: "Client is at the limit, confirm"}];
  return [{s: "ok", t: label, d: `Client is ${c.age}`}];
}

function checksFor(c, p, lob) {
  const f = FACTS[p.id] || {}, l = LINE_FACTS[lob] || {};
  const run = ([t, test]) => { const r = test(c); return {s: r === true ? "ok" : r === false ? "no" : "open", t}; };
  const checks = [...ageCheck(c, p, lob), ...(l.check || []).map(run), ...(f.check || []).map(run),
    ...[...(f.open || []), ...(l.open || [])].map(t => ({s: "open", t}))];
  if (p.price == null && !p.reason) checks.push({s: "open", t: "Price quote"});
  return {info: f.info || [], checks: ["ok", "no", "open"].flatMap(s => checks.filter(x => x.s === s))};
}

const LOGO_FILES = [["ageas_", "ageas"], ["medis_", "medis"], ["multicare", "multicare"], ["una_", "una"], ["planicare", "planicare"], ["mgen_", "mgen"],
  ["asisa", "asisa"], ["montepio", "lusitania"], ["acp_", "acp"], ["gamalife", "gamalife"], ["zurich", "zurich"], ["fidelidade", "fidelidade"],
  ["allianz", "allianz"], ["mapfre", "mapfre"], ["ocidental", "ocidental"]];
const logoOf = p => (LOGO_FILES.find(([k]) => p.id.startsWith(k)) || [])[1];
