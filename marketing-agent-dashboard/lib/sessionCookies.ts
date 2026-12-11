import type { NextRequest } from "next/server";

const sessionCookieOptions = { httpOnly: true, path: "/" } as const;

export const dashboardSessionCookie = {
  ...sessionCookieOptions,
  name: "saas_session",
  sameSite: "lax",
  secure: process.env.NODE_ENV === "production",
} as const;

export const embeddedSessionCookie = {
  ...sessionCookieOptions,
  name: "__Host-saas_embed_session",
  sameSite: "none",
  secure: true,
  partitioned: true,
} as const;

export function getSessionToken(cookies: Pick<NextRequest["cookies"], "get">) {
  return cookies.get(dashboardSessionCookie.name)?.value
    || cookies.get(embeddedSessionCookie.name)?.value;
}

export function isTwitterEmbedTarget(target: string | null): target is string {
  return target !== null && /^\/websites\/\d+\/twitter\?embed=1$/.test(target);
}
