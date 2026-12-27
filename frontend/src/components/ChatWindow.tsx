import { useEffect, useRef } from "react";
import { Sparkles, Utensils, Leaf, ShoppingBag } from "lucide-react";
import type { Message } from "../types";
import MessageBubble from "./MessageBubble";
import ChatInput from "./ChatInput";

interface Props {
  messages: Message[];
  loading: boolean;
  onSend: (message: string) => void;
}

const suggestions = [
  {
    icon: <Leaf size={17} />,
    text: "Find vegetarian food under ₹300",
  },
  {
    icon: <Utensils size={17} />,
    text: "Suggest something for dinner",
  },
  {
    icon: <ShoppingBag size={17} />,
    text: "Show me nearby restaurants",
  },
];

export default function ChatWindow({
  messages,
  loading,
  onSend,
}: Props) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  return (
    <main className="chat-main">
      <header className="chat-header">
        <div>
          <h3>Genie Assistant</h3>
          <span className="online-status">● Online</span>
        </div>
        <div className="header-tag">
          <Sparkles size={15} /> AI Powered
        </div>
      </header>

      <section className="chat-messages">
        {messages.length === 0 ? (
          <div className="welcome-screen">
            <div className="welcome-icon">
              <Sparkles size={30} />
            </div>

            <h1>What are you craving today?</h1>

            <p>
              Tell me what you want to eat. I'll help you discover restaurants,
              explore menus and place your order.
            </p>

            <div className="suggestion-grid">
              {suggestions.map((suggestion) => (
                <button
                  key={suggestion.text}
                  className="suggestion-card"
                  onClick={() => onSend(suggestion.text)}
                >
                  {suggestion.icon}
                  <span>{suggestion.text}</span>
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="message-list">
            {messages.map((message) => (
              <MessageBubble key={message.id} message={message} />
            ))}
          </div>
        )}

        {loading && (
          <div className="typing-indicator">
            <span />
            <span />
            <span />
            <p>Genie is thinking...</p>
          </div>
        )}

        <div ref={bottomRef} />
      </section>

      <ChatInput onSend={onSend} loading={loading} />
    </main>
  );
}