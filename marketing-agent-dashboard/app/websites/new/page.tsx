import { apiGet } from "@/lib/backend";
import type { ClientSummary } from "@/lib/apiTypes";
import NewWebsiteForm from "./NewWebsiteForm";

export const dynamic = "force-dynamic";

export default async function NewWebsitePage() {
  const clients = await apiGet<ClientSummary[]>("/clients");

  return <NewWebsiteForm clients={clients} />;
}
