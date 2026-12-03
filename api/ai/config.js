"use strict";
let lib; try { lib = require("./lib"); } catch (e) { lib = require("../lib"); }

async function handler(req, res) {
  return lib.handle(req, res, async () => {
    if (req.method !== "POST") return { error: "Method not allowed", status: 405 };
    const body = await lib.readBody(req);
    const slug = lib.text(body.slug, 300);
    if (!/^[a-z0-9-]{1,300}$/.test(slug)) return { error: "Invalid slug", status: 400 };
    const catalog = lib.loadCatalog();
    const server = catalog.find((s) => s.slug === slug);
    const base = lib.fallbackConfig(server, { client: body.client, note: body.note });
    if (base.error) return base;
    const raw = await lib.askGLM(
      "Explain how to add this one registry server. Reply with JSON {\"summary\":\"...\"} of at most 400 characters. Do not invent packages, URLs, or flags that are not in the record.",
      JSON.stringify({ server: base.server, install: base.install, client: base.client, note: base.note })
    );
    if (!raw) return base;
    let summary = "";
    try { summary = lib.text(JSON.parse(String(raw).replace(/```json|```/g, "")).summary, 400); } catch (e) { return base; }
    if (!summary) return base;
    return Object.assign({}, base, { source: "fireworks", model: lib.fireworksModel(), summary });
  });
}

module.exports = handler;
module.exports.fallbackConfig = lib.fallbackConfig;
