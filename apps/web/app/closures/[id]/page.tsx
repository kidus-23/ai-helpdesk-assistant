import { ClosureReview } from "@/components/ClosureReview";

export default async function ClosurePage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <ClosureReview id={id} />;
}
