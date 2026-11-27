import { clsx } from "clsx";

type Variant = "pending" | "progress" | "completed" | "overdue";

const MAP: Record<string, Variant> = {
  Pending: "pending",
  "In Progress": "progress",
  Completed: "completed",
  Overdue: "overdue",
};

export function StatusBadge({ status }: { status: string }) {
  const v = MAP[status] ?? "pending";
  return (
    <span className={clsx("badge", {
      "badge-pending":   v === "pending",
      "badge-progress":  v === "progress",
      "badge-completed": v === "completed",
      "badge-overdue":   v === "overdue",
    })}>
      {status}
    </span>
  );
}
