/**
 * Jarvis TTS - Cloudflare Worker (Service Worker Format for Cloudflare Dashboard)
 * Works directly in Cloudflare Dashboard's default "Hello world" Worker editor
 * (No "export default" syntax, avoids Unexpected token 'export' error).
 */

const DEFAULT_RENDER_URL = "https://jarvistts.onrender.com";

const CORS_HEADERS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type, x-api-key",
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
    headers: { "Content-Type": "application/json", ...CORS_HEADERS },
  });
}

function isAuthorized(request, url) {
  const expected = getEnvVar("APP_API_KEY", "");
  if (!expected) return true;
  const provided = (
    request.headers.get("x-api-key") ||
    url.searchParams.get("key") ||
    ""
  ).trim();
  return provided === expected;
}

async function handleRequest(request, event) {
  if (request.method === "OPTIONS") {
    return new Response(null, { status: 204, headers: CORS_HEADERS });
  }

  const renderBase = getRenderBaseUrl();
  const url = new URL(request.url);

  if (url.pathname === "/worker-health") {
    return jsonResponse({
      status: "ok",
      gateway: "cloudflare-service-worker",
      render_url: renderBase,
    });
  }

  if ((url.pathname === "/audio" || url.pathname === "/speak") && !isAuthorized(request, url)) {
    return jsonResponse({ error: "Unauthorized: Invalid or missing API key" }, 401);
  }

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

  const upstreamHeaders = new Headers();
  const contentType = request.headers.get("Content-Type");
  if (contentType) upstreamHeaders.set("Content-Type", contentType);
  const backendKey = getEnvVar("BACKEND_API_KEY", "");
  if (backendKey) upstreamHeaders.set("x-api-key", backendKey);

  const upstreamInit = { method: request.method, headers: upstreamHeaders };
  if (request.method !== "GET" && request.method !== "HEAD") {
    upstreamInit.body = await request.arrayBuffer();
  }

  let upstreamRes;
  try {
    upstreamRes = await fetch(upstreamUrl.toString(), upstreamInit);
  } catch (err) {
    return jsonResponse({ error: `Failed to reach Render: ${err.message}` }, 502);
  }

  const resHeaders = new Headers(upstreamRes.headers);
  Object.entries(CORS_HEADERS).forEach(([k, v]) => resHeaders.set(k, v));
  resHeaders.set("X-Cache", "MISS");

  const response = new Response(upstreamRes.body, {
    status: upstreamRes.status,
    headers: resHeaders,
  });

  if (isCacheableAudio && upstreamRes.ok) {
    event.waitUntil(cache.put(cacheKey, response.clone()));
  }

  return response;
}

addEventListener("fetch", (event) => {
  event.respondWith(handleRequest(event.request, event));
});

addEventListener("scheduled", (event) => {
  const renderBase = getRenderBaseUrl();
  event.waitUntil(
    fetch(`${renderBase}/health`, {
      method: "GET",
      headers: { "User-Agent": "JarvisTTS-Cloudflare-KeepAlive" },
    }).catch(() => null)
  );
});
