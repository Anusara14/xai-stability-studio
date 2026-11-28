// Pages serves the session guide itself. The studio runs on the facilitator's laptop.
export default {
  async fetch(request, env) {
    const url = new URL(request.url)
    if (url.pathname === "/sample_patients.csv") return env.ASSETS.fetch(request)
    if (["/session", "/session/", "/session.html"].includes(url.pathname)) {
      const guide = await env.ASSETS.fetch(new URL("/guide.txt", request.url))
      return new Response(guide.body, { headers: { "Content-Type": "text/html; charset=utf-8" } })
    }
    if (env.SESSION_ORIGIN && Date.now() < Number(env.SESSION_END)) {
      const origin = new URL(env.SESSION_ORIGIN)
      url.protocol = origin.protocol
      url.host = origin.host
      try {
        const upstream = new Request(url, request)
        upstream.headers.delete("cookie")
        upstream.headers.delete("authorization")
        const response = await fetch(upstream, { redirect: "manual", cache: "no-store" })
        if (![502, 503, 504, 530].includes(response.status)) {
          return response
        }
      } catch {
        // A closed tunnel also raises a network error.
      }
    }
    const headers = { "Cache-Control": "no-store", "Retry-After": "60" }
    if (url.pathname.startsWith("/api/")) {
      return Response.json({ detail: "The session is offline. Please contact your host." }, { status: 503, headers })
    }
    const guide = await env.ASSETS.fetch(new URL("/guide.txt", request.url))
    return new Response(guide.body, { status: 503, headers: { ...headers, "Content-Type": "text/html; charset=utf-8" } })
  },
}
