import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { TicketDetail } from "@/lib/types";
import { TicketBrief } from "../TicketBrief";

it("shows recorded activity and copies only the reviewed requester update", async () => {
  const ticket = {
    source_ticket_id: "INC-1001",
    events: [
      { text: "Earlier activity" },
      {
        text: "Internal diagnostic note",
        event_type: "support_note",
        outcome: "neutral",
        occurred_at: "2026-11-02T08:00:00Z",
      },
    ],
  } as TicketDetail;
  const openHistory = vi.fn();
  const writeText = vi.fn().mockResolvedValue(undefined);
  Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
  try {
    render(<TicketBrief ticket={ticket} openHistory={openHistory} />);
    expect(screen.getByText("Internal diagnostic note")).toBeInTheDocument();
    expect(screen.queryByText("Earlier activity")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "View recorded history (2)" }));
    expect(openHistory).toHaveBeenCalledOnce();
    fireEvent.click(screen.getByText("Draft a requester update"));
    fireEvent.click(screen.getByRole("button", { name: "Request more details" }));
    const draft = screen.getByRole("textbox", { name: "Requester update draft" });
    expect((draft as HTMLTextAreaElement).value).toContain("INC-1001");
    expect((draft as HTMLTextAreaElement).value).not.toContain("Internal diagnostic note");
    fireEvent.change(draft, { target: { value: "Could you confirm when the issue started?" } });
    fireEvent.click(screen.getByRole("button", { name: "Copy draft" }));
    expect(await screen.findByText("Draft copied.")).toBeInTheDocument();
    expect(writeText).toHaveBeenCalledWith("Could you confirm when the issue started?");
  } finally {
    Reflect.deleteProperty(navigator, "clipboard");
  }
});
