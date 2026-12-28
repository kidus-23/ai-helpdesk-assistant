import type { Metadata } from "next";
import { TicketQueue } from "@/components/TicketQueue";

export const metadata: Metadata = { title: "Tickets | Helpdesk Assistant" };

export default function TicketsPage() {
  return (
    <main id="main-content" className="hd-queue-page">
      <header className="hd-queue-heading">
        <h1 className="hd-title">Ticket queue</h1>
        <p className="hd-subtitle">
          Find your assigned work, spot urgent tickets, and check how current the records are.
        </p>
      </header>
      <TicketQueue full />
    </main>
  );
}
