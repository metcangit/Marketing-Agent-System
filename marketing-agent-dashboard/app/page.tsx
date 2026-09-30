import { redirect } from "next/navigation";
import { apiGet } from "@/lib/backend";

export default async function Home() {
  const user = await apiGet<{ role: string }>("/auth/me");
  redirect(["admin", "super_admin"].includes(user.role) ? "/admin/users" : "/websites");
}
