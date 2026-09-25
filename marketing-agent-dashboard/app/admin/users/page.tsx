import { apiGet } from "@/lib/backend";
import CreateUserForm from "./CreateUserForm";

interface AdminUser {
  id: number;
  email: string;
  full_name: string;
  role: string;
  tenant_schema: string | null;
  is_active: boolean;
  created_at: string;
}

export const dynamic = "force-dynamic";

export default async function AdminUsersPage() {
  const users = await apiGet<AdminUser[]>("/admin/users");
  return (
    <div>
      <h1 className="text-lg font-semibold text-white">Users</h1>
      <p className="mt-1 text-sm text-neutral-400">Create an account and isolated database schema in one step.</p>
      <div className="mt-7"><CreateUserForm /></div>
      <div className="mt-8 overflow-x-auto border border-neutral-800">
        <table className="min-w-full divide-y divide-neutral-800 text-sm">
          <thead className="bg-[#111316] text-left text-xs text-neutral-500"><tr><th className="px-4 py-3">User</th><th className="px-4 py-3">Role</th><th className="px-4 py-3">Schema</th><th className="px-4 py-3">Created</th></tr></thead>
          <tbody className="divide-y divide-neutral-800">
            {users.map((user) => <tr key={user.id}><td className="px-4 py-3"><div className="font-medium text-white">{user.full_name}</div><div className="text-xs text-neutral-500">{user.email}</div></td><td className="px-4 py-3 text-neutral-300">{user.role}</td><td className="px-4 py-3 font-mono text-xs text-neutral-400">{user.tenant_schema ?? "public control plane"}</td><td className="px-4 py-3 text-neutral-400">{new Date(user.created_at).toLocaleString()}</td></tr>)}
          </tbody>
        </table>
      </div>
    </div>
  );
}
