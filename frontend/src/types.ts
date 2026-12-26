export type ConnectionState = "starting" | "connected" | "offline";

export type ModuleState =
  | "connected"
  | "disconnected"
  | "unavailable"
  | "not_configured"
  | "initializing"
  | "degraded"
  | "error"
  | "offline";

export interface AppStatus {
  name: string;
  phase: number;
  backend: "online" | "offline";
  ai: ModuleState;
  voice: ModuleState;
  memory: ModuleState;
  automation: ModuleState;
  ollama?: ModuleState;
  database?: ModuleState;
  scheduler?: ModuleState;
  research?: ModuleState;
  timestamp: string;
  system: {
    operating_system: string;
    python: string;
  };
}

export interface SystemTelemetry {
  operating_system: string;
  os_release: string;
  python: string;
  hostname: string;
  cpu: { percent: number; cores: number };
  memory: { percent: number; used_gb: number; total_gb: number };
  disk: { percent: number; free_gb: number; total_gb: number };
  network: { bytes_sent_mb: number; bytes_recv_mb: number };
  battery: { percent: number; power_plugged: boolean; secs_left: number | null } | null;
  uptime_seconds: number;
  timestamp: string;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
  timestamp: string;
  toolsUsed?: string[];
}

export interface ConversationSummary {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  message_count: number;
}

export interface TaskItem {
  id: string;
  title: string;
  notes: string;
  due_at: string | null;
  status: "pending" | "triggered" | "completed";
  created_at: string;
}

export interface MemoryItem {
  id: string;
  key: string;
  content: string;
  created_at: string;
}

export interface DocumentItem {
  id: string;
  name: string;
  media_type: string;
  content: string;
  created_at: string;
}

export interface ActivityLogItem {
  id: string;
  category: string;
  action: string;
  detail: string;
  status: string;
  created_at: string;
}

export interface SettingsSummary {
  ai_configured: boolean;
  ai_base_url: string;
  ai_model: string;
  wake_word: string;
  automation_enabled: boolean;
  auth_enabled: boolean;
  database_engine: string;
}

export interface PendingApproval {
  id: string;
  action: string;
  value: string;
  source: string;
  status: "pending" | "executed" | "rejected" | "cancelled" | "expired";
  result: Record<string, unknown> | null;
  expires_at: string;
  created_at: string;
  decided_at: string | null;
}
