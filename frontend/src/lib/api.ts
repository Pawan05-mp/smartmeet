/* ------------------------------------------------------------------ api.ts
   Thin typed wrapper around Axios that:
   - reads NEXT_PUBLIC_API_BASE (defaults to /api — routed through Netlify Functions)
   - injects the JWT Bearer token from localStorage
   - exports typed helpers for every backend endpoint
------------------------------------------------------------------ */
import axios from "axios";

const BASE = process.env.NEXT_PUBLIC_API_BASE ?? "/api";

// Direct backend URL — used for large file uploads to bypass the Netlify proxy
// 6 MB body limit.  Set NEXT_PUBLIC_BACKEND_URL in Netlify env vars to your
// Render backend URL e.g. https://smartmeet-ejow.onrender.com
// Falls back to BASE (the proxy) when not configured.
const DIRECT_BACKEND = (process.env.NEXT_PUBLIC_BACKEND_URL ?? "").replace(/\/+$/, "");

export const apiClient = axios.create({ baseURL: BASE });

// Inject JWT on every request
apiClient.interceptors.request.use((cfg) => {
  if (typeof window !== "undefined") {
    const token = localStorage.getItem("sm_token");
    if (token) {
      if (cfg.headers && typeof (cfg.headers as any).set === "function") {
        (cfg.headers as any).set("Authorization", `Bearer ${token}`);
      } else if (cfg.headers) {
        cfg.headers["Authorization"] = `Bearer ${token}`;
      }
    }
  }
  return cfg;
});

// ------------------------------------------------------------------ Auth
export interface TokenResponse { access_token: string; token_type: string; user?: UserResponse }
export interface UserResponse { id: number; username: string; email: string }

export const authApi = {
  register: (username: string, password: string, email?: string) =>
    apiClient.post<UserResponse>("/auth/register", { username, password, email }),
  login: (username: string, password: string) => {
    const form = new URLSearchParams();
    form.append("username", username);
    form.append("password", password);
    return apiClient.post<TokenResponse>("/auth/token", form, {
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
    });
  },
  me: () => apiClient.get<UserResponse>("/auth/me"),
};

// ------------------------------------------------------------------ Dashboard
export interface DashboardData {
  meetings_count: number;
  task_counts: Record<string, number>;
  upcoming_deadlines: TaskItem[];
  overdue_tasks: TaskItem[];
  recent_meetings: RecentMeeting[];
}
export interface RecentMeeting {
  id: number; title: string; created_at: string; source_type: string;
  task_count: number; summary_excerpt: string;
}
export const dashboardApi = {
  get: () => apiClient.get<DashboardData>("/dashboard"),
};

// ------------------------------------------------------------------ Meetings
export interface MeetingListItem {
  id: number; title: string; source_type: string; source_filename: string;
  language: string; engine: string; follow_up_date: string | null;
  created_at: string; task_count: number; summary: string; mode: string;
}
export interface MeetingDetail extends MeetingListItem {
  transcript: string;
  analysis: {
    summary: string; topics: string[]; key_discussions: string[];
    decisions: string[]; follow_up_date: string | null; mode: string;
    action_items: ActionItem[];
  };
  tasks: TaskItem[];
}
export interface ActionItem {
  task: string; owner: string | null; owner_confidence: "high" | "low";
  due_date: string | null; priority: string | null; evidence: string;
}
export interface SaveMeetingPayload {
  title: string; source_filename?: string; source_type: string;
  language: string; engine: string; transcript: string; analysis: object;
  follow_up_date?: string | null; action_items: ActionItem[];
}

export const meetingsApi = {
  list: () => apiClient.get<MeetingListItem[]>("/meetings"),
  get: (id: number) => apiClient.get<MeetingDetail>(`/meetings/${id}`),
  delete: (id: number) => apiClient.delete(`/meetings/${id}`),
  upload: (file: File, language: string) => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("language", language);
    // Use the direct backend URL to bypass Netlify Function's 6 MB body limit.
    // Falls back to the proxy if NEXT_PUBLIC_BACKEND_URL is not set.
    const uploadBase = DIRECT_BACKEND ? `${DIRECT_BACKEND}/api` : BASE;
    return axios.post<{
      transcript: string; language: string; engine: string; model: string; cached: boolean; source_type: string;
    }>(`${uploadBase}/meetings/upload`, fd);
  },
  analyze: (transcript: string, meeting_date?: string, force_mock?: boolean) =>
    apiClient.post<ActionItem[] & { summary: string; topics: string[]; key_discussions: string[]; decisions: string[]; follow_up_date: string | null; mode: string }>(
      "/meetings/analyze", { transcript, meeting_date, force_mock }
    ),
  save: (payload: SaveMeetingPayload) => apiClient.post<{ meeting_id: number }>("/meetings/save", payload),
  engineStatus: () => apiClient.get<{ transcription: object; analysis: object }>("/meetings/engine/status"),
  sample: (name: "team_standup" | "sprint_retro") => apiClient.get<{ name: string; transcript: string }>(`/meetings/sample/${name}`),
  downloadMinutes: (id: number) => `${BASE}/meetings/${id}/minutes`,
  downloadIcs: (id: number) => `${BASE}/meetings/${id}/ics`,
};

// ------------------------------------------------------------------ Tasks
export interface TaskItem {
  id: number; meeting_id: number; description: string; owner: string;
  owner_confidence: string; due_date: string | null; priority: string;
  status: string; effective_status: string; is_overdue: boolean;
  evidence: string; trello_card_id: string; trello_url: string;
  created_at: string; updated_at: string; meeting_title?: string;
}
export interface TaskUpdate {
  description?: string; owner?: string; owner_confidence?: string;
  due_date?: string; priority?: string; status?: string;
}

export const tasksApi = {
  list: (params?: { meeting_id?: number; status?: string; owner?: string }) =>
    apiClient.get<TaskItem[]>("/tasks", { params }),
  update: (id: number, body: TaskUpdate) => apiClient.patch<TaskItem>(`/tasks/${id}`, body),
  pushTrello: (task_ids: number[]) => apiClient.post("/tasks/trello-push", { task_ids }),
  downloadIcs: (task_ids: number[]) => apiClient.post("/tasks/ics", { task_ids }, { responseType: "blob" }),
  notify: (task_ids: number[], channel: string, recipient?: string) =>
    apiClient.post("/tasks/notify", { task_ids, channel, recipient }),
  overdueReminders: (channel: string, recipient?: string) =>
    apiClient.post("/tasks/overdue-reminders", null, { params: { channel, recipient } }),
};

// ------------------------------------------------------------------ Settings
export const settingsApi = {
  get: () => apiClient.get("/settings"),
  saveTrello: (key: string, token: string, list_id: string) =>
    apiClient.post("/settings/trello", { key, token, list_id }),
  testTrello: () => apiClient.post("/settings/trello/test"),
  fetchTrelloLists: () => apiClient.get<{ lists: { board: string; list: string; id: string }[]; error?: string }>("/settings/trello/lists"),
  saveSmtp: (data: object) => apiClient.post("/settings/smtp", data),
  testSmtp: (to: string) => apiClient.post("/settings/smtp/test", { to }),
  saveSlack: (webhook_url: string) => apiClient.post("/settings/slack", { webhook_url }),
  testSlack: () => apiClient.post("/settings/slack/test"),
  seedDemo: () => apiClient.post("/integrations/seed-demo"),
};
