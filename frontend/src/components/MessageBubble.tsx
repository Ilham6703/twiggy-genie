
import { Bot, User } from "lucide-react";
import type { Message } from "../types";

interface Props {
  message: Message;
}

export default function MessageBubble({ message }: Props) {
  const isUser = message.role === "user";

  return (
    <div
      className={`message-row ${isUser ? "user-row" : "assistant-row"}`}
    >
      <div
        className={`message-avatar ${
          isUser ? "user-avatar" : "bot-avatar"
        }`}
        aria-hidden="true"
      >
        {isUser ? <User size={18} /> : <Bot size={18} />}
      </div>

      <div className="message-content">
        <span className="message-author">
          {isUser ? "You" : "Twiggy Genie"}
        </span>

        <div
          className={`message-bubble ${
            isUser ? "user-bubble" : "bot-bubble"
          }`}
          role="article"
          aria-label={`${isUser ? "Your" : "Genie's"} message`}
        >
          {message.content}
        </div>
      </div>
    </div>
  );
}
