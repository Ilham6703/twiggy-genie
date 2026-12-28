
import {
  MessageSquare,
  ShoppingBag,
  User,
  Plus,
  LogOut,
} from "lucide-react";
import type { UserProfile } from "../types";

interface Props {
  user: UserProfile;
  onNewChat: () => void;
  onLogout: () => void;
  onOpenProfile: () => void;
  onOpenOrders: () => void;
}

export default function Sidebar({
  user,
  onNewChat,
  onLogout,
  onOpenProfile,
  onOpenOrders,
}: Props) {
  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="brand-logo">T</div>
        <div>
          <h2>Twiggy Genie</h2>
          <span>Your AI food assistant</span>
        </div>
      </div>

      <button className="new-chat-button" onClick={onNewChat}>
        <Plus size={18} /> New conversation
      </button>

      <div className="sidebar-section">
        <p className="sidebar-label">WORKSPACE</p>

        <button className="sidebar-item active">
          <MessageSquare size={18} /> Genie Chat
        </button>

        <button className="sidebar-item" onClick={onOpenOrders}>
          <ShoppingBag size={18} /> My Orders
        </button>

        <button className="sidebar-item" onClick={onOpenProfile}>
          <User size={18} /> My Profile
        </button>
      </div>

      <div className="sidebar-bottom">
        <div className="profile-summary">
          <div className="profile-avatar">
            {user.email.charAt(0).toUpperCase()}
          </div>

          <div className="profile-details">
            <strong>{user.email}</strong>
            <span>{user.city} · {user.diet}</span>
          </div>
        </div>

        <button className="logout-button" onClick={onLogout}>
          <LogOut size={16} /> Logout
        </button>
      </div>
    </aside>
  );
}
