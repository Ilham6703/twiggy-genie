
import type {
  AuthResponse,
  ChatResponse,
  UserProfile,
  Order,
} from "../types";

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

export interface ProfileUpdate {
  diet: string;
  allergens: string[];
  city: string;
  budget: number;
}

async function request<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const response = await fetch(`${API_URL}${endpoint}`, options);

  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    const detail = error.detail;

    const message =
      typeof detail === "string"
        ? detail
        : Array.isArray(detail)
          ? detail.map((item: { msg?: string }) => item.msg || "Invalid input").join(", ")
          : `Request failed: ${response.status}`;

    throw new Error(message);
  }

  return response.json();
}

export async function login(email: string, password: string) {
  return request<AuthResponse>("/api/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email: email.trim(), password }),
  });
}

export async function signup(data: {
  email: string;
  password: string;
  diet: string;
  allergens: string[];
  city: string;
  budget: number;
}) {
  return request<AuthResponse>("/api/auth/signup", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...data, email: data.email.trim() }),
  });
}

export async function getProfile(token: string) {
  return request<UserProfile>("/api/profile", {
    headers: { Authorization: `Bearer ${token}` },
  });
}

export async function updateProfile(
  token: string,
  data: ProfileUpdate
) {
  return request<UserProfile>("/api/profile", {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(data),
  });
}

export async function sendMessage(
  message: string,
  token: string,
  conversationId: string | null
) {
  return request<ChatResponse>("/api/chat", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({
      message,
      conversation_id: conversationId,
    }),
  });
}

export async function getOrders(token: string) {
  return request<Order[]>("/api/orders", {
    headers: {
      Authorization: `Bearer ${token}`,
    },
  });
}