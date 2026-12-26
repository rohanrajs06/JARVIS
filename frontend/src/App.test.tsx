import { describe, expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { StatusChip } from "./components/StatusChip";
import { ApprovalModal } from "./components/ApprovalModal";

describe("JARVIS frontend components", () => {
  it("renders all StatusChip states accurately", () => {
    expect(renderToStaticMarkup(<StatusChip label="AI Brain" state="connected" />)).toContain("Connected");
    expect(renderToStaticMarkup(<StatusChip label="Ollama" state="unavailable" />)).toContain("Unavailable");
    expect(renderToStaticMarkup(<StatusChip label="Docs" state="degraded" />)).toContain("Degraded");
    expect(renderToStaticMarkup(<StatusChip label="DB" state="error" />)).toContain("Error");
    expect(renderToStaticMarkup(<StatusChip label="Auto" state="not_configured" />)).toContain("Not configured");
  });

  it("renders ApprovalModal only when a pending approval is provided", () => {
    expect(
      renderToStaticMarkup(
        <ApprovalModal approval={null} onResolved={() => {}} onClose={() => {}} />,
      ),
    ).toBe("");

    const html = renderToStaticMarkup(
      <ApprovalModal
        approval={{
          id: "apr-1",
          action: "open_app",
          value: "notepad",
          source: "ai",
          status: "pending",
          result: null,
          expires_at: new Date().toISOString(),
          created_at: new Date().toISOString(),
          decided_at: null,
        }}
        onResolved={() => {}}
        onClose={() => {}}
      />,
    );
    expect(html).toContain("Action Approval Required");
    expect(html).toContain("open_app");
    expect(html).toContain("notepad");
    expect(html).toContain("Approve &amp; Execute");
    expect(html).toContain("Reject");
  });
});
