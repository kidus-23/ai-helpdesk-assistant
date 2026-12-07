import { TicketQueue } from "@/components/TicketQueue";

export default function TicketsPage() {
  return (
    <main id="main-content" className="hd-workspace">
      <TicketQueue />
      <section className="hd-canvas">
        <p className="hd-eyebrow">Assigned work</p>
        <h1 className="hd-title">Your ticket queue</h1>
        <p className="hd-subtitle">
          Select a ticket to see its recorded context, source, and freshness.
          Scope is enforced per request; nothing here is cached outside your assignment.
        </p>
        <div className="hd-empty">
          <p>
            <span className="hd-desktop-only">Use the list on the left to open a ticket.</span>
            <span className="hd-mobile-only">Select a ticket from the list above.</span>
          </p>
        </div>
      </section>
    </main>
  );
}
