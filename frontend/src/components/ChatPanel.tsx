import { ChangeEvent, FormEvent, useEffect, useRef, useState } from "react";
import { Paperclip, Plus, Send, Square, Trash2, Volume2, VolumeX } from "lucide-react";
import type { ChatMessage, ConversationSummary } from "../types";
import {
  analyzeImage,
  createConversation,
  deleteConversation,
  getConversation,
  listConversations,
  sendChatMessage,
  synthesizeSpeechUrl,
  uploadDocument,
} from "../services/api";

interface ChatPanelProps {
  socketConnected: boolean;
  socketLastMessage: Record<string, unknown> | null;
  socketSend: (text: string, conversationId?: string) => boolean;
  voiceTranscript?: string;
  onSpeakingChange?: (speaking: boolean) => void;
}

export function ChatPanel({
  socketConnected,
  socketLastMessage,
  socketSend,
  voiceTranscript,
  onSpeakingChange,
}: ChatPanelProps) {
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: "welcome",
      role: "system",
      content: "JARVIS Advanced OS initialized. Streaming, tools, voice & telemetry ready.",
      timestamp: new Date().toISOString(),
    },
  ]);
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [activeTool, setActiveTool] = useState<string | null>(null);
  const [streamingContent, setStreamingContent] = useState("");
  const [streamingTools, setStreamingTools] = useState<string[]>([]);
  const [voiceEnabled, setVoiceEnabled] = useState(true);
  const [speaking, setSpeaking] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [conversationId, setConversationId] = useState<string>();
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [historyOpen, setHistoryOpen] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  const stopSpeaking = () => {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current = null;
    }
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    setSpeaking(false);
    onSpeakingChange?.(false);
  };

  const speakReply = async (replyText: string) => {
    if (!voiceEnabled || !replyText.trim()) return;
    stopSpeaking();
    try {
      setSpeaking(true);
      onSpeakingChange?.(true);
      const url = await synthesizeSpeechUrl(replyText);
      const audio = new Audio(url);
      audioRef.current = audio;
      audio.onended = () => {
        URL.revokeObjectURL(url);
        setSpeaking(false);
        onSpeakingChange?.(false);
      };
      audio.onerror = () => {
        URL.revokeObjectURL(url);
        setSpeaking(false);
        onSpeakingChange?.(false);
      };
      await audio.play();
    } catch {
      if ("speechSynthesis" in window) {
        const utterance = new SpeechSynthesisUtterance(replyText.slice(0, 600));
        utterance.onend = () => {
          setSpeaking(false);
          onSpeakingChange?.(false);
        };
        utterance.onerror = () => {
          setSpeaking(false);
          onSpeakingChange?.(false);
        };
        window.speechSynthesis.speak(utterance);
      } else {
        setSpeaking(false);
        onSpeakingChange?.(false);
      }
    }
  };

  const refreshConversations = async () => {
    try {
      const result = await listConversations();
      setConversations(result.conversations);
    } catch {
      setConversations([]);
    }
  };

  useEffect(() => {
    refreshConversations();
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streamingContent, activeTool]);

  useEffect(() => {
    if (voiceTranscript) setText(voiceTranscript);
  }, [voiceTranscript]);

  useEffect(() => {
    if (!socketLastMessage) return;

    if (
      socketLastMessage.type === "error" &&
      typeof socketLastMessage.message === "string"
    ) {
      setMessages((current) => [
        ...current,
        {
          id: crypto.randomUUID(),
          role: "system",
          content: socketLastMessage.message as string,
          timestamp: new Date().toISOString(),
        },
      ]);
      setSending(false);
      setActiveTool(null);
      setStreamingContent("");
      setStreamingTools([]);
      return;
    }

    if (socketLastMessage.type === "tool_call" && typeof socketLastMessage.name === "string") {
      const toolName = socketLastMessage.name;
      setActiveTool(toolName);
      setStreamingTools((prev) => (prev.includes(toolName) ? prev : [...prev, toolName]));
      return;
    }

    if (socketLastMessage.type === "tool_result") {
      setActiveTool(null);
      return;
    }

    if (
      socketLastMessage.type === "stream_chunk" &&
      typeof socketLastMessage.content === "string"
    ) {
      setStreamingContent((prev) => prev + socketLastMessage.content);
      return;
    }

    if (
      socketLastMessage.type === "task_alert" &&
      typeof socketLastMessage.message === "string"
    ) {
      setMessages((current) => [
        ...current,
        {
          id: crypto.randomUUID(),
          role: "system",
          content: `⏰ ${socketLastMessage.message}`,
          timestamp: new Date().toISOString(),
        },
      ]);
      void speakReply(socketLastMessage.message);
      return;
    }

    if (
      socketLastMessage.type === "message" &&
      typeof socketLastMessage.content === "string"
    ) {
      const replyContent = socketLastMessage.content;
      setMessages((current) => [
        ...current,
        {
          id: crypto.randomUUID(),
          role: "assistant",
          content: replyContent,
          timestamp: new Date().toISOString(),
          toolsUsed: streamingTools.length > 0 ? streamingTools : undefined,
        },
      ]);
      if (typeof socketLastMessage.conversation_id === "string") {
        setConversationId(socketLastMessage.conversation_id);
      }
      setSending(false);
      setActiveTool(null);
      setStreamingContent("");
      setStreamingTools([]);
      refreshConversations();
      void speakReply(replyContent);
    }
  }, [socketLastMessage]);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    const message = text.trim();
    if (!message || sending) return;

    setMessages((current) => [
      ...current,
      {
        id: crypto.randomUUID(),
        role: "user",
        content: message,
        timestamp: new Date().toISOString(),
      },
    ]);
    setText("");
    setSending(true);
    setStreamingContent("");
    setStreamingTools([]);
    setActiveTool(null);

    if (socketConnected && socketSend(message, conversationId)) return;

    try {
      const response = await sendChatMessage(message, conversationId);
      if (typeof response.conversation_id === "string") {
        setConversationId(response.conversation_id);
      }
      setMessages((current) => [
        ...current,
        {
          id: crypto.randomUUID(),
          role: "assistant",
          content: response.content,
          timestamp: response.timestamp,
        },
      ]);
      void speakReply(response.content);
    } catch {
      setMessages((current) => [
        ...current,
        {
          id: crypto.randomUUID(),
          role: "system",
          content: "Backend unavailable. Start the FastAPI server on port 8000.",
          timestamp: new Date().toISOString(),
        },
      ]);
    } finally {
      setSending(false);
      refreshConversations();
    }
  };

  const handleFileUpload = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;
    setUploading(true);
    try {
      if (/\.(png|jpe?g|webp|gif)$/i.test(file.name)) {
        const promptText = text.trim() || "Describe and analyze this image.";
        setMessages((current) => [
          ...current,
          {
            id: crypto.randomUUID(),
            role: "user",
            content: `[Image: ${file.name}] ${promptText}`,
            timestamp: new Date().toISOString(),
          },
        ]);
        setText("");
        const result = await analyzeImage(file, promptText);
        setMessages((current) => [
          ...current,
          {
            id: crypto.randomUUID(),
            role: "assistant",
            content: result.analysis,
            timestamp: new Date().toISOString(),
          },
        ]);
        void speakReply(result.analysis);
      } else {
        const doc = await uploadDocument(file);
        setMessages((current) => [
          ...current,
          {
            id: crypto.randomUUID(),
            role: "system",
            content: `Indexed document "${doc.name}" (${doc.content.length.toLocaleString()} chars) into JARVIS knowledge base.`,
            timestamp: new Date().toISOString(),
          },
        ]);
      }
    } catch (err) {
      setMessages((current) => [
        ...current,
        {
          id: crypto.randomUUID(),
          role: "system",
          content: err instanceof Error ? err.message : "Upload failed.",
          timestamp: new Date().toISOString(),
        },
      ]);
    } finally {
      setUploading(false);
      event.target.value = "";
    }
  };

  const newConversation = async () => {
    try {
      const conversation = await createConversation();
      setConversationId(conversation.id);
      setMessages([]);
      setHistoryOpen(false);
      await refreshConversations();
    } catch {
      setMessages((current) => [
        ...current,
        {
          id: crypto.randomUUID(),
          role: "system",
          content: "Could not create a conversation.",
          timestamp: new Date().toISOString(),
        },
      ]);
    }
  };

  const openConversation = async (id: string) => {
    try {
      const conversation = await getConversation(id);
      setConversationId(id);
      setMessages(
        conversation.messages.map((message: {
          id: string;
          role: "user" | "assistant" | "system";
          content: string;
          created_at: string;
        }) => ({
          id: message.id,
          role: message.role,
          content: message.content,
          timestamp: message.created_at,
        })),
      );
      setHistoryOpen(false);
    } catch {
      setHistoryOpen(false);
    }
  };

  const removeConversation = async (id: string) => {
    try {
      await deleteConversation(id);
      if (conversationId === id) {
        setConversationId(undefined);
        setMessages([]);
      }
      await refreshConversations();
    } catch {
      // The panel remains unchanged when deletion fails.
    }
  };

  return (
    <section className="panel chat-panel">
      <header className="panel-header">
        <div>
          <span className="eyebrow">COMMS</span>
          <h2>Conversation</h2>
        </div>
        {speaking && (
          <button
            type="button"
            className="history-button stop-speak-btn"
            onClick={stopSpeaking}
            aria-label="Stop speaking"
            title="Stop JARVIS speech"
          >
            <Square size={12} /> Stop
          </button>
        )}
        <button
          type="button"
          className={`history-button ${voiceEnabled ? "active-pill" : ""}`}
          onClick={() => setVoiceEnabled((v) => !v)}
          aria-label={voiceEnabled ? "Mute voice replies" : "Enable voice replies"}
          title={voiceEnabled ? "Voice replies on" : "Voice replies muted"}
        >
          {voiceEnabled ? <Volume2 size={14} /> : <VolumeX size={14} />}
        </button>
        <button
          type="button"
          className="history-button"
          onClick={() => setHistoryOpen((value) => !value)}
          aria-label="Conversation history"
        >
          History
        </button>
        <button type="button" className="history-button" onClick={newConversation} aria-label="New conversation">
          <Plus size={14} />
        </button>
      </header>

      {historyOpen && (
        <div className="history-menu">
          {conversations.length === 0 ? (
            <p>No saved conversations.</p>
          ) : (
            conversations.map((conversation) => (
              <div className="history-item" key={conversation.id}>
                <button type="button" onClick={() => openConversation(conversation.id)}>
                  <strong>{conversation.title}</strong>
                  <span>{conversation.message_count} messages</span>
                </button>
                <button
                  type="button"
                  className="delete-history"
                  onClick={() => removeConversation(conversation.id)}
                  aria-label={`Delete ${conversation.title}`}
                >
                  <Trash2 size={13} />
                </button>
              </div>
            ))
          )}
        </div>
      )}

      <div className="messages">
        {messages.map((message) => (
          <div className={`message ${message.role}`} key={message.id}>
            <span>{message.role === "assistant" ? "J" : message.role === "user" ? "YOU" : "SYS"}</span>
            <div>
              {message.toolsUsed && message.toolsUsed.length > 0 && (
                <div className="tool-tags">
                  {message.toolsUsed.map((tool) => (
                    <em key={tool}>{tool}</em>
                  ))}
                </div>
              )}
              <p>{message.content}</p>
            </div>
          </div>
        ))}
        {sending && (
          <div className="message assistant">
            <span>J</span>
            <div>
              {activeTool && <div className="tool-tags"><em>Running {activeTool}…</em></div>}
              <p className={streamingContent ? "" : "typing"}>
                {streamingContent || "Processing…"}
              </p>
            </div>
          </div>
        )}
        <div ref={endRef} />
      </div>

      <form className="chat-input" onSubmit={submit}>
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,.docx,.txt,.md,.csv,.json,.py,.ts,.tsx,.js,.log,.yaml,.yml,.png,.jpg,.jpeg,.webp,.gif"
          onChange={handleFileUpload}
          hidden
        />
        <button
          type="button"
          className="attach-button"
          onClick={() => fileInputRef.current?.click()}
          disabled={uploading}
          aria-label="Upload document"
          title="Upload PDF, DOCX, TXT, MD, CSV, or JSON"
        >
          <Paperclip size={16} />
        </button>
        <input
          value={text}
          onChange={(event) => setText(event.target.value)}
          placeholder="Ask JARVIS, run a tool, or set a reminder"
          aria-label="Message"
          maxLength={4000}
        />
        <button type="submit" disabled={!text.trim() || sending} aria-label="Send message">
          <Send size={18} />
        </button>
      </form>
    </section>
  );
}
