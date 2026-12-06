/**
 * Jarvis TTS - Hardened Cloudflare Worker (Service Worker Format for Dashboard Editor)
 * Security & Privacy Features:
 * 1. Strict Path & Method Allowlist (blocks /.env, /.git, /docs, /admin scanners at edge)
 * 2. Constant-time API key check (APP_API_KEY) + backend secret forwarding (BACKEND_API_KEY)
 * 3. Never leaks RENDER_URL or internal error messages
 * 4. Respects private no-store Cache-Control (never caches private user conversations)
 */

const DEFAULT_RENDER_URL = "https://aihelpagent-geniustts.hf.space";
const ALLOWED_PATHS = new Set(["/", "/health", "/api-info", "/audio", "/audio/stream", "/speak"]);

const SECURITY_HEADERS = {
  "X-Content-Type-Options": "nosniff",
  "X-Frame-Options": "DENY",
  "Referrer-Policy": "no-referrer",
};

const CORS_HEADERS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type, x-api-key, Authorization",
};

function getEnvVar(name, fallback = "") {
  try {
    if (typeof globalThis !== "undefined" && globalThis[name]) {
      return String(globalThis[name]).trim();
    }
  } catch (_) {}
  return fallback;
}

function getRenderBaseUrl() {
  return getEnvVar("RENDER_URL", DEFAULT_RENDER_URL).replace(/\/+$/, "");
}

function jsonResponse(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      "Content-Type": "application/json",
      ...SECURITY_HEADERS,
      ...CORS_HEADERS,
    },
  });
}

async function timingSafeEqual(a, b) {
  const enc = new TextEncoder();
  const [hashA, hashB] = await Promise.all([
    crypto.subtle.digest("SHA-256", enc.encode(a)),
    crypto.subtle.digest("SHA-256", enc.encode(b)),
  ]);
  const bytesA = new Uint8Array(hashA);
  const bytesB = new Uint8Array(hashB);
  let diff = 0;
  for (let i = 0; i < bytesA.length; i++) {
    diff |= bytesA[i] ^ bytesB[i];
  }
  return diff === 0;
}

function extractBearer(authHeader) {
  if (authHeader && authHeader.toLowerCase().startsWith("bearer ")) {
    return authHeader.slice(7).trim();
  }
  return "";
}

async function isAuthorized(request, url) {
  const expected = getEnvVar("APP_API_KEY", "");
  if (!expected) return true;
  const provided = (
    request.headers.get("x-api-key") ||
    extractBearer(request.headers.get("Authorization")) ||
    url.searchParams.get("key") ||
    ""
  ).trim();
  if (!provided) return false;
  return timingSafeEqual(provided, expected);
}

function stripOriginHeaders(headers) {
  headers.delete("server");
  headers.delete("x-render-origin-server");
  headers.delete("rndr-id");
  headers.delete("x-powered-by");
}

async function handleRequest(request, event) {
  if (request.method === "OPTIONS") {
    return new Response(null, { status: 204, headers: { ...SECURITY_HEADERS, ...CORS_HEADERS } });
  }

  if (request.method !== "GET" && request.method !== "POST") {
    return jsonResponse({ error: "Method not allowed" }, 405);
  }

  const renderBase = getRenderBaseUrl();
  const url = new URL(request.url);

  if (url.pathname === "/worker-health") {
    return jsonResponse({
      status: "ok",
      gateway: "cloudflare-service-worker",
    });
  }

  if (!ALLOWED_PATHS.has(url.pathname)) {
    return jsonResponse({ error: "Not found" }, 404);
  }

  if (
    (url.pathname === "/audio" || url.pathname === "/audio/stream" || url.pathname === "/speak") &&
    !(await isAuthorized(request, url))
  ) {
    return jsonResponse({ error: "Unauthorized" }, 401);
  }

  const upstreamUrl = new URL(`${renderBase}${url.pathname}${url.search}`);
  upstreamUrl.searchParams.delete("key");

  const isGetAudio =
    request.method === "GET" && (url.pathname === "/audio" || url.pathname === "/speak");

  const cache = caches.default;
  const cacheKey = new Request(upstreamUrl.toString(), { method: "GET" });

  if (isGetAudio) {
    const cached = await cache.match(cacheKey);
    if (cached) {
      const hitHeaders = new Headers(cached.headers);
      stripOriginHeaders(hitHeaders);
      Object.entries(SECURITY_HEADERS).forEach(([k, v]) => hitHeaders.set(k, v));
      Object.entries(CORS_HEADERS).forEach(([k, v]) => hitHeaders.set(k, v));
      hitHeaders.set("X-Cache", "HIT");
      return new Response(cached.body, { status: cached.status, headers: hitHeaders });
    }
  }

  const upstreamHeaders = new Headers();
  const contentType = request.headers.get("Content-Type");
  if (contentType) upstreamHeaders.set("Content-Type", contentType);
  const backendKey = getEnvVar("BACKEND_API_KEY", "");
  if (backendKey) upstreamHeaders.set("x-api-key", backendKey);
  const clientIp = request.headers.get("CF-Connecting-IP");
  if (clientIp) upstreamHeaders.set("CF-Connecting-IP", clientIp);

  const upstreamInit = { method: request.method, headers: upstreamHeaders };
  if (request.method === "POST") {
    upstreamInit.body = await request.arrayBuffer();
  }

  let upstreamRes;
  try {
    upstreamRes = await fetch(upstreamUrl.toString(), upstreamInit);
  } catch (_) {
    return jsonResponse({ error: "Upstream service temporarily unavailable" }, 502);
  }

  const resHeaders = new Headers(upstreamRes.headers);
  stripOriginHeaders(resHeaders);
  Object.entries(SECURITY_HEADERS).forEach(([k, v]) => resHeaders.set(k, v));
  Object.entries(CORS_HEADERS).forEach(([k, v]) => resHeaders.set(k, v));
  resHeaders.set("X-Cache", "MISS");

  const response = new Response(upstreamRes.body, {
    status: upstreamRes.status,
    headers: resHeaders,
  });

  const cacheControl = (upstreamRes.headers.get("Cache-Control") || "").toLowerCase();
  if (isGetAudio && upstreamRes.ok && cacheControl.includes("public")) {
    event.waitUntil(cache.put(cacheKey, response.clone()));
  }

  return response;
}

addEventListener("fetch", (event) => {
  event.respondWith(handleRequest(event.request, event));
});

addEventListener("scheduled", (event) => {
  const targets = new Set();
  const renderBase = getRenderBaseUrl();
  if (renderBase) targets.add(renderBase);

  const extraUrls = getEnvVar("KEEP_ALIVE_URLS", "https://jarvistts.onrender.com")
    .split(",")
    .map((u) => u.trim().replace(/\/+$/, ""))
    .filter(Boolean);
  extraUrls.forEach((u) => targets.add(u));

  const headers = { "User-Agent": "JarvisTTS-Cloudflare-KeepAlive" };
  const backendKey = getEnvVar("BACKEND_API_KEY", "");
  if (backendKey) headers["x-api-key"] = backendKey;

  event.waitUntil(
    Promise.allSettled(
      Array.from(targets).map((base) =>
        fetch(`${base}/health`, { method: "GET", headers }).catch(() => null)
      )
    )
  );
});
