"use client";

import Link from "next/link";
import { Navbar } from "@/components/navbar";
import { useMeetings } from "@/hooks/use-meetings";
import { format, parseISO } from "date-fns";

export default function HistoryPage() {
  const { data, isLoading } = useMeetings({ limit: 50 });

  return (
    <div className="min-h-screen">
      <Navbar />
      <main className="max-w-4xl mx-auto px-4 py-8">
        <h1 className="text-2xl font-bold mb-6">Meeting History</h1>

        {isLoading && (
          <div className="flex justify-center py-20">
            <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-brand-600" />
          </div>
        )}

        {data && data.meetings.length === 0 && (
          <div className="text-center py-20 text-gray-500">
            <p>No meetings yet.</p>
            <Link
              href="/meetings/new"
              className="text-brand-600 hover:underline mt-2 inline-block"
            >
              Process your first meeting →
            </Link>
          </div>
        )}

        {data && data.meetings.length > 0 && (
          <div className="space-y-3">
            {data.meetings.map((m) => (
              <Link
                key={m.id}
                href={`/review/${m.id}`}
                className="block rounded-lg border bg-white dark:bg-gray-900 p-4 hover:shadow-md transition-shadow"
              >
                <div className="flex items-center justify-between">
                  <div>
                    <h3 className="font-medium">{m.title}</h3>
                    <p className="text-sm text-gray-500 mt-0.5">
                      {m.project_key} &middot;{" "}
                      {format(parseISO(m.meeting_date), "MMM d, yyyy")}
                    </p>
                  </div>
                  <div className="text-right">
                    <span className="inline-flex items-center rounded-full bg-brand-100 text-brand-800 px-2.5 py-0.5 text-sm font-medium">
                      {m.ticket_count} tickets
                    </span>
                  </div>
                </div>
              </Link>
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
