import type { Metadata } from "next";
import Sidebar from "@/components/Sidebar";
import "./globals.css";

export const metadata: Metadata = {
  title: "Marketing Agent Dashboard",
  description: "Approvals and audit log for the marketing agent system",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className="overflow-hidden bg-white text-neutral-900 antialiased dark:bg-[#121212] dark:text-neutral-100">
        <div className="flex h-screen overflow-hidden">
          <Sidebar />
          <main className="h-screen flex-1 overflow-y-auto p-8">{children}</main>
        </div>
      </body>
    </html>
  );
}
