
import { useState } from "react";
import { Send, LoaderCircle } from "lucide-react";

interface Props {
  onSend: (message: string) => void;
  loading: boolean;
}

export default function ChatInput({ onSend, loading }: Props) {
  const [value, setValue] = useState("");

  const handleSubmit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    const message = value.trim();

    if (!message || loading) return;

    onSend(message);
    setValue("");
  };

  return (
    <div className="chat-input-wrapper">
      <form className="chat-input-box" onSubmit={handleSubmit}>
        <input
          value={value}
          onChange={(event) => setValue(event.target.value)}
          placeholder="Ask Genie what you're craving..."
          disabled={loading}
          maxLength={4000}
          aria-label="Message Twiggy Genie"
        />

        <button
          type="submit"
          className="send-button"
          disabled={loading || !value.trim()}
          aria-label="Send message"
        >
          {loading ? (
            <LoaderCircle size={18} className="send-spinner" />
          ) : (
            <Send size={18} />
          )}
        </button>
      </form>

      <p className="input-disclaimer">
        Twiggy Genie can make mistakes. Check your order before confirming.
      </p>
    </div>
  );
}
