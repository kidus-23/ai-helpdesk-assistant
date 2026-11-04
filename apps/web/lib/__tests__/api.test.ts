import { afterEach, describe, expect, it, vi } from "vitest";
import { apiGet, ApiRequestError } from "../api";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("apiGet", () => {
  it("sends the development identity header", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ subject: "kidus" }),
    });
    vi.stubGlobal("fetch", fetchMock);

    const result = await apiGet<{ subject: string }>("/api/v1/me", "kidus");

    expect(result.subject).toBe("kidus");
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/me"),
      expect.objectContaining({
        headers: expect.objectContaining({ "X-Demo-User": "kidus" }),
      }),
    );
  });

  it("maps stable error payloads to ApiRequestError", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 404,
        json: async () => ({
          code: "TICKET_NOT_FOUND",
          message: "Outside your assignment scope",
          correlation_id: "trace-9",
        }),
      }),
    );

    await expect(apiGet("/api/v1/tickets/99", "kidus")).rejects.toMatchObject({
      name: "ApiRequestError",
      code: "TICKET_NOT_FOUND",
      correlationId: "trace-9",
      status: 404,
    } satisfies Partial<ApiRequestError>);
  });
});
