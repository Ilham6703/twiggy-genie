import { useState } from "react";
import { Send } from "lucide-react";

interface Props {
  onSend: (message: string) => void;
  loading: boolean;
}

export default function ChatInput({ onSend, loading }: Props) {
  const [value, setValue] = useState("");

  const handleSubmit = () => {
    const message = value.trim();

    if (!message || loading) return;

    onSend(message);
    setValue("");
  };

  return (
    <div className="chat-input-wrapper">
      <div className="chat-input-box">
        <input
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              handleSubmit();
            }
          }}
          placeholder="Ask Genie what you're craving..."
          disabled={loading}
        />

        <button
          className="send-button"
          onClick={handleSubmit}
          disabled={loading || !value.trim()}
        >
          <Send size={18} />
        </button>
      </div>

      <p className="input-disclaimer">
        Twiggy Genie can make mistakes. Check your order before confirming.
      </p>
    </div>
  );
}