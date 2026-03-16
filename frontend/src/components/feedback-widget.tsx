"use client";

import { useState } from "react";
import { useFeedback } from "@/hooks/use-feedback";
import { toast } from "sonner";

interface FeedbackWidgetProps {
  ticketId: string;
  meetingId: string;
}

const REASONS = [
  "too_vague",
  "wrong_priority",
  "missing_context",
  "wrong_assignee",
  "not_actionable",
];

export function FeedbackWidget({ ticketId, meetingId }: FeedbackWidgetProps) {
  const [submitted, setSubmitted] = useState<number | null>(null);
  const [showReasons, setShowReasons] = useState(false);
  const feedback = useFeedback();

  async function handleRate(rating: number) {
    if (rating === 1) {
      // Positive — submit immediately
      try {
        await feedback.mutateAsync({ ticket_id: ticketId, meeting_id: meetingId, rating });
        setSubmitted(rating);
        toast.success("Thanks for the feedback!");
      } catch {
        toast.error("Failed to submit feedback");
      }
    } else {
      // Negative — show reason picker
      setShowReasons(true);
    }
  }

  async function handleReasonSelect(reason: string) {
    try {
      await feedback.mutateAsync({
        ticket_id: ticketId,
        meeting_id: meetingId,
        rating: -1,
        reason,
      });
      setSubmitted(-1);
      setShowReasons(false);
      toast.success("Feedback submitted — we'll improve!");
    } catch {
      toast.error("Failed to submit feedback");
    }
  }

  if (submitted !== null) {
    return (
      <span className="text-xs text-gray-400">
        {submitted === 1 ? "👍" : "👎"} Noted
      </span>
    );
  }

  return (
    <div className="flex flex-col items-end gap-1">
      <div className="flex gap-1">
        <button
          onClick={() => handleRate(1)}
          className="text-gray-400 hover:text-green-600 transition-colors text-lg"
          title="Good ticket"
        >
          👍
        </button>
        <button
          onClick={() => handleRate(-1)}
          className="text-gray-400 hover:text-red-600 transition-colors text-lg"
          title="Bad ticket"
        >
          👎
        </button>
      </div>
      {showReasons && (
        <div className="flex flex-wrap gap-1 max-w-[180px] justify-end">
          {REASONS.map((r) => (
            <button
              key={r}
              onClick={() => handleReasonSelect(r)}
              className="text-[10px] bg-gray-100 dark:bg-gray-800 px-1.5 py-0.5 rounded hover:bg-gray-200 dark:hover:bg-gray-700 transition-colors"
            >
              {r.replace(/_/g, " ")}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
