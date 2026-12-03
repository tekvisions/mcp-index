"use strict";
const lib = require("./lib");

async function handler(req, res) {
  const url = new URL(req.url || "/", "https://getmcpindex.com");
  return lib.handle(req, res, async () => {
    if (req.method !== "GET" && req.method !== "HEAD") return { error: "Method not allowed", status: 405 };
    return lib.searchCatalog(lib.loadCatalog(), url.searchParams.get("q") || "", url.searchParams.get("limit"));
  });
}

module.exports = handler;
module.exports.searchCatalog = lib.searchCatalog;
