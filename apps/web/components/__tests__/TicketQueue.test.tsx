import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { TicketSummary } from "@/lib/types";
import { IdentityProvider, useIdentity } from "../IdentityProvider";
import { TicketQueue } from "../TicketQueue";

const ticket: TicketSummary = {
  id: "1",
  source_ticket_id: "INC-1001",
  title: "VPN disconnects after laptop wake",
  status: "assigned",
  priority: "high",
  assignment_subject: "kidus",
  assignment_team: "it-support",
  source_type: "mock_erp",
  source_updated_at: "2026-11-02T08:00:00Z",
  cached_at: "2026-11-02T08:01:00Z",
  freshness_status: "fresh",
  provenance: {
    source_system: "mock_erp",
    source_ticket_id: "INC-1001",
    source_type: "mock_erp",
    cached_at: "2026-11-02T08:01:00Z",
    import_run_id: null,
    sync_run_id: null,
    parser_version: null,
    source_reference: "mock://INC-1001",
  },
  authorization_decision: {
    allowed: true,
    principal: "kidus",
    policy_version: "2026-10-21",
    reason: "direct assignment",
  },
};

afterEach(() => {
  vi.unstubAllGlobals();
  window.localStorage?.clear?.();
});

describe("TicketQueue", () => {
  it("drops the previous principal's entries before the next queue responds", async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce({ ok: true, json: async () => [ticket] })
      .mockImplementationOnce(() => new Promise(() => {}));
    vi.stubGlobal("fetch", fetchMock);

    function SwitchUser() {
      const { setUser } = useIdentity();
      return <button onClick={() => setUser("maya")}>Switch to Maya</button>;
    }

    render(
      <IdentityProvider>
        <SwitchUser />
        <TicketQueue full />
      </IdentityProvider>,
    );

    await screen.findByText(ticket.title);
    fireEvent.click(screen.getByRole("button", { name: "Switch to Maya" }));
    expect(screen.queryByText(ticket.title)).not.toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("Loading tickets");
    expect(fetchMock.mock.calls[0][1].signal.aborted).toBe(true);
  });

  it("filters by priority and freshness and clears a no-match view", async () => {
    const stale = { ...ticket, id: "2", title: "Shared mailbox", priority: "normal", freshness_status: "stale" };
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, json: async () => [ticket, stale] }));
    render(<TicketQueue full />);

    await screen.findByText(stale.title);
    fireEvent.change(screen.getByLabelText("Triage view"), { target: { value: "urgent" } });
    expect(screen.queryByText(stale.title)).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Triage view"), { target: { value: "review" } });
    expect(screen.getByText(stale.title)).toBeInTheDocument();
    expect(screen.queryByText(ticket.title)).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Filter tickets"), { target: { value: "missing" } });
    expect(screen.getByText("No tickets match these filters.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Clear filters" }));
    expect(screen.getByText(ticket.title)).toBeInTheDocument();
    expect(screen.getByLabelText("Filter tickets")).toHaveFocus();
  });

  it("renders large queues in batches and focuses the next ticket", async () => {
    const tickets = Array.from({ length: 31 }, (_, index) => ({
      ...ticket,
      id: String(index + 1),
      source_ticket_id: `INC-${1001 + index}`,
    }));
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, json: async () => tickets }));
    render(<TicketQueue full />);

    fireEvent.click(await screen.findByRole("button", { name: "Show more tickets (30 of 31)" }));
    expect(screen.getByRole("link", { name: /INC-1031/ })).toHaveFocus();
    expect(screen.getAllByRole("link")).toHaveLength(31);
  });

  it("renders only authorized tickets returned by the API", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => [ticket],
    });
    vi.stubGlobal("fetch", fetchMock);

    render(
      <IdentityProvider>
        <TicketQueue />
      </IdentityProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("VPN disconnects after laptop wake")).toBeInTheDocument();
    });
    expect(screen.getByText("1 in scope")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/tickets"),
      expect.objectContaining({
        headers: expect.objectContaining({ "X-Demo-User": "kidus" }),
      }),
    );
  });

  it("shows an actionable error when the API rejects the request", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 401,
        json: async () => ({
          code: "UNKNOWN_PRINCIPAL",
          message: "Unknown development identity",
          correlation_id: "trace-1",
        }),
      }),
    );

    render(
      <IdentityProvider>
        <TicketQueue />
      </IdentityProvider>,
    );

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("UNKNOWN_PRINCIPAL");
    });
  });
});
