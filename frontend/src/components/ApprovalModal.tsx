import { useState } from "react";
import { AlertTriangle, Check, ShieldOff, X } from "lucide-react";
import type { PendingApproval } from "../types";
import { approveAction, cancelAction, rejectAction } from "../services/api";

interface ApprovalModalProps {
  approval: PendingApproval | null;
  onResolved: (message: string) => void;
  onClose: () => void;
}

export function ApprovalModal({ approval, onResolved, onClose }: ApprovalModalProps) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!approval) return null;

  const handleApprove = async () => {
    setBusy(true);
    setError(null);
    try {
      const res = await approveAction(approval.id, approval.action, approval.value);
      onResolved(`Approved & executed ${approval.action}: ${JSON.stringify(res.result)}`);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Approval failed");
    } finally {
      setBusy(false);
    }
  };

  const handleReject = async () => {
    setBusy(true);
    setError(null);
    try {
      await rejectAction(approval.id);
      onResolved(`Rejected action: ${approval.action}`);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Reject failed");
    } finally {
      setBusy(false);
    }
  };

  const handleCancel = async () => {
    setBusy(true);
    try {
      await cancelAction(approval.id);
      onResolved(`Cancelled action: ${approval.action}`);
      onClose();
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="drawer-backdrop">
      <div className="panel approval-modal" role="dialog" aria-modal="true">
        <header className="panel-header">
          <div>
            <span className="eyebrow">SECURITY CHECKPOINT</span>
            <h2>Action Approval Required</h2>
          </div>
          <AlertTriangle size={18} color="#ff9e62" />
        </header>
        <div className="approval-body">
          <p>
            Source: <strong>{approval.source.toUpperCase()}</strong> requested computer-control action:
          </p>
          <div className="approval-details">
            <div><span>Action</span><strong>{approval.action}</strong></div>
            <div><span>Argument</span><code>{approval.value || "(none)"}</code></div>
            <div><span>Expires</span><strong>{new Date(approval.expires_at).toLocaleTimeString()}</strong></div>
          </div>
          {error && <div className="drawer-alert">{error}</div>}
          <div className="approval-buttons">
            <button type="button" className="btn-approve" disabled={busy} onClick={handleApprove}>
              <Check size={14} /> Approve & Execute
            </button>
            <button type="button" className="btn-reject" disabled={busy} onClick={handleReject}>
              <ShieldOff size={14} /> Reject
            </button>
            <button type="button" className="btn-cancel" disabled={busy} onClick={handleCancel}>
              <X size={14} /> Cancel
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
