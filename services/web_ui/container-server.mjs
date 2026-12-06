import { createServer } from "node:http";
import { readFile, stat } from "node:fs/promises";
import { resolve, sep } from "node:path";

const root = resolve("/app/dist");
const gateway = new URL(process.env.GATEWAY_URL || "http://gateway:8000");
if (gateway.protocol !== "http:" || gateway.hostname !== "gateway" || gateway.pathname !== "/") {
  throw new Error("GATEWAY_URL must target the internal gateway service");
}
const mime = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".png": "image/png", ".ico": "image/x-icon", ".woff2": "font/woff2" };

createServer(async (request, response) => {
  const url = new URL(request.url || "/", "http://localhost");
  if (url.pathname === "/health") {
    response.writeHead(200, { "Content-Type": "text/plain" });
    response.end("ok");
    return;
  }
  if (url.pathname === "/ready") {
    try {
      await stat(resolve(root, "index.html"));
      const result = await fetch(new URL("/health", gateway), { signal: AbortSignal.timeout(2000) });
      response.writeHead(result.ok ? 200 : 503);
    } catch { response.writeHead(503); }
    response.end();
    return;
  }
  if (url.pathname === "/api" || url.pathname.startsWith("/api/")) {
    try {
      const upstream = new URL(url.pathname.slice(4) + url.search || "/", gateway);
      const headers = { ...request.headers };
      delete headers.host;
      delete headers.connection;
      const body = ["GET", "HEAD"].includes(request.method) ? undefined : request;
      const result = await fetch(upstream, { method: request.method, headers, body, duplex: body ? "half" : undefined, redirect: "manual", signal: AbortSignal.timeout(300000) });
      const outgoing = Object.fromEntries(result.headers);
      delete outgoing["transfer-encoding"];
      response.writeHead(result.status, outgoing);
      if (result.body) for await (const chunk of result.body) response.write(chunk);
      response.end();
    } catch {
      response.writeHead(502, { "Content-Type": "application/json" });
      response.end('{"error":"gateway_unavailable"}');
    }
    return;
  }
  if (!["GET", "HEAD"].includes(request.method)) {
    response.writeHead(405); response.end(); return;
  }
  let path;
  try { path = decodeURIComponent(url.pathname); } catch { response.writeHead(400); response.end(); return; }
  const file = resolve(root, "." + path);
  if (file !== root && !file.startsWith(root + sep)) { response.writeHead(403); response.end(); return; }
  let selected = file;
  try { if (!(await stat(file)).isFile()) selected = resolve(root, "index.html"); }
  catch { selected = resolve(root, "index.html"); }
  try {
    const content = await readFile(selected);
    const extension = selected.slice(selected.lastIndexOf("."));
    response.writeHead(200, { "Content-Type": mime[extension] || "application/octet-stream", "Cache-Control": selected.endsWith("index.html") ? "no-store" : "public, max-age=3600" });
    response.end(request.method === "HEAD" ? undefined : content);
  } catch { response.writeHead(404); response.end(); }
}).listen(Number(process.env.PORT || 8080), "0.0.0.0");
