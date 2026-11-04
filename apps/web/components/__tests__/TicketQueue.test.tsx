import { render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { TicketSummary } from "@/lib/types";
import { IdentityProvider } from "../IdentityProvider";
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
