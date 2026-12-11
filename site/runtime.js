/* Agentify browser runtime — runs an open agent network in the browser.
 * Zero dependencies, no build step. Works against the Agentify demo server
 * (POST /api/invoke) and, for the read-only actions, fully offline/static
 * via the built-in demo catalogue. Any LLM key the user configures lives
 * only in their browser localStorage and is only ever sent to the endpoint
 * they typed in — never to this site's server.
 */
(function (global) {
  "use strict";

  // Demo catalogue (mirrors server.py PRODUCTS — keep in sync).
  var PRODUCTS = [
    { id: "kopi-tubruk", name: "Kopi Tubruk", price_idr: 15000, desc: "Robusta Palembang, gula aren, diseduh tubruk." },
    { id: "es-kopi-susu", name: "Es Kopi Susu Gula Aren", price_idr: 18000, desc: "Espresso, susu segar, gula aren." },
    { id: "kopi-v60", name: "Kopi V60 Arabika", price_idr: 25000, desc: "Arabika Gayo, pour-over V60." },
    { id: "matcha-latte", name: "Matcha Latte", price_idr: 22000, desc: "Matcha, susu segar, sedikit manis." },
    { id: "roti-bakar", name: "Roti Bakar Coklat Keju", price_idr: 12000, desc: "Roti bakar coklat-keju, teman kopi." },
    { id: "pisang-goreng", name: "Pisang Goreng", price_idr: 10000, desc: "Pisang goreng gula aren." }
  ];
  var STORE = { name: "Kopi Kita (demo)", hours: "07:00-22:00 WIB setiap hari", location: "Jl. Demo No. 1, Palembang (demo)", delivery: "Demo only — no real delivery.", payment: "No payment — demo orders only." };

  var manifest = null;
  var orders = [];

  function findProduct(id) { return PRODUCTS.find(function (p) { return p.id === id; }); }

  // Local (offline) implementations of the read-only / demo actions.
  function localInvoke(action, input) {
    input = input || {};
    if (action === "search_products") {
      var q = String(input.query || "").toLowerCase();
      return PRODUCTS.filter(function (p) { return !q || (p.name + " " + p.desc).toLowerCase().includes(q); });
    }
    if (action === "get_product") {
      var p = findProduct(input.id);
      if (!p) throw new Error("unknown product id: " + input.id);
      return p;
    }
    if (action === "get_store_info") return STORE;
    if (action === "create_order") {
      var items = input.items || [];
      if (!items.length) throw new Error("create_order needs at least one item");
      var total = 0;
      var lines = items.map(function (it) {
        var p = findProduct(it.id);
        if (!p) throw new Error("unknown product id: " + it.id);
        total += p.price_idr * (it.qty || 1);
        return { id: p.id, name: p.name, qty: it.qty || 1, price_idr: p.price_idr };
      });
      var order = { order_id: "DEMO-" + (1000 + orders.length), items: lines, total_idr: total, status: "demo — no payment, no fulfilment" };
      orders.push(order);
      return order;
    }
    throw new Error("unknown action: " + action);
  }

  // Same trust checks as server.py score_trust() — keep the lists in sync.
  function scoreManifest(doc, baseUrl) {
    var checks = [];
    function add(name, pass, detail) { checks.push({ name: name, pass: !!pass, detail: detail || "" }); }
    add("reachable", true, "manifest fetched");
    add("valid_json", typeof doc === "object" && doc !== null, "parsed as JSON object");
    var net = (doc && typeof doc.network === "object" && doc.network) || doc || {};
    add("has_name_and_description", !!(net.name && net.description), net.name || "");
    add("has_version", !!(net.version || doc.version), net.version || doc.version || "");
    var agents = doc.agents || (net.agents) || [];
    add("has_agents", Array.isArray(agents) && agents.length > 0, agents.length + " agent(s)");
    var actions = doc.actions || [];
    add("actions_documented", Array.isArray(actions) && actions.length > 0 && actions.every(function (a) { return a.name && a.description; }), actions.length + " action(s)");
    add("uses_https_or_local", !baseUrl || baseUrl.indexOf("https://") === 0 || baseUrl.indexOf("http://localhost") === 0 || baseUrl.indexOf("http://127.0.0.1") === 0, baseUrl || "");
    add("has_owner_or_contact", !!(net.owner || doc.owner), "");
    add("has_runtime", !!(net.runtime || doc.runtime), net.runtime || doc.runtime || "");
    add("has_discovery_files", !!(net.discovery || doc.discovery || doc.network), "");
    var weights = { reachable: 10, valid_json: 10, has_name_and_description: 10, has_version: 5, has_agents: 15, actions_documented: 10, uses_https_or_local: 10, has_owner_or_contact: 10, has_runtime: 10, has_discovery_files: 10 };
    var score = checks.reduce(function (s, c) { return s + (c.pass ? weights[c.name] : 0); }, 0);
    var grade = score >= 90 ? "A" : score >= 75 ? "B" : score >= 60 ? "C" : score >= 40 ? "D" : "F";
    return { score: score, grade: grade, checks: checks, name: net.name || "", version: net.version || doc.version || "", agents: agents.length, actions: actions.length };
  }

  async function fetchManifest(url) {
    var res = await fetch(url, { headers: { Accept: "application/json" } });
    if (!res.ok) throw new Error("HTTP " + res.status + " fetching " + url);
    return res.json();
  }

  var Agentify = {
    version: "1.0.0",
    products: PRODUCTS,
    store: STORE,

    async load(manifestUrl) {
      manifest = await fetchManifest(manifestUrl || "/agent-network.json");
      return manifest;
    },
    manifest: function () { return manifest; },

    actions: function () { return (manifest && manifest.actions) || []; },

    // Prefer the server API (shared order log); fall back to local rules.
    async invoke(action, input) {
      try {
        var res = await fetch("/api/invoke", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ action: action, input: input || {} })
        });
        if (res.ok) { var data = await res.json(); return data.result; }
      } catch (e) { /* offline/static hosting — fall through to local */ }
      return localInvoke(action, input);
    },

    // Trust-check any agentic site from the browser. Tries its
    // /agent-network.json first, then /.well-known/agent.json.
    async checkTrust(siteUrl) {
      var base = siteUrl.replace(/\/$/, "");
      var tried = [];
      var lastErr = null;
      for (var i = 0; i < ["/agent-network.json", "/.well-known/agent.json"].length; i++) {
        var url = base + ["/agent-network.json", "/.well-known/agent.json"][i];
        tried.push(url);
        try {
          var doc = await fetchManifest(url);
          var result = scoreManifest(doc, base);
          result.url = siteUrl; result.manifest_url = url;
          return result;
        } catch (e) { lastErr = e; }
      }
      return { score: 0, grade: "F", url: siteUrl, tried: tried,
        error: String(lastErr && lastErr.message || lastErr),
        checks: [{ name: "reachable", pass: false, detail: "no manifest found (tried " + tried.join(", ") + ")" }] };
    },

    // BYO LLM config: stored ONLY in this browser, never sent to our server.
    llmConfig: function () {
      try { return JSON.parse(localStorage.getItem("agentify_llm") || "null"); } catch (e) { return null; }
    },
    setLlmConfig: function (cfg) {
      if (!cfg) localStorage.removeItem("agentify_llm");
      else localStorage.setItem("agentify_llm", JSON.stringify(cfg));
    },

    // Rule-based shopkeeper. If a BYO LLM is configured it is tried first
    // (browser -> user endpoint directly); any failure falls back to rules.
    async chat(message) {
      var cfg = this.llmConfig();
      if (cfg && cfg.endpoint) {
        try {
          var res = await fetch(cfg.endpoint, {
            method: "POST",
            headers: Object.assign({ "Content-Type": "application/json" }, cfg.api_key ? { Authorization: "Bearer " + cfg.api_key } : {}),
            body: JSON.stringify({ model: cfg.model || "", messages: [{ role: "user", content: message }] })
          });
          if (res.ok) {
            var data = await res.json();
            var text = data.choices && data.choices[0] && data.choices[0].message && data.choices[0].message.content;
            if (text) return { reply: text, via: "byo-llm" };
          }
        } catch (e) { /* fall through to local rules */ }
      }
      var m = message.toLowerCase();
      if (/(jam|buka|tutup|lokasi|alamat|antar|delivery)/.test(m)) {
        var s = await this.invoke("get_store_info");
        return { reply: s.name + " — buka " + s.hours + ". " + s.location + " " + s.delivery + " " + s.payment, via: "local-rules" };
      }
      if (/pesan|order|beli/.test(m)) {
        var found = PRODUCTS.filter(function (p) { return m.includes(p.id.replace(/-/g, " ")) || m.includes(p.name.toLowerCase()); });
        if (!found.length) return { reply: "Mau pesan apa? Menu: " + PRODUCTS.map(function (p) { return p.name + " (Rp" + p.price_idr + ")"; }).join(", ") + ". Contoh: 'pesan es kopi susu'.", via: "local-rules" };
        var order = await this.invoke("create_order", { items: found.map(function (p) { return { id: p.id, qty: 1 }; }) });
        return { reply: "Demo order " + order.order_id + " dibuat: " + order.items.map(function (i) { return i.name; }).join(", ") + ". Total Rp" + order.total_idr + ". " + order.status + ".", via: "local-rules" };
      }
      var q = message.replace(/^(cari|search|menu|ada|apa)\s*/i, "");
      var results = await this.invoke("search_products", { query: q });
      if (results.length) return { reply: "Ketemu: " + results.map(function (p) { return p.name + " Rp" + p.price_idr; }).join(", ") + ".", via: "local-rules" };
      return { reply: "Menu kami: " + PRODUCTS.map(function (p) { return p.name + " Rp" + p.price_idr; }).join(", ") + ". Tanya jam buka, atau pesan langsung, mis. 'pesan kopi tubruk'.", via: "local-rules" };
    }
  };

  global.Agentify = Agentify;
})(typeof window !== "undefined" ? window : globalThis);
