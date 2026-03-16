"use client";

import { useRouter } from "next/navigation";
import { Navbar } from "@/components/navbar";
import { MeetingInput } from "@/components/meeting-input";
import { useProcessMeeting } from "@/hooks/use-meetings";
import { toast } from "sonner";
import type { MeetingCreate } from "@/lib/types";

export default function NewMeetingPage() {
  const router = useRouter();
  const processMeeting = useProcessMeeting();

  async function handleSubmit(data: MeetingCreate) {
    try {
      const result = await processMeeting.mutateAsync(data);
      toast.success(`Generated ${result.tickets.length} tickets!`);
      router.push(`/review/${result.meeting_id}`);
    } catch {
      toast.error("Failed to process meeting. Please try again.");
    }
  }

  return (
    <div className="min-h-screen">
      <Navbar />
      <main className="max-w-3xl mx-auto px-4 py-8">
        <div className="space-y-6">
          <div>
            <h1 className="text-2xl font-bold">New Meeting</h1>
            <p className="text-gray-500 mt-1">
              Paste your meeting summary and we&apos;ll generate Jira tickets.
            </p>
          </div>
          <MeetingInput
            onSubmit={handleSubmit}
            isLoading={processMeeting.isPending}
          />
        </div>
      </main>
    </div>
  );
}
