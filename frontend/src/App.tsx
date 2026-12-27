
import { useEffect, useState } from "react";
import Sidebar from "./components/Sidebar";
import ChatWindow from "./components/ChatWindow";
import AuthScreen from "./components/AuthScreen";
import ProfileModal from "./components/ProfileModal";
import { getProfile, sendMessage, updateProfile } from "./services/api";
import type { ProfileUpdate } from "./services/api";
import type { Message, UserProfile, AuthResponse } from "./types";

export default function App() {
  const [token, setToken] = useState(
    () => localStorage.getItem("twiggy_token") || ""
  );

  const [user, setUser] = useState<UserProfile | null>(null);
  const [checkingAuth, setCheckingAuth] = useState(Boolean(token));
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [loading, setLoading] = useState(false);
  const [showProfile, setShowProfile] = useState(false);

  useEffect(() => {
    if (!token) {
      setCheckingAuth(false);
      return;
    }

    getProfile(token)
      .then(setUser)
      .catch(() => {
        localStorage.removeItem("twiggy_token");
        setToken("");
        setUser(null);
      })
      .finally(() => setCheckingAuth(false));
  }, [token]);

  const handleAuthSuccess = (data: AuthResponse) => {
    localStorage.setItem("twiggy_token", data.token);
    setToken(data.token);
    setUser(data.user);
  };

  const handleLogout = () => {
    localStorage.removeItem("twiggy_token");
    setToken("");
    setUser(null);
    setConversationId(null);
    setMessages([]);
    setShowProfile(false);
  };

  const newChat = () => {
    setConversationId(null);
    setMessages([]);
  };

  const handleProfileSave = async (data: ProfileUpdate) => {
    if (!token) throw new Error("You are not authenticated.");

    const updatedUser = await updateProfile(token, data);
    setUser(updatedUser);
  };

  const handleSend = async (message: string) => {
    if (!token || loading) return;

    setMessages((previous) => [
      ...previous,
      {
        id: crypto.randomUUID(),
        role: "user",
        content: message,
      },
    ]);

    setLoading(true);

    try {
      const result = await sendMessage(message, token, conversationId);

      setConversationId(result.conversation_id);

      setMessages((previous) => [
        ...previous,
        {
          id: crypto.randomUUID(),
          role: "assistant",
          content: result.reply,
        },
      ]);
    } catch (error) {
      setMessages((previous) => [
        ...previous,
        {
          id: crypto.randomUUID(),
          role: "assistant",
          content:
            error instanceof Error
              ? `Error: ${error.message}`
              : "Something went wrong.",
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  if (checkingAuth) {
    return <div className="auth-loading">Loading Twiggy Genie...</div>;
  }

  if (!user) {
    return <AuthScreen onSuccess={handleAuthSuccess} />;
  }

  return (
    <div className="app-layout">
      <Sidebar
        user={user}
        onNewChat={newChat}
        onLogout={handleLogout}
        onOpenProfile={() => setShowProfile(true)}
      />

      <ChatWindow
        messages={messages}
        loading={loading}
        onSend={handleSend}
      />

      {showProfile && (
        <ProfileModal
          user={user}
          onClose={() => setShowProfile(false)}
          onSave={handleProfileSave}
        />
      )}
    </div>
  );
}
