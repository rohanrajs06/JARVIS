import type { ModuleState } from "../types";

interface StatusChipProps {
  label: string;
  state: ModuleState;
}

const LABELS: Record<ModuleState, string> = {
  connected: "Connected",
  disconnected: "Disconnected",
  unavailable: "Unavailable",
  not_configured: "Not configured",
  initializing: "Initializing",
  degraded: "Degraded",
  error: "Error",
  offline: "Offline",
};

export function StatusChip({ label, state }: StatusChipProps) {
  return (
    <div className="status-chip">
      <span className={`status-dot ${state}`} />
      <span>{label}</span>
      <strong>{LABELS[state] ?? state}</strong>
    </div>
  );
}
