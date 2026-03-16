"use client";

import { use } from "react";
import { Navbar } from "@/components/navbar";
import { TicketList } from "@/components/ticket-list";
import { useMeeting } from "@/hooks/use-meetings";

export default function ReviewPage({
  params,
}: {
  params: Promise<{ meetingId: string }>;
}) {
  const { meetingId } = use(params);
  const { data: meeting, isLoading, error } = useMeeting(meetingId);

  return (
    <div className="min-h-screen">
      <Navbar />
      <main className="max-w-6xl mx-auto px-4 py-8">
        {isLoading && (
          <div className="flex items-center justify-center py-20">
            <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-brand-600" />
          </div>
        )}

        {error && (
          <div className="text-center py-20 text-red-500">
            Failed to load meeting. Please try again.
          </div>
        )}

        {meeting && (
          <div className="space-y-6">
            <div className="flex items-center justify-between">
              <div>
                <h1 className="text-2xl font-bold">{meeting.title}</h1>
                <p className="text-gray-500 mt-1">
                  {meeting.tickets.length} tickets generated &middot;{" "}
                  {meeting.meeting_date} &middot; {meeting.project_key}
                </p>
              </div>
            </div>

            {/* Side-by-side: summary left, tickets right */}
            <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
              <div className="lg:col-span-2">
                <div className="rounded-lg border bg-white dark:bg-gray-900 p-4 sticky top-4">
                  <h2 className="font-semibold mb-3">Meeting Summary</h2>
                  <p className="text-sm text-gray-600 dark:text-gray-400 whitespace-pre-wrap">
                    {meeting.summary}
                  </p>
                  {meeting.attendees.length > 0 && (
                    <div className="mt-4 pt-3 border-t">
                      <h3 className="text-xs font-medium uppercase text-gray-500 mb-2">
                        Attendees
                      </h3>
                      <div className="flex flex-wrap gap-1.5">
                        {meeting.attendees.map((a) => (
                          <span
                            key={a}
                            className="text-xs bg-gray-100 dark:bg-gray-800 px-2 py-1 rounded"
                          >
                            {a}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              </div>

              <div className="lg:col-span-3">
                <TicketList
                  tickets={meeting.tickets}
                  meetingId={meetingId}
                  projectKey={meeting.project_key}
                />
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
