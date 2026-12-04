// Vercel build only: the local server keeps its state in files, which serverless functions cannot.
// Here feedback and profile edits live in this browser; recommendations are still recalculated by the Python code.
(() => {
  const real = window.fetch.bind(window), mem = {};
  const get = k => { try { return JSON.parse(localStorage.getItem(k)) || {}; } catch (e) { return mem[k] || {}; } };
  const put = (k, v) => { mem[k] = v; try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} };
  const FB = "crosspilot.feedback", PR = "crosspilot.profiles";
  const json = (o, status = 200) => new Response(JSON.stringify(o), {status, headers: {"Content-Type": "application/json"}});
  const recalc = edits => real("/api/clients", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({edits})});
  window.fetch = async (url, opt = {}) => {
    const post = (opt.method || "GET").toUpperCase() === "POST";
    if (url === "/api/clients") { const e = get(PR); return Object.keys(e).length ? recalc(e) : real("data/clients.json"); }
    if (url === "/api/feedback") {
      const s = get(FB);
      if (!post) return json(s);
      const b = JSON.parse(opt.body), key = `${b.client_id}:${b.lob}`, old = s[key] || {};
      if (b.action === "reset") delete s[key];
      else if (b.action === "note") s[key] = {...old, note: (b.note || "").trim(), ts: Date.now() / 1000};
      else {
        if (b.action === "reminder" && !b.when) return json({error: "bad request"}, 400);
        const n = {note: old.note || "", action: b.action, ts: Date.now() / 1000};
        if (b.action === "reminder") { n.when = b.when; n.kind = b.kind; }
        if ("note" in b) n.note = b.note.trim();
        s[key] = n;
      }
      put(FB, s); return json(s);
    }
    if (url === "/api/profile" && post) {
      const b = JSON.parse(opt.body), e = get(PR);
      e[b.client_id] = {...e[b.client_id], ...b.changes};
      const r = await recalc(e);
      if (!r.ok) return r;
      const c = (await r.json()).find(c => c.id === b.client_id);
      put(PR, e); return json(c);
    }
    return real(url, opt);
  };
})();
