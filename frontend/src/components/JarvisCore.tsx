import { motion } from "framer-motion";
import { Mic } from "lucide-react";

interface JarvisCoreProps {
  listening: boolean;
  connected: boolean;
  onToggleListening: () => void;
}

export function JarvisCore({
  listening,
  connected,
  onToggleListening,
}: JarvisCoreProps) {
  return (
    <div className="core-section">
      <motion.div
        className={`jarvis-core ${listening ? "listening" : ""}`}
        animate={{ scale: listening ? [1, 1.04, 1] : 1 }}
        transition={{ duration: 1.8, repeat: listening ? Infinity : 0 }}
      >
        <div className="core-ring ring-one" />
        <div className="core-ring ring-two" />
        <div className="core-center">
          <span>J</span>
        </div>
      </motion.div>

      <button
        className="mic-button"
        type="button"
        onClick={onToggleListening}
        disabled={!connected}
        aria-label={listening ? "Stop listening" : "Start listening"}
      >
        <Mic size={20} />
        <span>{listening ? "Listening" : "Voice standby"}</span>
      </button>
      <div className="voice-status">
        <i className={listening ? "active" : ""} />
        <i className={listening ? "active" : ""} />
        <i className={listening ? "active" : ""} />
        <i className={listening ? "active" : ""} />
        <i className={listening ? "active" : ""} />
      </div>
    </div>
  );
}
