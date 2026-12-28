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

export interface OrderItem {
  dish_name: string;
  quantity: number;
  unit_price: string;
  subtotal: string;
}

export interface Order {
  order_id: string;
  restaurant: string;
  status: string;
  total_amount: string;
  eta_minutes: number;
  created_at: string;
  items: OrderItem[];
}

