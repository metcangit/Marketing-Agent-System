import { NextRequest, NextResponse } from "next/server";
import { dashboardSessionCookie, embeddedSessionCookie, isTwitterEmbedTarget } from "@/lib/sessionCookies";

const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);

function isCrossOriginMutation(request: NextRequest) {
  if (SAFE_METHODS.has(request.method)) return false;

  const fetchSite = request.headers.get("sec-fetch-site");
  if (fetchSite) return fetchSite !== "same-origin" && fetchSite !== "none";

  const origin = request.headers.get("origin");
  const host = request.headers.get("host") ?? request.nextUrl.host;
  return origin !== null && URL.parse(origin)?.host !== host;
}

export function proxy(request: NextRequest) {
  if (isCrossOriginMutation(request)) {
    return NextResponse.json({ detail: "Cross-origin request denied" }, { status: 403 });
  }

  const { pathname, searchParams } = request.nextUrl;
  const isLogin = pathname === "/login";
  const next = searchParams.get("next");
  const embedded = /^\/websites\/\d+\/twitter$/.test(pathname) && searchParams.get("embed") === "1";
  const isTwitterApi = /^\/api\/websites\/\d+\/twitter-(?:agent|search|activities)(?:\/|$)/.test(pathname);
  const hasDashboardSession = Boolean(request.cookies.get(dashboardSessionCookie.name)?.value);
  const hasEmbeddedSession = Boolean(request.cookies.get(embeddedSessionCookie.name)?.value);
  const hasSession = hasDashboardSession || (hasEmbeddedSession && (
    embedded || isTwitterApi || pathname === "/api/auth/logout"
  ));
  const isPublicPage = ["/login", "/forgot-password", "/reset-password"].includes(
    pathname
  );
  const isPublicApi = [
    "/api/auth/login",
    "/api/auth/forgot-password",
    "/api/auth/reset-password",
  ].includes(pathname);
  if (!hasSession && !isPublicPage && !isPublicApi) {
    const login = new URL("/login", request.url);
    if (embedded) login.searchParams.set("next", pathname + "?embed=1");
    return NextResponse.redirect(login);
  }
  if (isLogin && hasDashboardSession && !isTwitterEmbedTarget(next)) {
    return NextResponse.redirect(new URL("/", request.url));
  }
  const requestHeaders = new Headers(request.headers);
  requestHeaders.delete("x-x-agent-embed");
  if (embedded) requestHeaders.set("x-x-agent-embed", "1");
  return NextResponse.next({ request: { headers: requestHeaders } });
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};
