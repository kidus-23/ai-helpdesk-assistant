import type { FreshnessStatus } from "@/lib/types";

export function FreshnessBadge({ status }: { status: FreshnessStatus }) {
  const tone =
    status === "fresh" ? "verified" : status === "stale" ? "danger" : undefined;
  return (
    <span className="hd-chip" data-tone={tone}>
      {status}
    </span>
  );
}
