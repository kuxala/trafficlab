import fs from "node:fs";
import type { IncomingMessage, ServerResponse } from "node:http";
import path from "node:path";
import react from "@vitejs/plugin-react";
import { defineConfig, type Plugin } from "vite";

const REPO = path.resolve(import.meta.dirname, "..");
const ROOTS = [path.join(REPO, "results"), path.join(REPO, "runs")]; // committed evidence wins over scratch
const TYPES: Record<string, string> = { ".json": "application/json", ".mp4": "video/mp4", ".html": "text/html" };

/** Serves /data/<run>/<file> straight from results/ or runs/, so the viewer needs no backend and no copy step. */
function serveRunFile(req: IncomingMessage, res: ServerResponse, next: () => void): void {
  const relative = decodeURIComponent((req.url ?? "").split("?")[0] ?? "");
  const file = ROOTS.map((root) => ({ root, full: path.join(root, relative) })).find(
    ({ root, full }) => full.startsWith(root + path.sep) && fs.existsSync(full) && fs.statSync(full).isFile(),
  );
  if (!file) {
    res.statusCode = 404;
    res.end("not found");
    return;
  }
  const size = fs.statSync(file.full).size;
  res.setHeader("Content-Type", TYPES[path.extname(file.full)] ?? "application/octet-stream");
  res.setHeader("Accept-Ranges", "bytes");
  const range = /^bytes=(\d*)-(\d*)$/.exec(req.headers.range ?? "");
  if (range) {
    const start = range[1] ? Number(range[1]) : 0;
    const end = range[2] ? Number(range[2]) : size - 1;
    res.statusCode = 206;
    res.setHeader("Content-Range", `bytes ${start}-${end}/${size}`);
    res.setHeader("Content-Length", end - start + 1);
    fs.createReadStream(file.full, { start, end }).pipe(res);
    return;
  }
  res.setHeader("Content-Length", size);
  if (req.method === "HEAD") {
    res.end();
    return;
  }
  fs.createReadStream(file.full).pipe(res);
  void next;
}

const runFiles: Plugin = {
  name: "trafficlab-run-files",
  configureServer: (server) => void server.middlewares.use("/data", serveRunFile),
  configurePreviewServer: (server) => void server.middlewares.use("/data", serveRunFile),
};

export default defineConfig({ plugins: [react(), runFiles], server: { port: 5173 } });
