"use client";

import { useEffect, useState } from "react";
import { Navbar } from "@/components/navbar";
import { settingsApi, jiraApi, zoomApi } from "@/lib/api";
import type { SettingsResponse } from "@/lib/types";
import { toast } from "sonner";
import {
  useJiraProjects,
  useJiraHistorySyncStatus,
  useStartJiraHistorySync,
} from "@/hooks/use-jira";

export default function SettingsPage() {
  const [settings, setSettings] = useState<SettingsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [selectedProject, setSelectedProject] = useState("");

  const jiraConnected = !!settings?.connections.jira.connected;
  const jiraProjects = useJiraProjects();
  const startSync = useStartJiraHistorySync();
  const syncStatus = useJiraHistorySyncStatus(selectedProject, jiraConnected && !!selectedProject);

  useEffect(() => {
    settingsApi
      .get()
      .then(setSettings)
      .catch(() => toast.error("Failed to load settings"))
      .finally(() => setLoading(false));
  }, []);

  async function connectZoom() {
    try {
      const url = await zoomApi.getAuthUrl();
      window.location.href = url;
    } catch {
      toast.error("Failed to get Zoom auth URL");
    }
  }

  async function connectJira() {
    try {
      const url = await jiraApi.getAuthUrl();
      window.location.href = url;
    } catch {
      toast.error("Failed to get Jira auth URL");
    }
  }

  async function startProjectSync() {
    if (!selectedProject) {
      toast.warning("Select a Jira project first.");
      return;
    }
    try {
      await startSync.mutateAsync(selectedProject);
      toast.success("Started Jira history sync.");
      await syncStatus.refetch();
    } catch {
      toast.error("Failed to start Jira history sync.");
    }
  }

  return (
    <div className="min-h-screen">
      <Navbar />
      <main className="max-w-2xl mx-auto px-4 py-8 space-y-8">
        <h1 className="text-2xl font-bold">Settings</h1>

        {loading && (
          <div className="flex justify-center py-10">
            <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-brand-600" />
          </div>
        )}

        {settings && (
          <>
            {/* User Info */}
            <section className="rounded-lg border bg-white dark:bg-gray-900 p-5">
              <h2 className="font-semibold mb-3">Account</h2>
              <div className="text-sm space-y-1">
                <p>
                  <span className="text-gray-500">Name:</span>{" "}
                  {settings.user.name}
                </p>
                <p>
                  <span className="text-gray-500">Email:</span>{" "}
                  {settings.user.email}
                </p>
              </div>
            </section>

            {/* Zoom */}
            <section className="rounded-lg border bg-white dark:bg-gray-900 p-5">
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="font-semibold">Zoom</h2>
                  {settings.connections.zoom.connected ? (
                    <p className="text-sm text-green-600 mt-1">
                      ✓ Connected ({settings.connections.zoom.email})
                    </p>
                  ) : (
                    <p className="text-sm text-gray-500 mt-1">Not connected</p>
                  )}
                </div>
                <button
                  onClick={connectZoom}
                  className="rounded-lg bg-blue-600 px-4 py-2 text-sm text-white hover:bg-blue-700 transition-colors"
                >
                  {settings.connections.zoom.connected ? "Reconnect Zoom" : "Connect Zoom"}
                </button>
              </div>
              <p className="mt-3 text-sm text-gray-600 dark:text-gray-300">
                Tip: when creating a meeting, add the Zoom Meeting ID to auto-fetch transcript data from Zoom.
              </p>
            </section>

            {/* Jira */}
            <section className="rounded-lg border bg-white dark:bg-gray-900 p-5">
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="font-semibold">Jira</h2>
                  {settings.connections.jira.connected ? (
                    <p className="text-sm text-green-600 mt-1">
                      ✓ Connected ({settings.connections.jira.site_name})
                    </p>
                  ) : (
                    <p className="text-sm text-gray-500 mt-1">Not connected</p>
                  )}
                </div>
                <button
                  onClick={connectJira}
                  className="rounded-lg bg-blue-600 px-4 py-2 text-sm text-white hover:bg-blue-700 transition-colors"
                >
                  {settings.connections.jira.connected ? "Reconnect Jira" : "Connect Jira"}
                </button>
              </div>

              {settings.connections.jira.connected && (
                <div className="mt-4 pt-4 border-t space-y-3">
                  <h3 className="text-sm font-medium">Project History Sync</h3>
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                    <select
                      value={selectedProject}
                      onChange={(e) => setSelectedProject(e.target.value)}
                      className="sm:col-span-2 rounded-lg border px-3 py-2 text-sm dark:bg-gray-900 dark:border-gray-700"
                    >
                      <option value="" disabled>
                        {jiraProjects.isLoading
                          ? "Loading projects..."
                          : "Select a project to sync"}
                      </option>
                      {(jiraProjects.data ?? []).map((p) => (
                        <option key={p.id} value={p.key}>
                          [{p.key}] {p.name}
                        </option>
                      ))}
                    </select>
                    <button
                      onClick={startProjectSync}
                      disabled={!selectedProject || startSync.isPending}
                      className="rounded-lg bg-brand-600 px-3 py-2 text-sm text-white hover:bg-brand-700 disabled:opacity-50"
                    >
                      {startSync.isPending ? "Starting..." : "Sync History"}
                    </button>
                  </div>

                  {selectedProject && syncStatus.data && (
                    <div className="rounded-md border bg-gray-50 dark:bg-gray-800 px-3 py-2 text-sm">
                      {syncStatus.data.state === "running" || syncStatus.data.state === "pending" ? (
                        <p>
                          Syncing project history... {syncStatus.data.processed}/{syncStatus.data.total || "?"} tickets
                        </p>
                      ) : syncStatus.data.state === "completed" ? (
                        <p>
                          Sync complete. Indexed {syncStatus.data.stored} tickets from {syncStatus.data.project_key}.
                        </p>
                      ) : syncStatus.data.state === "failed" ? (
                        <p className="text-red-600">
                          Sync failed: {syncStatus.data.error || "Unknown error"}
                        </p>
                      ) : (
                        <p>Ready to sync project history.</p>
                      )}
                    </div>
                  )}
                </div>
              )}
            </section>
          </>
        )}
      </main>
    </div>
  );
}
