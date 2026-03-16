import { useMutation, useQuery } from "@tanstack/react-query";
import { jiraApi } from "@/lib/api";

export function useJiraProjects() {
  return useQuery({
    queryKey: ["jira-projects"],
    queryFn: () => jiraApi.projects(),
    retry: false,
  });
}

export function useJiraTicket(issueKey: string, enabled = true) {
  return useQuery({
    queryKey: ["jira-ticket", issueKey],
    queryFn: () => jiraApi.getTicket(issueKey),
    enabled: enabled && !!issueKey,
    retry: false,
  });
}

export function useJiraPush() {
  return useMutation({
    mutationFn: (data: { project_key: string; ticket_ids: string[] }) =>
      jiraApi.push(data),
  });
}

export function useJiraHistorySyncStatus(projectKey: string, enabled = true) {
  return useQuery({
    queryKey: ["jira-history-sync", projectKey],
    queryFn: () => jiraApi.getHistorySyncStatus(projectKey),
    enabled: enabled && !!projectKey,
    refetchInterval: (query) => {
      const state = query.state.data?.state;
      return state === "running" || state === "pending" ? 1500 : false;
    },
    retry: false,
  });
}

export function useStartJiraHistorySync() {
  return useMutation({
    mutationFn: (projectKey: string) => jiraApi.startHistorySync(projectKey),
  });
}
