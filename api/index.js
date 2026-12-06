"use strict";
const search = require("./search");
const stack = require("./stack");
const config = require("./config");

function handlerFor(req) {
  let url;
  try { url = new URL(req.url || "/", "https://getmcpindex.com"); }
  catch (e) { return null; }
  const pathname = url.pathname.replace(/\/+$/, "") || "/";
  if (pathname === "/api/search") return search;
  if (pathname === "/api/ai/stack") return stack;
  if (pathname === "/api/ai/config") return config;
  const route = url.searchParams.get("mcp_route");
  if (route === "search") return search;
  if (route === "stack") return stack;
  if (route === "config") return config;
  return null;
}

module.exports = function (req, res) {
  const handler = handlerFor(req);
  if (!handler) {
    res.statusCode = 404;
    res.setHeader("content-type", "application/json; charset=utf-8");
    res.end(JSON.stringify({ error: "Not found" }));
    return;
  }
  return handler(req, res);
};
