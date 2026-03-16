"use client";

import { useEffect, useMemo, useState } from "react";
import type { Ticket, TicketUpdate } from "@/lib/types";

interface TicketEditModalProps {
  open: boolean;
  ticket: Ticket | null;
  onClose: () => void;
  onSave: (id: string, data: TicketUpdate) => Promise<void>;
  saving?: boolean;
}

function toLines(values: string[]): string {
  return values.join("\n");
}

function fromLines(value: string): string[] {
  return value
    .split("\n")
    .map((v) => v.trim())
    .filter(Boolean);
}

export function TicketEditModal({
  open,
  ticket,
  onClose,
  onSave,
  saving = false,
}: TicketEditModalProps) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [acceptanceCriteria, setAcceptanceCriteria] = useState("");
  const [issueType, setIssueType] = useState("Story");
  const [assignee, setAssignee] = useState("");
  const [storyPoints, setStoryPoints] = useState(3);
  const [epic, setEpic] = useState("");
  const [priority, setPriority] = useState("Medium");
  const [dueDate, setDueDate] = useState("");

  useEffect(() => {
    if (!ticket) return;
    setTitle(ticket.title || "");
    setDescription(ticket.description || "");
    setAcceptanceCriteria(toLines(ticket.acceptance_criteria || []));
    setIssueType(ticket.issue_type || "Story");
    setAssignee(ticket.assignee || "");
    setStoryPoints(ticket.story_points || 3);
    setEpic(ticket.epic || "");
    setPriority(ticket.priority || "Medium");
    setDueDate(ticket.due_date || "");
  }, [ticket]);

  const canSave = useMemo(() => {
    return Boolean(ticket && title.trim() && description.trim());
  }, [ticket, title, description]);

  if (!open || !ticket) return null;
  const currentTicket = ticket;

  async function handleSave() {
    const payload: TicketUpdate = {
      title: title.trim(),
      description: description.trim(),
      acceptance_criteria: fromLines(acceptanceCriteria),
      issue_type: issueType,
      assignee: assignee.trim() || null,
      story_points: storyPoints,
      epic: epic.trim() || null,
      priority,
      due_date: dueDate || null,
    };
    await onSave(currentTicket.id, payload);
  }

  return (
    <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4">
      <div className="w-full max-w-4xl rounded-xl border bg-white dark:bg-gray-900 shadow-xl max-h-[92vh] overflow-y-auto">
        <div className="flex items-center justify-between px-5 py-4 border-b sticky top-0 bg-white dark:bg-gray-900 z-10">
          <h3 className="text-lg font-semibold">Edit Ticket</h3>
          <button
            onClick={onClose}
            className="text-sm px-3 py-1 rounded border hover:bg-gray-50 dark:hover:bg-gray-800"
          >
            Close
          </button>
        </div>

        <div className="p-5 space-y-4">
          <div>
            <label className="text-sm font-medium">Title</label>
            <input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="mt-1 w-full rounded border px-3 py-2 text-sm bg-white dark:bg-gray-950"
            />
          </div>

          <div>
            <label className="text-sm font-medium">Description</label>
            <textarea
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              rows={5}
              className="mt-1 w-full rounded border px-3 py-2 text-sm bg-white dark:bg-gray-950"
            />
          </div>

          <div>
            <label className="text-sm font-medium">Acceptance Criteria (one per line)</label>
            <textarea
              value={acceptanceCriteria}
              onChange={(e) => setAcceptanceCriteria(e.target.value)}
              rows={6}
              className="mt-1 w-full rounded border px-3 py-2 text-sm bg-white dark:bg-gray-950"
            />
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label className="text-sm font-medium">Issue Type</label>
              <select
                value={issueType}
                onChange={(e) => setIssueType(e.target.value)}
                className="mt-1 w-full rounded border px-3 py-2 text-sm bg-white dark:bg-gray-950"
              >
                <option value="Story">Story</option>
                <option value="Task">Task</option>
                <option value="Bug">Bug</option>
              </select>
            </div>

            <div>
              <label className="text-sm font-medium">Priority</label>
              <select
                value={priority}
                onChange={(e) => setPriority(e.target.value)}
                className="mt-1 w-full rounded border px-3 py-2 text-sm bg-white dark:bg-gray-950"
              >
                <option value="High">High</option>
                <option value="Medium">Medium</option>
                <option value="Low">Low</option>
              </select>
            </div>

            <div>
              <label className="text-sm font-medium">Story Points</label>
              <select
                value={storyPoints}
                onChange={(e) => setStoryPoints(Number(e.target.value))}
                className="mt-1 w-full rounded border px-3 py-2 text-sm bg-white dark:bg-gray-950"
              >
                {[1, 2, 3, 5, 8].map((sp) => (
                  <option key={sp} value={sp}>
                    {sp}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label className="text-sm font-medium">Assignee</label>
              <input
                value={assignee}
                onChange={(e) => setAssignee(e.target.value)}
                className="mt-1 w-full rounded border px-3 py-2 text-sm bg-white dark:bg-gray-950"
                placeholder="Optional"
              />
            </div>
            <div>
              <label className="text-sm font-medium">Epic</label>
              <input
                value={epic}
                onChange={(e) => setEpic(e.target.value)}
                className="mt-1 w-full rounded border px-3 py-2 text-sm bg-white dark:bg-gray-950"
                placeholder="Optional"
              />
            </div>
            <div>
              <label className="text-sm font-medium">Due Date</label>
              <input
                type="date"
                value={dueDate}
                onChange={(e) => setDueDate(e.target.value)}
                className="mt-1 w-full rounded border px-3 py-2 text-sm bg-white dark:bg-gray-950"
              />
            </div>
          </div>
        </div>

        <div className="px-5 py-4 border-t flex items-center justify-end gap-2">
          <button
            onClick={onClose}
            className="rounded-lg border px-4 py-2 text-sm hover:bg-gray-50 dark:hover:bg-gray-800"
            disabled={saving}
          >
            Cancel
          </button>
          <button
            onClick={handleSave}
            disabled={!canSave || saving}
            className="rounded-lg bg-brand-600 px-4 py-2 text-sm text-white font-medium hover:bg-brand-700 disabled:opacity-50"
          >
            {saving ? "Saving..." : "Save changes"}
          </button>
        </div>
      </div>
    </div>
  );
}
