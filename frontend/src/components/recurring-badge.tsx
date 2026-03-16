export function RecurringBadge({
  dates,
  onClick,
}: {
  dates: string[];
  onClick?: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="text-xs bg-blue-100 text-blue-800 dark:bg-blue-900 dark:text-blue-200 px-1.5 py-0.5 rounded font-medium hover:opacity-90"
      title={
        dates.length > 0
          ? `Recurring — appeared in: ${dates.join(", ")}`
          : "Recurring topic"
      }
    >
      🔄 Recurring{dates.length > 0 ? ` (${dates.length}×)` : ""}
    </button>
  );
}
