/**
 * Jarvis TTS - Hardened Cloudflare Worker Gateway & Keep-Alive
 * Security & Privacy Features:
 * 1. Strict Path & Method Allowlist (blocks /.env, /.git, /docs, /admin scanners at edge)
 * 2. Constant-time API key check (APP_API_KEY) + backend secret forwarding (BACKEND_API_KEY)
 * 3. Strips origin-fingerprinting headers (x-render-origin-server, rndr-id, server)
 * 4. Respects private no-store Cache-Control (never caches private user conversations)
 * 5. Keep-Alive Cron: Pings Render /health every 10 minutes so free Render never sleeps
 *
 * Environment Variables (Cloudflare Worker Settings -> Variables & Secrets):
 * - RENDER_URL      (Required) e.g. https://jarvistts.onrender.com
 * - APP_API_KEY     (Recommended Secret) Required from your app (header: x-api-key / Bearer / ?key=)
 * - BACKEND_API_KEY (Recommended Secret) Must match API_KEY set on Render to block direct Render bypass
 */

const ALLOWED_PATHS = new Set(["/", "/health", "/api-info", "/audio", "/audio/stream", "/speak"]);

const SECURITY_HEADERS = {
  "X-Content-Type-Options": "nosniff",
  "X-Frame-Options": "DENY",
  "Referrer-Policy": "no-referrer",
};

function buildCorsHeaders(request, env) {
  const allowedOrigin = (env.ALLOWED_ORIGIN || "").trim();
  const reqOrigin = (request?.headers?.get("Origin") || "").trim();
  if (!allowedOrigin || !reqOrigin) {
    return {};
  }
  if (allowedOrigin === "*" || allowedOrigin.split(",").map((s) => s.trim()).includes(reqOrigin)) {
    return {
      "Access-Control-Allow-Origin": allowedOrigin === "*" ? "*" : reqOrigin,
      "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
      "Access-Control-Allow-Headers": "Content-Type, x-api-key, Authorization",
      "Vary": "Origin",
    };
  }
  return {};
}

function jsonResponse(data, status = 200, corsHeaders = {}) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      "Content-Type": "application/json",
      ...SECURITY_HEADERS,
      ...corsHeaders,
    },
  });
}

