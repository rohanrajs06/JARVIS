import { FormEvent, useEffect, useState } from "react";
import { Activity, Cpu, Layers, Lock } from "lucide-react";
import { ApprovalModal } from "./components/ApprovalModal";
import { ChatPanel } from "./components/ChatPanel";
import { JarvisCore } from "./components/JarvisCore";
import { StatusChip } from "./components/StatusChip";
import { WorkspaceDrawer } from "./components/WorkspaceDrawer";
import { useJarvisSocket } from "./hooks/useJarvisSocket";
import { useVoiceRecognition } from "./hooks/useVoiceRecognition";
import { fetchAuthStatus, fetchStatus, fetchTelemetry, unlockSession } from "./services/api";
import type { AppStatus, ConnectionState, PendingApproval, SystemTelemetry } from "./types";

const emptyStatus: AppStatus = {
  name: "JARVIS",
  phase: 2,
  backend: "offline",
  ai: "not_configured",
  voice: "not_configured",
  memory: "not_configured",
  automation: "not_configured",
  timestamp: new Date().toISOString(),
  system: { operating_system: "Unknown", python: "Unknown" },
};

export default function App() {
  const [connection, setConnection] = useState<ConnectionState>("starting");
  const [status, setStatus] = useState<AppStatus>(emptyStatus);
  const [telemetry, setTelemetry] = useState<SystemTelemetry | null>(null);
  const [initializing, setInitializing] = useState(true);
  const [authLocked, setAuthLocked] = useState(false);
  const [unlockToken, setUnlockToken] = useState("");
  const [unlockError, setUnlockError] = useState<string | null>(null);
  const [pendingApproval, setPendingApproval] = useState<PendingApproval | null>(null);
  const [listening, setListening] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [wakeWord, setWakeWord] = useState(
    () => localStorage.getItem("jarvis_wake_word") || "Hey JARVIS",
  );
  const [voiceTranscript, setVoiceTranscript] = useState("");
  const [clock, setClock] = useState(new Date());
  const socket = useJarvisSocket();
  const voice = useVoiceRecognition(wakeWord, (text) => {
    setListening(true);
    setVoiceTranscript(text);
  });

  const handleWakeWordChange = (next: string) => {
    setWakeWord(next);
    localStorage.setItem("jarvis_wake_word", next);
  };

  useEffect(() => {
    if (
      socket.lastMessage?.type === "approval_required" &&
      socket.lastMessage.approval &&
      typeof socket.lastMessage.approval === "object"
    ) {
      setPendingApproval(socket.lastMessage.approval as PendingApproval);
    }
  }, [socket.lastMessage]);

  useEffect(() => {
    let active = true;
    const initialize = async () => {
      try {
        const auth = await fetchAuthStatus();
        if (!active) return;
        if (auth.auth_required && !auth.authenticated) {
          setAuthLocked(true);
          setConnection("connected");
          return;
        }
        setAuthLocked(false);
        const result = await fetchStatus();
        if (!active) return;
        setStatus(result);
        setConnection("connected");
      } catch {
        if (!active) return;
        setStatus(emptyStatus);
        setConnection("offline");
      } finally {
        window.setTimeout(() => active && setInitializing(false), 700);
      }
    };
    const refreshTelemetry = async () => {
      try {
        const data = await fetchTelemetry();
        if (active) setTelemetry(data);
      } catch {
        // Ignore transient telemetry errors
      }
    };

    initialize();
    refreshTelemetry();
    const interval = window.setInterval(initialize, 15000);
    const telemetryInterval = window.setInterval(refreshTelemetry, 5000);
    const clockInterval = window.setInterval(() => setClock(new Date()), 1000);
    return () => {
      active = false;
      window.clearInterval(interval);
      window.clearInterval(telemetryInterval);
      window.clearInterval(clockInterval);
    };
  }, []);

  const handleUnlock = async (event: FormEvent) => {
    event.preventDefault();
    setUnlockError(null);
    try {
      await unlockSession(unlockToken.trim());
      setUnlockToken("");
      setAuthLocked(false);
      const result = await fetchStatus();
      setStatus(result);
    } catch (err) {
      setUnlockError(err instanceof Error ? err.message : "Authentication failed");
    }
  };

  if (initializing) {
    return (
      <main className="startup">
        <div className="startup-core">
          <span>J</span>
        </div>
        <h1>JARVIS</h1>
        <p>Establishing secure backend connection</p>
        <div className="startup-line"><span /></div>
      </main>
    );
  }

  if (authLocked) {
    return (
      <main className="startup">
        <div className="panel unlock-panel">
          <header className="panel-header">
            <div>
              <span className="eyebrow">SECURITY</span>
              <h2>Unlock JARVIS Session</h2>
            </div>
            <Lock size={18} />
          </header>
          <form className="drawer-form" onSubmit={handleUnlock} style={{ padding: "16px" }}>
            <input
              type="password"
              value={unlockToken}
              onChange={(e) => setUnlockToken(e.target.value)}
              placeholder="Enter JARVIS API token..."
              autoFocus
            />
            {unlockError && <div className="drawer-alert">{unlockError}</div>}
            <button type="submit">Authenticate</button>
          </form>
        </div>
      </main>
    );
  }

  return (
    <main className="app-shell">
      <div className="grid-overlay" />
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark">J</div>
          <div>
            <span>JARVIS</span>
            <small>PERSONAL AI OS</small>
          </div>
        </div>

        <div className="clock">
          <strong>
            {clock.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
          </strong>
          <span>
            {clock.toLocaleDateString([], {
              weekday: "short",
              month: "short",
              day: "numeric",
            })}
          </span>
        </div>

        <div className="topbar-right">
          <button
            type="button"
            className="history-button"
            onClick={() => setDrawerOpen(true)}
            title="Open Tasks, Memory & Documents"
          >
            <Layers size={13} /> Workspace
          </button>
          <div className={`connection ${connection}`}>
            <span />
            {connection === "connected" ? "SYSTEM ONLINE" : "BACKEND OFFLINE"}
          </div>
        </div>
      </header>

      <section className="dashboard">
        <div className="left-column">
          <section className="panel status-panel">
            <header className="panel-header">
              <div>
                <span className="eyebrow">MODULE STATUS</span>
                <h2>Core Systems</h2>
              </div>
              <Activity size={18} />
            </header>
            <div className="status-list">
              <StatusChip label="Backend" state={connection === "connected" ? "connected" : "offline"} />
              <StatusChip label="AI Brain" state={status.ai} />
              <StatusChip label="Voice" state={status.voice} />
              <StatusChip label="Memory" state={status.memory} />
              <StatusChip label="Automation" state={status.automation} />
            </div>
          </section>

          <section className="panel system-panel">
            <header className="panel-header">
              <div>
                <span className="eyebrow">
                  TELEMETRY {telemetry ? `· ${new Date(telemetry.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })}` : ""}
                </span>
                <h2>{telemetry ? telemetry.hostname : "Environment"}</h2>
              </div>
              <Cpu size={18} />
            </header>
            <div className="telemetry-bars">
              <div className="telemetry-row">
                <div><span>CPU ({telemetry?.cpu.cores ?? "-"} cores)</span><strong>{telemetry ? `${telemetry.cpu.percent}%` : "--"}</strong></div>
                <div className="bar-track"><div className="bar-fill" style={{ width: `${telemetry?.cpu.percent ?? 0}%` }} /></div>
              </div>
              <div className="telemetry-row">
                <div><span>RAM ({telemetry ? `${telemetry.memory.used_gb}/${telemetry.memory.total_gb} GB` : "-"})</span><strong>{telemetry ? `${telemetry.memory.percent}%` : "--"}</strong></div>
                <div className="bar-track"><div className="bar-fill" style={{ width: `${telemetry?.memory.percent ?? 0}%` }} /></div>
              </div>
              <div className="telemetry-row">
                <div><span>DISK ({telemetry ? `${telemetry.disk.free_gb} GB free` : "-"})</span><strong>{telemetry ? `${telemetry.disk.percent}%` : "--"}</strong></div>
                <div className="bar-track"><div className="bar-fill" style={{ width: `${telemetry?.disk.percent ?? 0}%` }} /></div>
              </div>
              {telemetry?.battery && (
                <div className="telemetry-row">
                  <div><span>BATTERY {telemetry.battery.power_plugged ? "(AC)" : ""}</span><strong>{telemetry.battery.percent}%</strong></div>
                  <div className="bar-track"><div className="bar-fill" style={{ width: `${telemetry.battery.percent}%` }} /></div>
                </div>
              )}
            </div>
          </section>
        </div>

        <JarvisCore
          listening={voice.listening || listening || speaking}
          connected={socket.connected}
          onToggleListening={voice.supported ? voice.toggle : () => setListening((value) => !value)}
        />
        {voice.error && <div className="mic-error-banner">{voice.error}</div>}

        <ChatPanel
          socketConnected={socket.connected}
          socketLastMessage={socket.lastMessage}
          socketSend={socket.send}
          voiceTranscript={voiceTranscript}
          onSpeakingChange={setSpeaking}
        />
      </section>

      <WorkspaceDrawer
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        wakeWord={wakeWord}
        onWakeWordChange={handleWakeWordChange}
      />

      <ApprovalModal
        approval={pendingApproval}
        onResolved={() => {}}
        onClose={() => setPendingApproval(null)}
      />
    </main>
  );
}
