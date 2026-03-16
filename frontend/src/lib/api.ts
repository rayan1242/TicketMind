import axios from "axios";
import { API_BASE_URL } from "./constants";
import type {
  TokenResponse,
  MeetingCreate,
  MeetingResponse,
  MeetingSummary,
  MeetingDetail,
  Ticket,
  TicketUpdate,
  JiraProject,
  JiraIssue,
  JiraPushResult,
  JiraHistorySyncStatus,
  FeedbackCreate,
  SettingsResponse,
} from "./types";

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: { "Content-Type": "application/json" },
});

// Attach JWT on every request
api.interceptors.request.use((config) => {
  if (typeof window !== "undefined") {
    const token = localStorage.getItem("token");
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
  }
  return config;
});

// Redirect on 401
api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401 && typeof window !== "undefined") {
      localStorage.removeItem("token");
      window.location.href = "/login";
    }
    return Promise.reject(err);
  }
);

// ─── Auth ───
export const authApi = {
  register: (data: { email: string; password: string; name: string }) =>
    api.post<TokenResponse>("/auth/register", data).then((r) => r.data),

  login: (data: { email: string; password: string }) =>
    api.post<TokenResponse>("/auth/login", data).then((r) => r.data),

  me: () => api.get<{ id: string; email: string; name: string }>("/auth/me").then((r) => r.data),
};

// ─── Meetings ───
export const meetingsApi = {
  process: (data: MeetingCreate) =>
    api.post<MeetingResponse>("/meetings/", data).then((r) => r.data),

  list: (params?: { project_key?: string; limit?: number; offset?: number }) =>
    api
      .get<{ meetings: MeetingSummary[]; total: number }>("/meetings/", { params })
      .then((r) => r.data),

  get: (id: string) =>
    api.get<MeetingDetail>(`/meetings/${encodeURIComponent(id)}`).then((r) => r.data),
};

// ─── Tickets ───
export const ticketsApi = {
  update: (id: string, data: TicketUpdate) =>
    api.patch<Ticket>(`/tickets/${encodeURIComponent(id)}`, data).then((r) => r.data),
};

// ─── Jira ───
export const jiraApi = {
  getAuthUrl: () =>
    api.get<{ url: string }>("/jira/auth").then((r) => r.data.url),

  projects: () => api.get<JiraProject[]>("/jira/projects").then((r) => r.data),

  getTicket: (issueKey: string) =>
    api
      .get<JiraIssue>(`/jira/tickets/${encodeURIComponent(issueKey)}`)
      .then((r) => r.data),

  startHistorySync: (projectKey: string) =>
    api
      .post<JiraHistorySyncStatus>("/jira/history-sync", null, {
        params: { project_key: projectKey },
      })
      .then((r) => r.data),

  getHistorySyncStatus: (projectKey: string) =>
    api
      .get<JiraHistorySyncStatus>("/jira/history-sync/status", {
        params: { project_key: projectKey },
      })
      .then((r) => r.data),

  push: (data: { project_key: string; ticket_ids: string[] }) =>
    api.post<JiraPushResult[]>("/jira/push", data).then((r) => r.data),
};

// ─── Zoom ───
export const zoomApi = {
  getAuthUrl: () =>
    api.get<{ url: string }>("/zoom/auth").then((r) => r.data.url),
};

// ─── Feedback ───
export const feedbackApi = {
  submit: (data: FeedbackCreate) =>
    api.post("/feedback/", data).then((r) => r.data),
};

// ─── Settings ───
export const settingsApi = {
  get: () => api.get<SettingsResponse>("/settings/").then((r) => r.data),
};

export default api;
