export default {
  async fetch(request, env) {
    const path = new URL(request.url);
    if (!path.pathname.startsWith("/api/")) return env.ASSETS.fetch(request);
    if (!env.API_ORIGIN)
      return Response.json(
        { detail: "Workspace API is not configured" },
        { status: 503 },
      );
    const upstream = new URL(env.API_ORIGIN);
    if (upstream.protocol !== "https:")
      return new Response("Invalid API configuration", { status: 503 });
    upstream.pathname = path.pathname;
    upstream.search = path.search;
    const forwarded = new Request(upstream, request);
    // Tells the backend who the visitor is, so limits apply to each person.
    forwarded.headers.delete("X-Client-IP");
    forwarded.headers.delete("X-Proxy-Secret");
    if (env.PROXY_SECRET) {
      forwarded.headers.set("X-Client-IP", request.headers.get("CF-Connecting-IP") || "");
      forwarded.headers.set("X-Proxy-Secret", env.PROXY_SECRET);
    }
    return fetch(forwarded, { redirect: "manual" });
  },
};
