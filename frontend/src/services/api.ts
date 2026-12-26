import type {
  AppStatus,
  ConversationSummary,
  DocumentItem,
  MemoryItem,
  PendingApproval,
  SystemTelemetry,
  TaskItem,
} from "../types";

const API_BASE = import.meta.env.VITE_JARVIS_API_URL ?? "http://127.0.0.1:8000";

function getCookie(name: string): string | undefined {
  const match = document.cookie.match(new RegExp(`(?:^|; )${name}=([^;]*)`));
  return match ? decodeURIComponent(match[1]) : undefined;
}

function apiFetch(path: string, init: RequestInit = {}) {
  const headers = new Headers(init.headers);
  const method = (init.method ?? "GET").toUpperCase();
  if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
    const csrf = getCookie("jarvis_csrf");
    if (csrf) headers.set("X-CSRF-Token", csrf);
  }
  return fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
    credentials: "include",
  });
}

function jsonHeaders(): HeadersInit {
  return { "Content-Type": "application/json" };
}

export async function fetchAuthStatus(): Promise<{ auth_required: boolean; authenticated: boolean }> {
  const response = await apiFetch("/api/auth/status");
  if (!response.ok) throw new Error(`Auth status failed with ${response.status}`);
  return response.json();
}

export async function unlockSession(token: string): Promise<{ authenticated: boolean }> {
  const response = await apiFetch("/api/auth/session", {
    method: "POST",
    headers: jsonHeaders(),
    body: JSON.stringify({ token }),
  });
  if (!response.ok) {
    const detail = await response.json().catch(() => ({}));
    throw new Error(detail.detail || "Invalid API token");
  }
  return response.json();
}

export async function logoutSession() {
  const response = await apiFetch("/api/auth/logout", { method: "POST" });
  return response.json();
}

export async function fetchStatus(): Promise<AppStatus> {
  const response = await apiFetch("/api/status");
  if (!response.ok) {
    throw new Error(`Status request failed with ${response.status}`);
  }
  return response.json();
}

export async function fetchTelemetry(): Promise<SystemTelemetry> {
  const response = await apiFetch("/api/system/telemetry");
  if (!response.ok) {
    throw new Error(`Telemetry request failed with ${response.status}`);
  }
  return response.json();
}

export async function sendChatMessage(text: string, conversationId?: string) {
  const response = await apiFetch("/api/chat", {
    method: "POST",
    headers: jsonHeaders(),
    body: JSON.stringify({ text, conversation_id: conversationId }),
  });
  if (!response.ok) {
    throw new Error(`Chat request failed with ${response.status}`);
  }
  return response.json();
}

export async function createConversation(title = "New conversation") {
  const response = await apiFetch("/api/conversations", {
    method: "POST",
    headers: jsonHeaders(),
    body: JSON.stringify({ title }),
  });
  if (!response.ok) throw new Error(`Conversation create failed with ${response.status}`);
  return response.json();
}

export async function listConversations(): Promise<{ conversations: ConversationSummary[] }> {
  const response = await apiFetch("/api/conversations");
  if (!response.ok) throw new Error(`Conversation list failed with ${response.status}`);
  return response.json();
}

export async function getConversation(id: string) {
  const response = await apiFetch(`/api/conversations/${encodeURIComponent(id)}`);
  if (!response.ok) throw new Error(`Conversation load failed with ${response.status}`);
  return response.json();
}

export async function deleteConversation(id: string) {
  const response = await apiFetch(`/api/conversations/${encodeURIComponent(id)}`, {
    method: "DELETE",
  });
  if (!response.ok) throw new Error(`Conversation delete failed with ${response.status}`);
  return response.json();
}

export async function uploadDocument(file: File): Promise<DocumentItem> {
  const form = new FormData();
  form.append("file", file);
  const response = await apiFetch("/api/documents/upload", {
    method: "POST",
    body: form,
  });
  if (!response.ok) {
    const detail = await response.json().catch(() => ({}));
    throw new Error(detail.detail || `Upload failed with ${response.status}`);
  }
  return response.json();
}

