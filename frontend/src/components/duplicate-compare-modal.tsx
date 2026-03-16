"use client";

import type { Ticket } from "@/lib/types";
import { useJiraTicket } from "@/hooks/use-jira";

interface DuplicateCompareModalProps {
  open: boolean;
  onClose: () => void;
  ticket: Ticket;
}

export function DuplicateCompareModal({
  open,
  onClose,
  ticket,
}: DuplicateCompareModalProps) {
  const issueKey = ticket.duplicate_of || "";
  const { data, isLoading, isError } = useJiraTicket(issueKey, open && !!issueKey);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4">
      <div className="w-full max-w-5xl rounded-xl border bg-white dark:bg-gray-900 shadow-xl">
        <div className="flex items-center justify-between px-5 py-4 border-b">
          <h3 className="text-lg font-semibold">Duplicate Comparison</h3>
          <button
            onClick={onClose}
            className="text-sm px-3 py-1 rounded border hover:bg-gray-50 dark:hover:bg-gray-800"
          >
            Close
          </button>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-0">
          <section className="p-5 border-b lg:border-b-0 lg:border-r">
            <h4 className="text-sm font-medium uppercase text-gray-500 mb-3">New Ticket</h4>
            <p className="font-medium">{ticket.title}</p>
            <p className="text-sm text-gray-600 dark:text-gray-400 mt-2 whitespace-pre-wrap">
              {ticket.description}
            </p>
          </section>

          <section className="p-5">
            <h4 className="text-sm font-medium uppercase text-gray-500 mb-3">
              Existing Jira Ticket {issueKey ? `(${issueKey})` : ""}
            </h4>

            {isLoading && <p className="text-sm text-gray-500">Loading Jira ticket...</p>}
            {isError && (
              <p className="text-sm text-red-600">
                Failed to load Jira ticket details.
              </p>
            )}
            {data && (
              <>
                <p className="font-medium">{data.title}</p>
                <div className="mt-2 text-xs text-gray-500 flex gap-3">
                  <span>Status: {data.status || "-"}</span>
                  <span>Priority: {data.priority || "-"}</span>
                  <span>Assignee: {data.assignee || "-"}</span>
                </div>
                <p className="text-sm text-gray-600 dark:text-gray-400 mt-2 whitespace-pre-wrap">
                  {data.description || "No description"}
                </p>
              </>
            )}
            {!issueKey && (
              <p className="text-sm text-gray-500">No Jira key available for comparison.</p>
            )}
          </section>
        </div>
      </div>
    </div>
  );
}
