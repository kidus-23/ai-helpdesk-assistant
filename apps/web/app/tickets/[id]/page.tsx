import { TicketOverview } from "@/components/TicketOverview";

export default async function TicketPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <TicketOverview ticketId={id} />;
}
