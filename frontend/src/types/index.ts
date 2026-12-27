export interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
}

export interface UserProfile {
  id: string;
  email: string;
  diet: string;
  allergens: string[];
  city: string;
  budget: number;
  delivery_lat: number | null;
  delivery_lng: number | null;
}

export interface AuthResponse {
  token: string;
  user: UserProfile;
}

export interface ChatResponse {
  reply: string;
  conversation_id: string;
}