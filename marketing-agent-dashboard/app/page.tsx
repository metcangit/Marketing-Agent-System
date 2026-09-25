import { redirect } from "next/navigation";
import { apiGet } from "@/lib/backend";

export default async function Home() {
  const user = await apiGet<{ role: string }>("/auth/me");
  redirect(user.role === "admin" ? "/admin/users" : "/websites");
}
