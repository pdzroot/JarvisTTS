/**
 * Jarvis TTS - Cloudflare Worker Gateway & Keep-Alive
 * Features:
 * 1. Edge Caching: Repeated audio requests return in ~20-50ms without hitting Render
 * 2. Keep-Alive Cron: Pings Render /health every 10 minutes so free Render never sleeps
 * 3. Security: Optional APP_API_KEY verification + CORS support for all apps
 *
 * Environment Variables (set in Cloudflare Worker Settings -> Variables & Secrets):
 * - RENDER_URL      (Required) e.g. https://jarvis-tts-api.onrender.com
 * - APP_API_KEY     (Optional) Secret key required from your app (header: x-api-key or ?key=)
 * - BACKEND_API_KEY (Optional) Must match API_KEY set on Render if you enabled it there
 */

const CORS_HEADERS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type, x-api-key",
};

function jsonResponse(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      "Content-Type": "application/json",
      ...CORS_HEADERS,
    },
  });
}

function getRenderBaseUrl(env) {
  const raw = (env.RENDER_URL || "").trim();
  return raw.replace(/\/+$/, "");
}

function isAuthorized(request, url, env) {
  const expected = (env.APP_API_KEY || "").trim();
  if (!expected) return true;
  const provided = (
    request.headers.get("x-api-key") ||
    url.searchParams.get("key") ||
    ""
  ).trim();
  return provided === expected;
}

export default {
  async fetch(request, env, ctx) {
    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: CORS_HEADERS });
    }

    const renderBase = getRenderBaseUrl(env);
    if (!renderBase) {
      return jsonResponse(
        { error: "RENDER_URL environment variable is not configured in Cloudflare Worker." },
        500
      );
    }

    const url = new URL(request.url);

    // Public health check on Worker itself
    if (url.pathname === "/worker-health") {
      return jsonResponse({ status: "ok", gateway: "cloudflare-worker" });
    }

    // API Key check for TTS endpoints (skip for root info & /health if desired, or protect /audio & /speak)
    if ((url.pathname === "/audio" || url.pathname === "/audio/stream" || url.pathname === "/speak") && !isAuthorized(request, url, env)) {
      return jsonResponse({ error: "Unauthorized: Invalid or missing API key" }, 401);
    }

    // Normalize upstream URL (remove ?key= before sending/caching so cache keys stay clean)
    const upstreamUrl = new URL(`${renderBase}${url.pathname}${url.search}`);
    upstreamUrl.searchParams.delete("key");

    const isCacheableAudio =
      request.method === "GET" && (url.pathname === "/audio" || url.pathname === "/speak");

    const cache = caches.default;
    const cacheKey = new Request(upstreamUrl.toString(), { method: "GET" });

    if (isCacheableAudio) {
      const cached = await cache.match(cacheKey);
      if (cached) {
        const hitHeaders = new Headers(cached.headers);
        Object.entries(CORS_HEADERS).forEach(([k, v]) => hitHeaders.set(k, v));
        hitHeaders.set("X-Cache", "HIT");
        return new Response(cached.body, { status: cached.status, headers: hitHeaders });
      }
    }

    // Forward request to Render
    const upstreamHeaders = new Headers();
    const contentType = request.headers.get("Content-Type");
    if (contentType) upstreamHeaders.set("Content-Type", contentType);
    if (env.BACKEND_API_KEY) {
      upstreamHeaders.set("x-api-key", env.BACKEND_API_KEY);
    }

    const upstreamInit = {
      method: request.method,
      headers: upstreamHeaders,
    };
    if (request.method !== "GET" && request.method !== "HEAD") {
      upstreamInit.body = await request.arrayBuffer();
    }

    let upstreamRes;
    try {
      upstreamRes = await fetch(upstreamUrl.toString(), upstreamInit);
    } catch (err) {
      return jsonResponse({ error: `Failed to reach Render backend: ${err.message}` }, 502);
    }

    const resHeaders = new Headers(upstreamRes.headers);
    Object.entries(CORS_HEADERS).forEach(([k, v]) => resHeaders.set(k, v));
    resHeaders.set("X-Cache", "MISS");

    const response = new Response(upstreamRes.body, {
      status: upstreamRes.status,
      headers: resHeaders,
    });

    // Save successful audio response into Cloudflare Edge Cache (24 hours)
    if (isCacheableAudio && upstreamRes.ok) {
      const toCache = response.clone();
      ctx.waitUntil(cache.put(cacheKey, toCache));
    }

    return response;
  },

  // Cron Trigger: Runs every 10 minutes to keep Render awake (prevents 15-min idle sleep)
  async scheduled(event, env, ctx) {
    const renderBase = getRenderBaseUrl(env);
    if (!renderBase) return;

    ctx.waitUntil(
      fetch(`${renderBase}/health`, {
        method: "GET",
        headers: { "User-Agent": "JarvisTTS-Cloudflare-KeepAlive" },
      }).catch(() => null)
    );
  },
};
