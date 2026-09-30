import { NextRequest, NextResponse } from "next/server";

export function proxy(request: NextRequest) {
  const hasSession = Boolean(request.cookies.get("saas_session")?.value);
  const isLogin = request.nextUrl.pathname === "/login";
  const isPublicPage = ["/login", "/forgot-password", "/reset-password"].includes(
    request.nextUrl.pathname
  );
  const isPublicApi = [
    "/api/auth/login",
    "/api/auth/forgot-password",
    "/api/auth/reset-password",
  ].includes(request.nextUrl.pathname);
  if (!hasSession && !isPublicPage && !isPublicApi) {
    return NextResponse.redirect(new URL("/login", request.url));
  }
  if (hasSession && isLogin) {
    return NextResponse.redirect(new URL("/", request.url));
  }
  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};
