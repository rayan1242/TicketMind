export function DuplicateBadge({
  duplicateOf,
  onClick,
}: {
  duplicateOf: string | null;
  onClick?: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="text-xs bg-amber-100 text-amber-800 dark:bg-amber-900 dark:text-amber-200 px-1.5 py-0.5 rounded font-medium hover:opacity-90"
      title={duplicateOf ? `Possible duplicate of: ${duplicateOf}` : "Possible duplicate"}
    >
      ⚠ Duplicate{duplicateOf ? ` (${duplicateOf})` : ""}
    </button>
  );
}
