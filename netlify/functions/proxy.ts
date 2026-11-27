/* ------------------------------------------------------------------ proxy.ts
   Netlify Function — forwards /api/* requests to the Python FastAPI backend
   at BACKEND_API_URL, keeping the backend host private.

   Deploy env vars required in Netlify Dashboard:
     BACKEND_API_URL = https://your-backend.onrender.com   (no trailing slash)

   Deployed at: /.netlify/functions/proxy
   Rewritten from /api/* via netlify.toml [[redirects]]
------------------------------------------------------------------ */
import type { Handler, HandlerEvent, HandlerContext, HandlerResponse } from "@netlify/functions";
import https from "https";
import http from "http";
import { URL } from "url";

const BACKEND = (process.env.BACKEND_API_URL ?? "").replace(/\/+$/, "").replace(/\/api$/, "");

export const handler: Handler = async (event: HandlerEvent, _ctx: HandlerContext): Promise<HandlerResponse> => {
  if (!BACKEND) {
    return {
      statusCode: 503,
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ detail: "BACKEND_API_URL is not configured in Netlify environment variables." }),
    };
  }

  // Normalize path so it always routes cleanly to /api/* on the backend
  let rawPath = event.path.replace(/^\/.netlify\/functions\/proxy/, "") || "/";
  rawPath = rawPath.replace(/^\/api/, "");
  if (!rawPath.startsWith("/")) {
    rawPath = "/" + rawPath;
  }
  const finalPath = "/api" + rawPath;

  const query = event.rawQuery ? `?${event.rawQuery}` : "";
  const targetUrl = new URL(`${BACKEND}${finalPath}${query}`);

  const isHttps = targetUrl.protocol === "https:";
  const transport = isHttps ? https : http;

  // Prepare outgoing body buffer
  let bodyBuffer: Buffer | undefined;
  if (event.body) {
    bodyBuffer = event.isBase64Encoded
      ? Buffer.from(event.body, "base64")
      : Buffer.from(event.body, "utf-8");
  }

  // Forward headers, recomputing content-length for accuracy
  const outgoingHeaders: Record<string, string> = {};
  for (const [k, v] of Object.entries(event.headers || {})) {
    const lk = k.toLowerCase();
    if (lk === "host" || lk === "content-length") continue;
    if (v) outgoingHeaders[k] = v;
  }
  outgoingHeaders["host"] = targetUrl.hostname;
  if (bodyBuffer) {
    outgoingHeaders["content-length"] = String(bodyBuffer.length);
  }

  const reqOptions: http.RequestOptions = {
    hostname: targetUrl.hostname,
    port: targetUrl.port || (isHttps ? 443 : 80),
    path: targetUrl.pathname + targetUrl.search,
    method: event.httpMethod,
    headers: outgoingHeaders,
  };

  return new Promise<HandlerResponse>((resolve) => {
    const req = transport.request(reqOptions, (res) => {
      const chunks: Buffer[] = [];
      res.on("data", (chunk: Buffer) => chunks.push(chunk));
      res.on("end", () => {
        const resBody = Buffer.concat(chunks);
        const resHeaders: Record<string, string> = {};
        for (const [k, v] of Object.entries(res.headers)) {
          if (Array.isArray(v)) resHeaders[k] = v.join(", ");
          else if (v) resHeaders[k] = v;
        }
        delete resHeaders["transfer-encoding"];

        // Follow backend redirects (e.g. trailing slash 307/308 redirects)
        if (
          res.statusCode &&
          [301, 302, 307, 308].includes(res.statusCode) &&
          res.headers.location
        ) {
          const redirectUrl = new URL(res.headers.location, targetUrl);
          const redirectTransport = redirectUrl.protocol === "https:" ? https : http;
          const redirectOptions: http.RequestOptions = {
            hostname: redirectUrl.hostname,
            port: redirectUrl.port || (redirectUrl.protocol === "https:" ? 443 : 80),
            path: redirectUrl.pathname + redirectUrl.search,
            method: event.httpMethod,
            headers: outgoingHeaders,
          };
          const redirReq = redirectTransport.request(redirectOptions, (redirRes) => {
            const redirChunks: Buffer[] = [];
            redirRes.on("data", (c: Buffer) => redirChunks.push(c));
            redirRes.on("end", () => {
              const finalBody = Buffer.concat(redirChunks);
              resolve({
                statusCode: redirRes.statusCode ?? 200,
                headers: { "content-type": redirRes.headers["content-type"] || "application/json" },
                body: finalBody.toString("utf-8"),
                isBase64Encoded: false,
              });
            });
          });
          if (bodyBuffer) redirReq.write(bodyBuffer);
          redirReq.end();
          return;
        }

        const contentType = (resHeaders["content-type"] || "").toLowerCase();
        const isBinary =
          contentType.includes("image") ||
          contentType.includes("audio") ||
          contentType.includes("video") ||
          contentType.includes("pdf") ||
          contentType.includes("octet-stream") ||
          contentType.includes("calendar");

        if (isBinary) {
          resolve({
            statusCode: res.statusCode ?? 200,
            headers: resHeaders,
            body: resBody.toString("base64"),
            isBase64Encoded: true,
          });
        } else {
          resolve({
            statusCode: res.statusCode ?? 200,
            headers: resHeaders,
            body: resBody.toString("utf-8"),
            isBase64Encoded: false,
          });
        }
      });
    });

    req.on("error", (err) => {
      resolve({
        statusCode: 502,
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ detail: `Backend unreachable: ${err.message}` }),
      });
    });

    if (bodyBuffer) {
      req.write(bodyBuffer);
    }
    req.end();
  });
};