function getRenderBaseUrl(env) {
  const raw = (env.RENDER_URL || "").trim();
  return raw.replace(/\/+$/, "");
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

async function isAuthorized(request, url, env) {
  const expected = (env.APP_API_KEY || "").trim();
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

export default {
  async fetch(request, env, ctx) {
    const corsHeaders = buildCorsHeaders(request, env);

    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: { ...SECURITY_HEADERS, ...corsHeaders } });
    }

    if (request.method !== "GET" && request.method !== "POST") {
      return jsonResponse({ error: "Method not allowed" }, 405, corsHeaders);
    }

    const renderBase = getRenderBaseUrl(env);
    if (!renderBase) {
      return jsonResponse({ error: "Gateway configuration error" }, 500, corsHeaders);
    }

    const url = new URL(request.url);

    // Public health check on Worker itself (never exposes renderBase URL or secret values)
    if (url.pathname === "/worker-health") {
      return jsonResponse(
        {
          status: "ok",
          gateway: "cloudflare-worker",
          backend_auth_configured: Boolean((env.BACKEND_API_KEY || "").trim()),
          app_auth_configured: Boolean((env.APP_API_KEY || "").trim()),
        },
        200,
        corsHeaders
      );
    }

    // Block scanners/probes on unknown paths at the edge
    if (!ALLOWED_PATHS.has(url.pathname)) {
      return jsonResponse({ error: "Not found" }, 404, corsHeaders);
    }

    // Protect all TTS endpoints with APP_API_KEY if configured
    if (
      (url.pathname === "/audio" || url.pathname === "/audio/stream" || url.pathname === "/speak") &&
      !(await isAuthorized(request, url, env))
    ) {
      return jsonResponse({ error: "Unauthorized" }, 401, corsHeaders);
    }

    // Normalize upstream URL and strip ?key= so secret keys are never forwarded in URL query strings
    const upstreamUrl = new URL(`${renderBase}${url.pathname}${url.search}`);
    upstreamUrl.searchParams.delete("key");

    const cache = caches.default;
    const isGetAudio =
      request.method === "GET" && (url.pathname === "/audio" || url.pathname === "/speak");
    const cacheKey = new Request(upstreamUrl.toString(), { method: "GET" });

    if (isGetAudio) {
      const cached = await cache.match(cacheKey);
      if (cached) {
        const hitHeaders = new Headers(cached.headers);
        stripOriginHeaders(hitHeaders);
        Object.entries(SECURITY_HEADERS).forEach(([k, v]) => hitHeaders.set(k, v));
        Object.entries(corsHeaders).forEach(([k, v]) => hitHeaders.set(k, v));
        hitHeaders.set("X-Cache", "HIT");
        return new Response(cached.body, { status: cached.status, headers: hitHeaders });
      }
    }

    const upstreamHeaders = new Headers();
    const contentType = request.headers.get("Content-Type");
    if (contentType) upstreamHeaders.set("Content-Type", contentType);
    const backendKey = (env.BACKEND_API_KEY || "").trim();
    if (backendKey) {
      upstreamHeaders.set("x-api-key", backendKey);
    }
    const clientIp = request.headers.get("CF-Connecting-IP");
    if (clientIp) {
      upstreamHeaders.set("CF-Connecting-IP", clientIp);
    }

    const upstreamInit = {
      method: request.method,
      headers: upstreamHeaders,
    };
    if (request.method === "POST") {
      upstreamInit.body = await request.arrayBuffer();
    }

    let upstreamRes;
    try {
      upstreamRes = await fetch(upstreamUrl.toString(), upstreamInit);
    } catch (_) {
      return jsonResponse({ error: "Upstream service temporarily unavailable" }, 502, corsHeaders);
    }

    const resHeaders = new Headers(upstreamRes.headers);
    stripOriginHeaders(resHeaders);
    Object.entries(SECURITY_HEADERS).forEach(([k, v]) => resHeaders.set(k, v));
    Object.entries(corsHeaders).forEach(([k, v]) => resHeaders.set(k, v));
    resHeaders.set("X-Cache", "MISS");

    const response = new Response(upstreamRes.body, {
      status: upstreamRes.status,
      headers: resHeaders,
    });

    // Only cache at edge if origin explicitly opted into public caching (prevents leaking private text)
    const cacheControl = (upstreamRes.headers.get("Cache-Control") || "").toLowerCase();
    if (isGetAudio && upstreamRes.ok && cacheControl.includes("public")) {
      ctx.waitUntil(cache.put(cacheKey, response.clone()));
    }

    return response;
  },

  // Cron Trigger: Runs every 10 minutes to keep primary backend + Render (KEEP_ALIVE_URLS) awake
  async scheduled(event, env, ctx) {
    const targets = new Set();
    const renderBase = getRenderBaseUrl(env);
    if (renderBase) targets.add(renderBase);

    const extraUrls = (env.KEEP_ALIVE_URLS || "")
      .split(",")
      .map((u) => u.trim().replace(/\/+$/, ""))
      .filter(Boolean);
    extraUrls.forEach((u) => targets.add(u));

    if (targets.size === 0) return;

    const headers = { "User-Agent": "JarvisTTS-Cloudflare-KeepAlive" };
    const backendKey = (env.BACKEND_API_KEY || "").trim();
    if (backendKey) {
      headers["x-api-key"] = backendKey;
    }

    ctx.waitUntil(
      Promise.allSettled(
        Array.from(targets).map((base) =>
          fetch(`${base}/health`, {
            method: "GET",
            headers,
          }).catch(() => null)
        )
      )
    );
  },
};
