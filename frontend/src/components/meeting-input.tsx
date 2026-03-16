"use client";

import { useEffect, useState } from "react";
import type { MeetingCreate } from "@/lib/types";
import { useJiraProjects } from "@/hooks/use-jira";

interface MeetingInputProps {
  onSubmit: (data: MeetingCreate) => Promise<void>;
  isLoading: boolean;
}

export function MeetingInput({ onSubmit, isLoading }: MeetingInputProps) {
  const jiraProjects = useJiraProjects();
  const [title, setTitle] = useState("");
  const [summary, setSummary] = useState("");
  const [attendees, setAttendees] = useState("");
  const [zoomMeetingId, setZoomMeetingId] = useState("");
  const [meetingDate, setMeetingDate] = useState(
    new Date().toISOString().split("T")[0]
  );
  const [projectKey, setProjectKey] = useState("");

  const projectOptions = jiraProjects.data ?? [];

  useEffect(() => {
    if (projectOptions.length === 0) return;

    setProjectKey((current) => {
      // Keep user-selected value if it is still valid.
      if (current && projectOptions.some((p) => p.key === current)) {
        return current;
      }

      if (typeof window !== "undefined") {
        const saved = window.localStorage.getItem("defaultJiraProjectKey");
        if (saved && projectOptions.some((p) => p.key === saved)) {
          return saved;
        }
      }

      return projectOptions[0].key;
    });
  }, [projectOptions]);

  useEffect(() => {
    if (typeof window === "undefined") return;
    if (projectKey) {
      window.localStorage.setItem("defaultJiraProjectKey", projectKey);
    }
  }, [projectKey]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    await onSubmit({
      title,
      summary,
      attendees: attendees
        .split(",")
        .map((a) => a.trim())
        .filter(Boolean),
      meeting_date: meetingDate,
      project_key: projectKey,
      zoom_meeting_id: zoomMeetingId.trim() || undefined,
    });
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-5">
      <div>
        <label className="block text-sm font-medium mb-1">Meeting Title</label>
        <input
          type="text"
          required
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="Sprint 12 Planning"
          className="w-full rounded-lg border px-3 py-2 focus:outline-none focus:ring-2 focus:ring-brand-500 dark:bg-gray-900 dark:border-gray-700"
        />
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium mb-1">
            Jira Project
          </label>
          <select
            required
            value={projectKey}
            onChange={(e) => setProjectKey(e.target.value)}
            className="w-full rounded-lg border px-3 py-2 focus:outline-none focus:ring-2 focus:ring-brand-500 dark:bg-gray-900 dark:border-gray-700"
            disabled={jiraProjects.isLoading || projectOptions.length === 0}
          >
            <option value="" disabled>
              {jiraProjects.isLoading
                ? "Loading Jira projects..."
                : projectOptions.length > 0
                  ? "Select a Jira project"
                  : "No Jira projects found"}
            </option>
            {projectOptions.map((p) => (
              <option key={p.id} value={p.key}>
                [{p.key}] {p.name}
              </option>
            ))}
          </select>
          {jiraProjects.isError && (
            <p className="text-xs text-amber-600 mt-1">
              Unable to load Jira projects. Reconnect Jira in Settings.
            </p>
          )}
        </div>
        <div>
          <label className="block text-sm font-medium mb-1">
            Meeting Date
          </label>
          <input
            type="date"
            required
            value={meetingDate}
            onChange={(e) => setMeetingDate(e.target.value)}
            className="w-full rounded-lg border px-3 py-2 focus:outline-none focus:ring-2 focus:ring-brand-500 dark:bg-gray-900 dark:border-gray-700"
          />
        </div>
      </div>

      <div>
        <label className="block text-sm font-medium mb-1">
          Attendees{" "}
          <span className="text-gray-400 font-normal">(comma-separated)</span>
        </label>
        <input
          type="text"
          value={attendees}
          onChange={(e) => setAttendees(e.target.value)}
          placeholder="Alice, Bob, Charlie"
          className="w-full rounded-lg border px-3 py-2 focus:outline-none focus:ring-2 focus:ring-brand-500 dark:bg-gray-900 dark:border-gray-700"
        />
      </div>

      <div>
        <label className="block text-sm font-medium mb-1">
          Zoom Meeting ID <span className="text-gray-400 font-normal">(optional)</span>
        </label>
        <input
          type="text"
          value={zoomMeetingId}
          onChange={(e) => setZoomMeetingId(e.target.value)}
          placeholder="e.g. 12345678901"
          className="w-full rounded-lg border px-3 py-2 focus:outline-none focus:ring-2 focus:ring-brand-500 dark:bg-gray-900 dark:border-gray-700"
        />
        <p className="text-xs text-gray-500 mt-1">
          If connected to Zoom, we will auto-fetch transcript data for this meeting ID.
        </p>
      </div>

      <div>
        <label className="block text-sm font-medium mb-1">
          Meeting Summary
        </label>
        <textarea
          required
          rows={12}
          value={summary}
          onChange={(e) => setSummary(e.target.value)}
          placeholder="Paste or type meeting notes / summary here..."
          className="w-full rounded-lg border px-3 py-2 focus:outline-none focus:ring-2 focus:ring-brand-500 dark:bg-gray-900 dark:border-gray-700 resize-y"
        />
      </div>

      <button
        type="submit"
        disabled={isLoading}
        className="w-full rounded-lg bg-brand-600 py-3 text-white font-medium hover:bg-brand-700 disabled:opacity-50 transition-colors flex items-center justify-center gap-2"
      >
        {isLoading ? (
          <>
            <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-white" />
            Processing with Groq...
          </>
        ) : (
          "Generate Tickets"
        )}
      </button>
    </form>
  );
}