export async function listDocuments(q?: string): Promise<{ documents: DocumentItem[] }> {
  const url = q ? `/api/documents?q=${encodeURIComponent(q)}` : "/api/documents";
  const response = await apiFetch(url);
  if (!response.ok) throw new Error(`Documents list failed with ${response.status}`);
  return response.json();
}

export async function deleteDocument(id: string) {
  const response = await apiFetch(`/api/documents/${encodeURIComponent(id)}`, {
    method: "DELETE",
  });
  if (!response.ok) throw new Error(`Document delete failed with ${response.status}`);
  return response.json();
}

export async function listMemories(q?: string): Promise<{ memories: MemoryItem[] }> {
  const url = q ? `/api/memory?q=${encodeURIComponent(q)}` : "/api/memory";
  const response = await apiFetch(url);
  if (!response.ok) throw new Error(`Memories list failed with ${response.status}`);
  return response.json();
}

export async function createMemory(key: string, content: string): Promise<MemoryItem> {
  const response = await apiFetch("/api/memory", {
    method: "POST",
    headers: jsonHeaders(),
    body: JSON.stringify({ key, content }),
  });
  if (!response.ok) throw new Error(`Memory create failed with ${response.status}`);
  return response.json();
}

export async function updateMemory(
  id: string,
  payload: { key?: string; content?: string; expires_in_days?: number },
): Promise<MemoryItem> {
  const response = await apiFetch(`/api/memory/${encodeURIComponent(id)}`, {
    method: "PATCH",
    headers: jsonHeaders(),
    body: JSON.stringify(payload),
  });
  if (!response.ok) throw new Error(`Memory update failed with ${response.status}`);
  return response.json();
}

export async function deleteMemory(id: string) {
  const response = await apiFetch(`/api/memory/${encodeURIComponent(id)}`, {
    method: "DELETE",
  });
  if (!response.ok) throw new Error(`Memory delete failed with ${response.status}`);
  return response.json();
}

export async function listTasks(): Promise<{ tasks: TaskItem[] }> {
  const response = await apiFetch("/api/tasks");
  if (!response.ok) throw new Error(`Tasks list failed with ${response.status}`);
  return response.json();
}

export async function createTask(
  title: string,
  dueInMinutes?: number,
  notes = "",
): Promise<TaskItem> {
  const response = await apiFetch("/api/tasks", {
    method: "POST",
    headers: jsonHeaders(),
    body: JSON.stringify({
      title,
      notes,
      due_in_minutes: dueInMinutes ?? null,
    }),
  });
  if (!response.ok) throw new Error(`Task create failed with ${response.status}`);
  return response.json();
}

export async function updateTaskStatus(
  id: string,
  status: "pending" | "triggered" | "completed",
): Promise<TaskItem> {
  const response = await apiFetch(`/api/tasks/${encodeURIComponent(id)}`, {
    method: "PATCH",
    headers: jsonHeaders(),
    body: JSON.stringify({ status }),
  });
  if (!response.ok) throw new Error(`Task update failed with ${response.status}`);
  return response.json();
}

export async function deleteTask(id: string) {
  const response = await apiFetch(`/api/tasks/${encodeURIComponent(id)}`, {
    method: "DELETE",
  });
  if (!response.ok) throw new Error(`Task delete failed with ${response.status}`);
  return response.json();
}

export async function synthesizeSpeechUrl(text: string): Promise<string> {
  const response = await apiFetch("/api/voice/speak", {
    method: "POST",
    headers: jsonHeaders(),
    body: JSON.stringify({ text: text.slice(0, 1500) }),
  });
  if (!response.ok) {
    throw new Error(`TTS failed with ${response.status}`);
  }
  const blob = await response.blob();
  return URL.createObjectURL(blob);
}

export async function fetchLogs(limit = 40) {
  const response = await apiFetch(`/api/logs?limit=${limit}`);
  if (!response.ok) throw new Error(`Logs fetch failed with ${response.status}`);
  return response.json();
}

