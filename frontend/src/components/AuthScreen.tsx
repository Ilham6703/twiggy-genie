import { useState } from "react";
import { Sparkles } from "lucide-react";
import { login, signup } from "../services/api";
import type { AuthResponse } from "../types";

interface Props {
  onSuccess: (data: AuthResponse) => void;
}

export default function AuthScreen({ onSuccess }: Props) {
  const [mode, setMode] = useState<"login" | "signup">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [diet, setDiet] = useState("veg");
  const [city, setCity] = useState("Delhi");
  const [budget, setBudget] = useState("500");
  const [allergens, setAllergens] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);

    try {
      const result =
        mode === "login"
          ? await login(email, password)
          : await signup({
              email,
              password,
              diet,
              city,
              budget: Number(budget),
              allergens: allergens
                .split(",")
                .map((item) => item.trim().toLowerCase())
                .filter(Boolean),
            });

      onSuccess(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-card">
        <div className="auth-brand">
          <div className="brand-logo">T</div>
          <h2>Twiggy Genie</h2>
          <p>Your personal AI food assistant</p>
        </div>

        <div className="auth-heading">
          <h1>{mode === "login" ? "Welcome back!" : "Create your account"}</h1>
          <p>
            {mode === "login"
              ? "Login to continue your food journey."
              : "Set up your food preferences to get started."}
          </p>
        </div>

        <form onSubmit={handleSubmit}>
          <label>Email address</label>
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@example.com"
          />

          <label>Password</label>
          <input
            type="password"
            required
            minLength={8}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="At least 8 characters"
          />

          {mode === "signup" && (
            <>
              <label>Diet preference</label>
              <select value={diet} onChange={(e) => setDiet(e.target.value)}>
                <option value="veg">Vegetarian</option>
                <option value="jain">Jain</option>
                <option value="eggetarian">Eggetarian</option>
                <option value="nonveg">Non-vegetarian</option>
              </select>

              <label>City</label>
              <select value={city} onChange={(e) => setCity(e.target.value)}>
                {[
                  "Bengaluru",
                  "Mumbai",
                  "Delhi",
                  "Hyderabad",
                  "Chennai",
                  "Pune",
                ].map((item) => (
                  <option key={item} value={item}>{item}</option>
                ))}
              </select>

              <label>Budget per order (₹)</label>
              <input
                type="number"
                min="1"
                required
                value={budget}
                onChange={(e) => setBudget(e.target.value)}
              />

              <label>Allergies (comma-separated)</label>
              <input
                value={allergens}
                onChange={(e) => setAllergens(e.target.value)}
                placeholder="Peanut, milk, shellfish"
              />
            </>
          )}

          {error && <div className="auth-error">{error}</div>}

          <button className="auth-submit" disabled={loading}>
            {loading
              ? "Please wait..."
              : mode === "login"
                ? "Login"
                : "Create account"}
          </button>
        </form>

        <p className="auth-switch">
          {mode === "login" ? "Don't have an account?" : "Already registered?"}
          <button
            type="button"
            onClick={() => {
              setMode(mode === "login" ? "signup" : "login");
              setError("");
            }}
          >
            {mode === "login" ? "Sign up" : "Login"}
          </button>
        </p>

        <div className="auth-footer">
          <Sparkles size={14} /> Powered by Twiggy Genie AI
        </div>
      </div>
    </div>
  );
}