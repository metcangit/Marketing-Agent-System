import { prisma } from "@/lib/prisma";
import NewWebsiteForm from "./NewWebsiteForm";

export const dynamic = "force-dynamic";

export default async function NewWebsitePage() {
  const clients = await prisma.client.findMany({
    orderBy: { name: "asc" },
    select: { id: true, name: true },
  });

  return <NewWebsiteForm clients={clients} />;
}