export async function fetchSettingsSummary() {
  const response = await apiFetch("/api/settings/summary");
  if (!response.ok) throw new Error(`Settings fetch failed with ${response.status}`);
  return response.json();
}

export async function exportAllData() {
  const response = await apiFetch("/api/export");
  if (!response.ok) throw new Error(`Export failed with ${response.status}`);
  return response.json();
}

export async function runAutomation(action: string, value = "", approvalId?: string) {
  const response = await apiFetch("/api/automation", {
    method: "POST",
    headers: jsonHeaders(),
    body: JSON.stringify({ action, value, approval_id: approvalId }),
  });
  if (!response.ok) {
    const detail = await response.json().catch(() => ({}));
    throw new Error(detail.detail || `Automation failed with ${response.status}`);
  }
  return response.json();
}

export async function listApprovals(status?: string): Promise<{ approvals: PendingApproval[] }> {
  const url = status ? `/api/approvals?status=${encodeURIComponent(status)}` : "/api/approvals";
  const response = await apiFetch(url);
  if (!response.ok) throw new Error(`Approvals fetch failed with ${response.status}`);
  return response.json();
}

export async function approveAction(approvalId: string, action?: string, value?: string) {
  const response = await apiFetch(`/api/approvals/${encodeURIComponent(approvalId)}/approve`, {
    method: "POST",
    headers: jsonHeaders(),
    body: JSON.stringify({ action, value }),
  });
  if (!response.ok) {
    const detail = await response.json().catch(() => ({}));
    throw new Error(detail.detail || `Approval failed with ${response.status}`);
  }
  return response.json();
}

export async function rejectAction(approvalId: string, reason = "Rejected by user") {
  const response = await apiFetch(`/api/approvals/${encodeURIComponent(approvalId)}/reject`, {
    method: "POST",
    headers: jsonHeaders(),
    body: JSON.stringify({ reason }),
  });
  if (!response.ok) {
    const detail = await response.json().catch(() => ({}));
    throw new Error(detail.detail || `Reject failed with ${response.status}`);
  }
  return response.json();
}

export async function cancelAction(approvalId: string) {
  const response = await apiFetch(`/api/approvals/${encodeURIComponent(approvalId)}/cancel`, {
    method: "POST",
  });
  if (!response.ok) {
    const detail = await response.json().catch(() => ({}));
    throw new Error(detail.detail || `Cancel failed with ${response.status}`);
  }
  return response.json();
}

export async function analyzeImage(file: File, prompt = "Describe and analyze this image.") {
  const form = new FormData();
  form.append("file", file);
  form.append("prompt", prompt);
  const response = await apiFetch("/api/vision/analyze", {
    method: "POST",
    body: form,
  });
  if (!response.ok) {
    const detail = await response.json().catch(() => ({}));
    throw new Error(detail.detail || `Vision analysis failed with ${response.status}`);
  }
  return response.json();
}

export async function fetchProviderInfo() {
  const response = await apiFetch("/api/ai/provider");
  if (!response.ok) throw new Error(`Provider info failed with ${response.status}`);
  return response.json();
}

export async function fetchOllamaStatus(host = "http://127.0.0.1:11434") {
  const response = await apiFetch(`/api/ai/ollama/status?host=${encodeURIComponent(host)}`);
  if (!response.ok) throw new Error(`Ollama status failed with ${response.status}`);
  return response.json();
}

export async function switchAiProvider(mode: "cloud" | "ollama", model?: string, baseUrl?: string) {
  const response = await apiFetch("/api/ai/provider/switch", {
    method: "POST",
    headers: jsonHeaders(),
    body: JSON.stringify({ mode, model, base_url: baseUrl }),
  });
  if (!response.ok) {
    const detail = await response.json().catch(() => ({}));
    throw new Error(detail.detail || `Provider switch failed with ${response.status}`);
  }
  return response.json();
}

export async function testAiConnection() {
  const response = await apiFetch("/api/ai/test", { method: "POST" });
  if (!response.ok) throw new Error(`AI test failed with ${response.status}`);
  return response.json();
}
