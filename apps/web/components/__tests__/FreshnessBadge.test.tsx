import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { FreshnessBadge } from "../FreshnessBadge";

describe("FreshnessBadge", () => {
  it("labels fresh data with the verified tone", () => {
    render(<FreshnessBadge status="fresh" />);
    const badge = screen.getByText("fresh");
    expect(badge).toHaveAttribute("data-tone", "verified");
  });

  it("labels stale data with the danger tone", () => {
    render(<FreshnessBadge status="stale" />);
    expect(screen.getByText("stale")).toHaveAttribute("data-tone", "danger");
  });

  it("leaves unknown status untoned", () => {
    render(<FreshnessBadge status="unknown" />);
    expect(screen.getByText("unknown")).not.toHaveAttribute("data-tone");
  });
});
