import { NextRequest, NextResponse } from "next/server";

export function proxy(request: NextRequest) {
  const hasSession = Boolean(request.cookies.get("saas_session")?.value);
  const isLogin = request.nextUrl.pathname === "/login";
  const embedded = /^\/websites\/\d+\/twitter$/.test(request.nextUrl.pathname) && request.nextUrl.searchParams.get("embed") === "1";
  const isPublicPage = ["/login", "/forgot-password", "/reset-password"].includes(
    request.nextUrl.pathname
  );
  const isPublicApi = [
    "/api/auth/login",
    "/api/auth/forgot-password",
    "/api/auth/reset-password",
  ].includes(request.nextUrl.pathname);
  if (!hasSession && !isPublicPage && !isPublicApi) {
    const login = new URL("/login", request.url);
    if (embedded) login.searchParams.set("next", request.nextUrl.pathname + "?embed=1");
    return NextResponse.redirect(login);
  }
  if (hasSession && isLogin) {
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
