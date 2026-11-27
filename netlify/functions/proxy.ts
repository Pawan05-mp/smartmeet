/* ------------------------------------------------------------------ proxy.ts
   Netlify Function — forwards every /api/* request to the Python FastAPI
   backend at BACKEND_API_URL, keeping the backend host private.

   Deploy env vars required in Netlify Dashboard:
     BACKEND_API_URL = https://your-backend.onrender.com   (no trailing slash)

   Deployed at: /.netlify/functions/proxy
   Rewritten from /api/* via netlify.toml [[redirects]]
------------------------------------------------------------------ */
import type { Handler, HandlerEvent, HandlerContext } from "@netlify/functions";
import https from "https";
import http from "http";
import { URL } from "url";

const BACKEND = (process.env.BACKEND_API_URL ?? "").replace(/\/$/, "");

export const handler: Handler = async (event: HandlerEvent, _ctx: HandlerContext) => {
  if (!BACKEND) {
    return { statusCode: 503, body: JSON.stringify({ error: "BACKEND_API_URL is not configured." }) };
  }

  // Strip the /.netlify/functions/proxy prefix; keep /api/<rest>
  const rawPath = event.path.replace(/^\/.netlify\/functions\/proxy/, "") || "/";
  const targetUrl = new URL(`${BACKEND}${rawPath}${event.rawQuery ? "?" + event.rawQuery : ""}`);

  const isHttps = targetUrl.protocol === "https:";
  const transport = isHttps ? https : http;

  const reqOptions: http.RequestOptions = {
    hostname: targetUrl.hostname,
    port: targetUrl.port || (isHttps ? 443 : 80),
    path: targetUrl.pathname + targetUrl.search,
    method: event.httpMethod,
    headers: {
      ...(event.headers as Record<string, string>),
      host: targetUrl.hostname,
    },
  };

  return new Promise((resolve) => {
    const req = transport.request(reqOptions, (res) => {
      const chunks: Buffer[] = [];
      res.on("data", (chunk: Buffer) => chunks.push(chunk));
      res.on("end", () => {
        const body = Buffer.concat(chunks);
        const headers: Record<string, string> = {};
        for (const [k, v] of Object.entries(res.headers)) {
          if (Array.isArray(v)) headers[k] = v.join(", ");
          else if (v) headers[k] = v;
        }
        // Remove transfer-encoding so Netlify can re-send cleanly
        delete headers["transfer-encoding"];
        resolve({
          statusCode: res.statusCode ?? 200,
          headers,
          body: body.toString("base64"),
          isBase64Encoded: true,
        });
      });
    });

    req.on("error", (err) => {
      resolve({
        statusCode: 502,
        body: JSON.stringify({ error: `Backend unreachable: ${err.message}` }),
      });
    });

    if (event.body) {
      req.write(event.isBase64Encoded ? Buffer.from(event.body, "base64") : event.body);
    }
    req.end();
  });
};
