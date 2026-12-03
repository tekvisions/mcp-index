"use strict";
let lib; try { lib = require("./lib"); } catch (e) { lib = require("../lib"); }

async function handler(req, res) {
  return lib.handle(req, res, async () => {
    if (req.method !== "POST") return { error: "Method not allowed", status: 405 };
    const body = await lib.readBody(req);
    const catalog = lib.loadCatalog();
    const base = lib.fallbackStack(catalog, body.prompt || body.q || "");
    if (base.error) return base;
    const raw = await lib.askGLM(
      "Pick at most 3 MCP servers from the catalog JSON only. Reply with JSON {\"slugs\":[\"...\"]}. Never name a server that is not in the catalog.",
      JSON.stringify({
        prompt: base.prompt,
        catalog: catalog.slice(0, 80).map((s) => ({ slug: s.slug, title: s.title, category: s.category, description: lib.text(s.description, 120) })),
      })
    );
    if (!raw) return base;
    let slugs = [];
    try { slugs = JSON.parse(String(raw).replace(/```json|```/g, "")).slugs || []; } catch (e) { return base; }
    const picks = lib.picksFromSlugs(catalog, slugs);
    if (!picks.length) return base;
    return Object.assign({}, base, { source: "fireworks", model: lib.fireworksModel(), picks });
  });
}

module.exports = handler;
module.exports.fallbackStack = lib.fallbackStack;
