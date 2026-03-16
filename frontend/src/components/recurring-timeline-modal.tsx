"use client";

import Link from "next/link";
import { useMeetings } from "@/hooks/use-meetings";

interface RecurringTimelineModalProps {
  open: boolean;
  onClose: () => void;
  dates: string[];
}

export function RecurringTimelineModal({
  open,
  onClose,
  dates,
}: RecurringTimelineModalProps) {
  if (!open) return null;

  const sortedDates = [...dates].sort();
  const { data } = useMeetings({ limit: 100 });

  const meetingByDate = new Map<string, { id: string; title: string }>();
  for (const m of data?.meetings ?? []) {
    if (!meetingByDate.has(m.meeting_date)) {
      meetingByDate.set(m.meeting_date, { id: m.id, title: m.title });
    }
  }

  return (
    <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4">
      <div className="w-full max-w-2xl rounded-xl border bg-white dark:bg-gray-900 shadow-xl">
        <div className="flex items-center justify-between px-5 py-4 border-b">
          <h3 className="text-lg font-semibold">Recurring Issue Timeline</h3>
          <button
            onClick={onClose}
            className="text-sm px-3 py-1 rounded border hover:bg-gray-50 dark:hover:bg-gray-800"
          >
            Close
          </button>
        </div>

        <div className="p-5">
          {sortedDates.length === 0 ? (
            <p className="text-sm text-gray-500">No previous occurrences recorded.</p>
          ) : (
            <ol className="space-y-2">
              {sortedDates.map((d, idx) => (
                <li key={`${d}-${idx}`} className="flex items-center gap-3 text-sm">
                  <span className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-brand-100 text-brand-800 text-xs font-medium">
                    {idx + 1}
                  </span>
                  <span>{d}</span>
                  {meetingByDate.get(d) && (
                    <Link
                      href={`/review/${meetingByDate.get(d)?.id}`}
                      className="text-brand-600 hover:underline"
                      onClick={onClose}
                    >
                      {meetingByDate.get(d)?.title}
                    </Link>
                  )}
                </li>
              ))}
            </ol>
          )}
        </div>
      </div>
    </div>
  );
}
