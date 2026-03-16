// ─── Auth ───
export interface User {
  id: string;
  email: string;
  name: string;
}

export interface TokenResponse {
  access_token: string;
  user: User;
}

// ─── Meeting ───
export interface MeetingCreate {
  title: string;
  summary: string;
  attendees: string[];
  meeting_date: string;
  project_key: string;
  zoom_meeting_id?: string;
}

export interface MeetingResponse {
  meeting_id: string;
  title: string;
  chunk_count: number;
  tickets: Ticket[];
}

export interface MeetingSummary {
  id: string;
  title: string;
  meeting_date: string;
  project_key: string;
  ticket_count: number;
  created_at: string;
}

export interface MeetingDetail {
  id: string;
  title: string;
  summary: string;
  attendees: string[];
  meeting_date: string;
  project_key: string;
  chunk_count: number;
  created_at: string;
  tickets: Ticket[];
}

// ─── Ticket ───
export interface Ticket {
  id: string;
  title: string;
  description: string;
  acceptance_criteria: string[];
  issue_type: "Story" | "Task" | "Bug" | string;
  due_date: string | null;
  assignee: string | null;
  story_points: number;
  story_points_confidence: string;
  epic: string | null;
  priority: string;
  is_duplicate: boolean;
  duplicate_of: string | null;
  is_recurring: boolean;
  recurring_meeting_dates: string[];
  source_quote: string | null;
  jira_key: string | null;
  status: "pending" | "pushed" | "discarded";
}

export interface TicketUpdate {
  title?: string;
  description?: string;
  acceptance_criteria?: string[];
  issue_type?: "Story" | "Task" | "Bug" | string;
  due_date?: string | null;
  assignee?: string | null;
  story_points?: number;
  epic?: string | null;
  priority?: string;
  status?: "pending" | "discarded";
}

// ─── Jira ───
export interface JiraProject {
  key: string;
  name: string;
  id: string;
}

export interface JiraIssue {
  key: string;
  title: string;
  description: string;
  status: string;
  assignee: string | null;
  priority: string | null;
}

export interface JiraPushResult {
  ticket_title: string;
  jira_key: string | null;
  success: boolean;
  error?: string;
}

export interface JiraHistorySyncStatus {
  state: "pending" | "running" | "completed" | "failed";
  project_key: string;
  processed: number;
  total: number;
  stored: number;
  error?: string | null;
  updated_at?: string;
}

// ─── Feedback ───
export interface FeedbackCreate {
  ticket_id: string;
  meeting_id: string;
  rating: number;
  reason?: string;
}

// ─── Settings ───
export interface ConnectionStatus {
  connected: boolean;
  email?: string | null;
  site_name?: string | null;
  cloud_id?: string | null;
}

export interface SettingsResponse {
  user: User;
  connections: {
    zoom: ConnectionStatus;
    jira: ConnectionStatus;
  };
}
