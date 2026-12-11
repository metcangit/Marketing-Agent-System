import type { Metadata } from "next";
import { cookies, headers } from "next/headers";
import Sidebar from "@/components/Sidebar";
import { dashboardSessionCookie } from "@/lib/sessionCookies";
import "./globals.css";

export const metadata: Metadata = {
  title: "Marketing Agent Dashboard",
  description: "Approvals and audit log for the marketing agent system",
};

export default async function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  const authenticated = Boolean((await cookies()).get(dashboardSessionCookie.name)?.value);
  const embedded = (await headers()).get("x-x-agent-embed") === "1";
  return (
    <html lang="en" className="dark" suppressHydrationWarning>
      <body className="overflow-hidden bg-[#0d0f12] text-neutral-100 antialiased">
        <div className="flex h-screen overflow-hidden bg-[#0d0f12]">
          {authenticated && !embedded ? <Sidebar /> : null}
          <main className={`h-screen min-w-0 flex-1 scroll-smooth overflow-y-auto ${embedded ? "p-4" : "px-5 py-6 sm:px-7 lg:px-10 lg:py-8"}`}>
            <div className="mx-auto w-full max-w-[1440px]">{children}</div>
          </main>
        </div>
      </body>
    </html>
  );
}
