"use client";

import { useState } from "react";
import type { Ticket } from "@/lib/types";
import { PRIORITY_COLORS, CONFIDENCE_LABELS } from "@/lib/constants";
import { cn } from "@/lib/utils";
import { DuplicateBadge } from "./duplicate-badge";
import { RecurringBadge } from "./recurring-badge";
import { FeedbackWidget } from "./feedback-widget";
import { DuplicateCompareModal } from "./duplicate-compare-modal";
import { RecurringTimelineModal } from "./recurring-timeline-modal";

interface TicketCardProps {
  ticket: Ticket;
  meetingId: string;
  selected: boolean;
  edited?: boolean;
  onToggle: (id: string) => void;
  onEdit: (ticket: Ticket) => void;
}

export function TicketCard({
  ticket,
  meetingId,
  selected,
  edited = false,
  onToggle,
  onEdit,
}: TicketCardProps) {
  const [showDuplicateModal, setShowDuplicateModal] = useState(false);
  const [showRecurringModal, setShowRecurringModal] = useState(false);

  return (
    <>
      <div
        className={cn(
          "rounded-lg border bg-white dark:bg-gray-900 p-4 transition-all",
          selected && "ring-2 ring-brand-500",
          ticket.status === "pushed" && "opacity-60",
          ticket.status === "discarded" && "opacity-40"
        )}
      >
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-start gap-3 flex-1">
            {ticket.status === "pending" && (
              <input
                type="checkbox"
                checked={selected}
                onChange={() => onToggle(ticket.id)}
                className="mt-1 h-4 w-4 rounded border-gray-300 text-brand-600 focus:ring-brand-500"
              />
            )}
            <div className="flex-1">
              <div className="flex items-center gap-2 flex-wrap">
                <h3 className="font-medium">{ticket.title}</h3>
                {ticket.jira_key && (
                  <span className="text-xs bg-green-100 text-green-800 px-1.5 py-0.5 rounded">
                    {ticket.jira_key}
                  </span>
                )}
                {edited && (
                  <span className="text-xs bg-amber-100 text-amber-800 px-1.5 py-0.5 rounded">
                    edited
                  </span>
                )}
                {ticket.is_duplicate && (
                  <DuplicateBadge
                    duplicateOf={ticket.duplicate_of}
                    onClick={() => setShowDuplicateModal(true)}
                  />
                )}
                {ticket.is_recurring && (
                  <RecurringBadge
                    dates={ticket.recurring_meeting_dates}
                    onClick={() => setShowRecurringModal(true)}
                  />
                )}
              </div>

              <p className="text-sm text-gray-600 dark:text-gray-400 mt-1.5 whitespace-pre-wrap">
                {ticket.description}
              </p>

              {ticket.acceptance_criteria.length > 0 && (
                <div className="mt-3">
                  <h4 className="text-xs font-medium uppercase text-gray-500 mb-1">
                    Acceptance Criteria
                  </h4>
                  <ul className="text-sm text-gray-600 dark:text-gray-400 space-y-0.5">
                    {ticket.acceptance_criteria.map((ac, i) => (
                      <li key={i} className="flex items-start gap-1.5">
                        <span className="text-gray-400 select-none">•</span>
                        {ac}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {ticket.source_quote && (
                <blockquote className="mt-3 border-l-2 border-gray-200 pl-3 text-xs text-gray-500 italic">
                  &ldquo;{ticket.source_quote}&rdquo;
                </blockquote>
              )}

              <div className="flex items-center gap-3 mt-3 flex-wrap">
                <span className="text-xs bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200 px-2 py-0.5 rounded">
                  {ticket.issue_type || "Story"}
                </span>
                <span
                  className={cn(
                    "text-xs px-2 py-0.5 rounded-full font-medium",
                    PRIORITY_COLORS[ticket.priority] || "bg-gray-100 text-gray-600"
                  )}
                >
                  {ticket.priority}
                </span>
                <span className="text-xs text-gray-500">
                  {ticket.story_points} SP
                  {ticket.story_points_confidence && (
                    <span className="text-gray-400 ml-1">
                      ({CONFIDENCE_LABELS[ticket.story_points_confidence] || ticket.story_points_confidence})
                    </span>
                  )}
                </span>
                {ticket.epic && (
                  <span className="text-xs bg-purple-100 text-purple-800 dark:bg-purple-900 dark:text-purple-200 px-2 py-0.5 rounded">
                    {ticket.epic}
                  </span>
                )}
                {ticket.due_date && (
                  <span className="text-xs bg-orange-100 text-orange-800 dark:bg-orange-900 dark:text-orange-200 px-2 py-0.5 rounded">
                    Due {ticket.due_date}
                  </span>
                )}
                {ticket.assignee && (
                  <span className="text-xs text-gray-500">
                    -&gt; {ticket.assignee}
                  </span>
                )}
              </div>

              {ticket.status === "pending" && (
                <div className="mt-3">
                  <button
                    onClick={() => onEdit(ticket)}
                    className="text-xs px-2 py-1 rounded border hover:bg-gray-50 dark:hover:bg-gray-800"
                  >
                    Edit
                  </button>
                </div>
              )}
            </div>
          </div>

          <FeedbackWidget ticketId={ticket.id} meetingId={meetingId} />
        </div>
      </div>
      <DuplicateCompareModal
        open={showDuplicateModal}
        onClose={() => setShowDuplicateModal(false)}
        ticket={ticket}
      />
      <RecurringTimelineModal
        open={showRecurringModal}
        onClose={() => setShowRecurringModal(false)}
        dates={ticket.recurring_meeting_dates}
      />
    </>
  );
}
