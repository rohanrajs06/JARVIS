import { useEffect, useRef, useState } from "react";

const WS_URL = import.meta.env.VITE_JARVIS_WS_URL ?? "ws://127.0.0.1:8000/ws";

export function useJarvisSocket() {
  const socketRef = useRef<WebSocket | null>(null);
  const [connected, setConnected] = useState(false);
  const [lastMessage, setLastMessage] = useState<Record<string, unknown> | null>(null);

  useEffect(() => {
    let active = true;
    let retryMs = 1000;
    let retryTimer: number | undefined;

    const connect = () => {
      if (!active) return;
      const socket = new WebSocket(WS_URL);
      socketRef.current = socket;

      socket.onopen = () => {
        if (!active) return;
        setConnected(true);
        retryMs = 1000;
      };
      socket.onmessage = (event) => {
        if (!active) return;
        try {
          setLastMessage(JSON.parse(event.data));
        } catch {
          // Ignore malformed JSON frames
        }
      };
      socket.onclose = () => {
        if (!active) return;
        setConnected(false);
        retryTimer = window.setTimeout(connect, retryMs);
        retryMs = Math.min(retryMs * 2, 15000);
      };
      socket.onerror = () => {
        if (!active) return;
        setConnected(false);
      };
    };

    connect();
    return () => {
      active = false;
      if (retryTimer !== undefined) window.clearTimeout(retryTimer);
      socketRef.current?.close();
    };
  }, []);

  const send = (text: string, conversationId?: string) => {
    if (socketRef.current?.readyState === WebSocket.OPEN) {
      socketRef.current.send(JSON.stringify({ text, conversation_id: conversationId }));
      return true;
    }
    return false;
  };

  return { connected, lastMessage, send };
}
