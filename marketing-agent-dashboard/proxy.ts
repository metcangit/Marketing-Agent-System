import { NextRequest, NextResponse } from "next/server";

export function proxy(request: NextRequest) {
  const hasSession = Boolean(request.cookies.get("saas_session")?.value);
  const isLogin = request.nextUrl.pathname === "/login";
  const isPublicApi = request.nextUrl.pathname === "/api/auth/login";
  if (!hasSession && !isLogin && !isPublicApi) {
    return NextResponse.redirect(new URL("/login", request.url));
  }
  if (hasSession && isLogin) {
    return NextResponse.redirect(new URL("/websites", request.url));
  }
  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};
