import { FormEvent, useEffect, useState } from "react";
import {
  Activity,
  Bell,
  Brain,
  CheckCircle2,
  Download,
  FileText,
  Pencil,
  Play,
  Plus,
  Settings,
  Shield,
  Terminal,
  Trash2,
  X,
} from "lucide-react";
import type {
  ActivityLogItem,
  DocumentItem,
  MemoryItem,
  SettingsSummary,
  TaskItem,
} from "../types";
import {
  approveAction,
  cancelAction,
  createMemory,
  createTask,
  deleteDocument,
  deleteMemory,
  deleteTask,
  exportAllData,
  fetchLogs,
  fetchOllamaStatus,
  fetchProviderInfo,
  fetchSettingsSummary,
  listDocuments,
  listMemories,
  listTasks,
  rejectAction,
  runAutomation,
  switchAiProvider,
  testAiConnection,
  updateMemory,
  updateTaskStatus,
} from "../services/api";

interface WorkspaceDrawerProps {
  open: boolean;
  onClose: () => void;
  wakeWord: string;
  onWakeWordChange: (next: string) => void;
}

type DrawerTab = "tasks" | "memory" | "docs" | "automation" | "activity" | "settings";

export function WorkspaceDrawer({
  open,
  onClose,
  wakeWord,
  onWakeWordChange,
}: WorkspaceDrawerProps) {
  const [tab, setTab] = useState<DrawerTab>("tasks");
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [memories, setMemories] = useState<MemoryItem[]>([]);
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [logs, setLogs] = useState<ActivityLogItem[]>([]);
  const [settingsSummary, setSettingsSummary] = useState<SettingsSummary | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [taskTitle, setTaskTitle] = useState("");
  const [taskMinutes, setTaskMinutes] = useState("");
  const [memoryKey, setMemoryKey] = useState("");
  const [memoryContent, setMemoryContent] = useState("");
  const [memoryExpiryDays, setMemoryExpiryDays] = useState("");
  const [editingMemoryId, setEditingMemoryId] = useState<string | null>(null);

  const [autoAction, setAutoAction] = useState("open_app");
  const [autoValue, setAutoValue] = useState("notepad");
  const [pendingConfirm, setPendingConfirm] = useState<{ id: string; action: string; value: string } | null>(null);
  const [autoResult, setAutoResult] = useState<string | null>(null);
  const [providerInfo, setProviderInfo] = useState<{ configured: boolean; mode: string; model: string; base_url: string } | null>(null);
  const [ollamaStatus, setOllamaStatus] = useState<{ running: boolean; models: string[]; error?: string | null } | null>(null);
  const [selectedOllamaModel, setSelectedOllamaModel] = useState("qwen3:4b");
  const [aiTestResult, setAiTestResult] = useState<string | null>(null);

  const refreshAll = async () => {
    try {
      const [t, m, d, l, s, p, o] = await Promise.all([
        listTasks(),
        listMemories(),
        listDocuments(),
        fetchLogs(40),
        fetchSettingsSummary(),
        fetchProviderInfo(),
        fetchOllamaStatus(),
      ]);
      setTasks(t.tasks);
      setMemories(m.memories);
      setDocuments(d.documents);
      setLogs(l.logs);
      setSettingsSummary(s);
      setProviderInfo(p);
      setOllamaStatus(o);
      if (o?.models?.length && !o.models.includes(selectedOllamaModel)) {
        setSelectedOllamaModel(o.models[0]);
      }
    } catch {
      // Keep previous state if backend is unreachable
    }
  };

  useEffect(() => {
    if (open) {
      setErrorMsg(null);
      void refreshAll();
    }
  }, [open]);

  if (!open) return null;

  const handleAddTask = async (e: FormEvent) => {
    e.preventDefault();
    if (!taskTitle.trim()) return;
    const mins = taskMinutes.trim() ? Number(taskMinutes) : undefined;
    await createTask(taskTitle.trim(), Number.isFinite(mins) ? mins : undefined);
    setTaskTitle("");
    setTaskMinutes("");
    await refreshAll();
  };

  const handleAddMemory = async (e: FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    if (!memoryKey.trim() || !memoryContent.trim()) return;
    const exp = memoryExpiryDays.trim() ? Number(memoryExpiryDays) : undefined;
    try {
      if (editingMemoryId) {
        await updateMemory(editingMemoryId, {
          key: memoryKey.trim(),
          content: memoryContent.trim(),
          expires_in_days: Number.isFinite(exp) ? exp : undefined,
        });
        setEditingMemoryId(null);
      } else {
        await createMemory(memoryKey.trim(), memoryContent.trim());
      }
      setMemoryKey("");
      setMemoryContent("");
      setMemoryExpiryDays("");
      await refreshAll();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not save memory.");
    }
  };

  const handlePrepareAutomation = async () => {
    setErrorMsg(null);
    setAutoResult(null);
    try {
      const res = await runAutomation(autoAction, autoValue);
      if (res.status === "approval_required" && res.approval) {
        setPendingConfirm({
          id: res.approval.id,
          action: res.approval.action,
          value: res.approval.value,
        });
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not prepare action.");
    }
  };

  const handleConfirmAutomation = async () => {
    if (!pendingConfirm) return;
    setErrorMsg(null);
    setAutoResult(null);
    try {
      const res = await approveAction(pendingConfirm.id, pendingConfirm.action, pendingConfirm.value);
      setAutoResult(JSON.stringify(res.result));
      setPendingConfirm(null);
      await refreshAll();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Automation action failed.");
      setPendingConfirm(null);
    }
  };

  const handleRejectAutomation = async () => {
    if (!pendingConfirm) return;
    try {
      await rejectAction(pendingConfirm.id);
      setPendingConfirm(null);
      await refreshAll();
    } catch {
      setPendingConfirm(null);
    }
  };

  const handleCancelAutomation = async () => {
    if (!pendingConfirm) return;
    try {
      await cancelAction(pendingConfirm.id);
      setPendingConfirm(null);
      await refreshAll();
    } catch {
      setPendingConfirm(null);
    }
  };

  const handleExport = async () => {
    try {
      const data = await exportAllData();
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `jarvis-export-${new Date().toISOString().slice(0, 10)}.json`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Export failed.");
    }
  };

  return (
    <div className="drawer-backdrop" onClick={onClose}>
      <aside className="workspace-drawer panel" onClick={(e) => e.stopPropagation()}>
        <header className="panel-header">
          <div>
            <span className="eyebrow">COMMAND CENTER</span>
            <h2>Workspace & Controls</h2>
          </div>
          <button type="button" className="history-button" onClick={onClose} aria-label="Close drawer">
            <X size={15} />
          </button>
        </header>

        <div className="drawer-tabs-grid">
          <button type="button" className={tab === "tasks" ? "active" : ""} onClick={() => setTab("tasks")}>
            <Bell size={12} /> Tasks
          </button>
          <button type="button" className={tab === "memory" ? "active" : ""} onClick={() => setTab("memory")}>
            <Brain size={12} /> Memory
          </button>
          <button type="button" className={tab === "docs" ? "active" : ""} onClick={() => setTab("docs")}>
            <FileText size={12} /> Docs
          </button>
          <button type="button" className={tab === "automation" ? "active" : ""} onClick={() => setTab("automation")}>
            <Terminal size={12} /> Auto
          </button>
          <button type="button" className={tab === "activity" ? "active" : ""} onClick={() => setTab("activity")}>
            <Activity size={12} /> Logs
          </button>
          <button type="button" className={tab === "settings" ? "active" : ""} onClick={() => setTab("settings")}>
            <Settings size={12} /> Settings
          </button>
        </div>

        <div className="drawer-body">
          {errorMsg && <div className="drawer-alert">{errorMsg}</div>}

          {tab === "tasks" && (
            <>
              <form className="drawer-form" onSubmit={handleAddTask}>
                <input
                  value={taskTitle}
                  onChange={(e) => setTaskTitle(e.target.value)}
                  placeholder="Task or reminder title..."
                />
                <input
                  type="number"
                  min={0}
                  value={taskMinutes}
                  onChange={(e) => setTaskMinutes(e.target.value)}
                  placeholder="Due in mins (optional)"
                />
                <button type="submit">
                  <Plus size={14} /> Add Task
                </button>
              </form>
              <div className="drawer-list">
                {tasks.map((item) => (
                  <div className="drawer-item" key={item.id}>
                    <div>
                      <strong className={item.status === "completed" ? "completed-text" : ""}>
                        {item.title}
                      </strong>
                      <span>
                        {item.status.toUpperCase()}
                        {item.due_at
                          ? ` · Due ${new Date(item.due_at).toLocaleTimeString([], {
                              hour: "2-digit",
                              minute: "2-digit",
                            })}`
                          : ""}
                      </span>
                    </div>
                    <div className="drawer-actions">
                      {item.status !== "completed" && (
                        <button
                          type="button"
                          onClick={async () => {
                            await updateTaskStatus(item.id, "completed");
                            await refreshAll();
                          }}
                          title="Mark completed"
                        >
                          <CheckCircle2 size={14} />
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={async () => {
                          await deleteTask(item.id);
                          await refreshAll();
                        }}
                        title="Delete task"
                      >
                        <Trash2 size={14} />
                      </button>
                    </div>
                  </div>
                ))}
                {tasks.length === 0 && <p className="empty-hint">No tasks or reminders yet.</p>}
              </div>
            </>
          )}

          {tab === "memory" && (
            <>
              <form className="drawer-form" onSubmit={handleAddMemory}>
                <input
                  value={memoryKey}
                  onChange={(e) => setMemoryKey(e.target.value)}
                  placeholder="Topic / key (e.g. preference)..."
                />
                <input
                  value={memoryContent}
                  onChange={(e) => setMemoryContent(e.target.value)}
                  placeholder="Fact to remember (secrets blocked)..."
                />
                <input
                  type="number"
                  min={1}
                  value={memoryExpiryDays}
                  onChange={(e) => setMemoryExpiryDays(e.target.value)}
                  placeholder="Expires in days (optional)"
                />
                <button type="submit">
                  <Plus size={14} /> {editingMemoryId ? "Update Memory" : "Save Memory"}
                </button>
              </form>
              <div className="drawer-list">
                {memories.map((item) => (
                  <div className="drawer-item" key={item.id}>
                    <div>
                      <strong>{item.key}</strong>
                      <span>{item.content}</span>
                    </div>
                    <div className="drawer-actions">
                      <button
                        type="button"
                        onClick={() => {
                          setEditingMemoryId(item.id);
                          setMemoryKey(item.key);
                          setMemoryContent(item.content);
                        }}
                        title="Edit memory"
                      >
                        <Pencil size={14} />
                      </button>
                      <button
                        type="button"
                        onClick={async () => {
                          await deleteMemory(item.id);
                          await refreshAll();
                        }}
                        title="Delete memory"
                      >
                        <Trash2 size={14} />
                      </button>
                    </div>
                  </div>
                ))}
                {memories.length === 0 && <p className="empty-hint">No saved memories yet.</p>}
              </div>
            </>
          )}

          {tab === "docs" && (
            <div className="drawer-list">
              {documents.map((doc) => (
                <div className="drawer-item" key={doc.id}>
                  <div>
                    <strong>{doc.name}</strong>
                    <span>
                      {doc.media_type} · {doc.content.length.toLocaleString()} chars
                    </span>
                  </div>
                  <div className="drawer-actions">
                    <button
                      type="button"
                      onClick={async () => {
                        await deleteDocument(doc.id);
                        await refreshAll();
                      }}
                      title="Delete document"
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                </div>
              ))}
              {documents.length === 0 && (
                <p className="empty-hint">Upload PDF, DOCX, TXT, MD, or images via the paperclip button in chat.</p>
              )}
            </div>
          )}

          {tab === "automation" && (
            <div className="drawer-form">
              <label className="field-label">Action</label>
              <select
                className="drawer-select"
                value={autoAction}
                onChange={(e) => setAutoAction(e.target.value)}
              >
                <option value="open_app">open_app (notepad, calculator, vscode, terminal, chrome...)</option>
                <option value="open_url">open_url (https://...)</option>
                <option value="open_folder">open_folder (Windows path)</option>
                <option value="media_control">media_control (mute, volume_up, volume_down, play_pause)</option>
                <option value="set_clipboard">set_clipboard</option>
                <option value="get_clipboard">get_clipboard</option>
                <option value="search_files">search_files (folder|query)</option>
              </select>
              <input
                value={autoValue}
                onChange={(e) => setAutoValue(e.target.value)}
                placeholder="Action value (e.g. notepad)"
              />
              <button
                type="button"
                onClick={handlePrepareAutomation}
              >
                <Play size={14} /> Request Approval
              </button>

              {pendingConfirm && (
                <div className="confirm-box">
                  <p>
                    Confirm execution of <strong>{pendingConfirm.action}</strong> with value{" "}
                    <code>{pendingConfirm.value || "(empty)"}</code>?
                  </p>
                  <div className="confirm-actions">
                    <button type="button" onClick={handleConfirmAutomation}>
                      Approve & Run
                    </button>
                    <button type="button" onClick={handleRejectAutomation}>
                      Reject
                    </button>
                    <button type="button" onClick={handleCancelAutomation}>
                      Cancel
                    </button>
                  </div>
                </div>
              )}

              {autoResult && <div className="drawer-item"><span>{autoResult}</span></div>}
            </div>
          )}

          {tab === "activity" && (
            <div className="drawer-list">
              {logs.map((entry) => (
                <div className="drawer-item" key={entry.id}>
                  <div>
                    <strong>
                      [{entry.category.toUpperCase()}] {entry.action} ({entry.status})
                    </strong>
                    <span>
                      {entry.detail || "—"} ·{" "}
                      {new Date(entry.created_at).toLocaleTimeString([], {
                        hour: "2-digit",
                        minute: "2-digit",
                        second: "2-digit",
                      })}
                    </span>
                  </div>
                </div>
              ))}
              {logs.length === 0 && <p className="empty-hint">No recent activity logged yet.</p>}
            </div>
          )}

          {tab === "settings" && (
            <div className="drawer-list">
              <div className="drawer-item">
                <div>
                  <strong><Shield size={12} /> Security & Runtime</strong>
                  <span>
                    AI: {settingsSummary?.ai_configured ? `${settingsSummary.ai_model} (Connected)` : "Not configured (.env JARVIS_AI_API_KEY)"}
                  </span>
                  <span>Automation: {settingsSummary?.automation_enabled ? "Enabled" : "Disabled (JARVIS_AUTOMATION_ENABLED=false)"}</span>
                  <span>API Auth Token: {settingsSummary?.auth_enabled ? "Enabled" : "Optional / Off"}</span>
                  <span>Database: {settingsSummary?.database_engine?.toUpperCase() ?? "SQLITE"}</span>
                </div>
              </div>

              <div className="drawer-form">
                <label className="field-label">AI Provider & Local Ollama</label>
                <div className="drawer-item">
                  <div>
                    <strong>Active: {providerInfo?.mode?.toUpperCase() ?? "—"} ({providerInfo?.model ?? "—"})</strong>
                    <span>
                      Ollama: {ollamaStatus?.running ? `Running (${ollamaStatus.models.length} models)` : ollamaStatus?.error || "Not detected"}
                    </span>
                  </div>
                </div>
                {ollamaStatus?.models && ollamaStatus.models.length > 0 && (
                  <select
                    className="drawer-select"
                    value={selectedOllamaModel}
                    onChange={(e) => setSelectedOllamaModel(e.target.value)}
                  >
                    {ollamaStatus.models.map((m) => (
                      <option key={m} value={m}>{m}</option>
                    ))}
                  </select>
                )}
                <div className="confirm-actions">
                  <button
                    type="button"
                    onClick={async () => {
                      setErrorMsg(null);
                      try {
                        const info = await switchAiProvider("ollama", selectedOllamaModel);
                        setProviderInfo(info);
                      } catch (err) {
                        setErrorMsg(err instanceof Error ? err.message : "Switch failed");
                      }
                    }}
                  >
                    Use Ollama ({selectedOllamaModel})
                  </button>
                  <button
                    type="button"
                    onClick={async () => {
                      setErrorMsg(null);
                      try {
                        const info = await switchAiProvider("cloud");
                        setProviderInfo(info);
                      } catch (err) {
                        setErrorMsg(err instanceof Error ? err.message : "Switch failed");
                      }
                    }}
                  >
                    Use Cloud AI
                  </button>
                </div>
                <button
                  type="button"
                  onClick={async () => {
                    setAiTestResult("Testing...");
                    try {
                      const res = await testAiConnection();
                      setAiTestResult(res.ok ? `Connected (${res.model}): ${res.sample}` : `Failed: ${res.error}`);
                    } catch (err) {
                      setAiTestResult(err instanceof Error ? err.message : "Test failed");
                    }
                  }}
                >
                  Test AI Connection
                </button>
                {aiTestResult && <div className="drawer-item"><span>{aiTestResult}</span></div>}
              </div>

              <div className="drawer-form">
                <label className="field-label">Wake Phrase</label>
                <input
                  value={wakeWord}
                  onChange={(e) => onWakeWordChange(e.target.value)}
                  placeholder="Hey JARVIS"
                />
              </div>

              <div className="drawer-form">
                <button type="button" onClick={handleExport}>
                  <Download size={14} /> Export All Data (JSON)
                </button>
              </div>
            </div>
          )}
        </div>
      </aside>
    </div>
  );
}
