
import { useEffect, useState } from "react";
import { X, User } from "lucide-react";
import type { UserProfile } from "../types";
import type { ProfileUpdate } from "../services/api";

interface Props {
  user: UserProfile;
  onClose: () => void;
  onSave: (data: ProfileUpdate) => Promise<void>;
}

const CITIES = [
  "Bengaluru",
  "Mumbai",
  "Delhi",
  "Hyderabad",
  "Chennai",
  "Pune",
];

const DIETS = ["veg", "jain", "eggetarian", "nonveg"];

export default function ProfileModal({ user, onClose, onSave }: Props) {
  const [city, setCity] = useState(user.city);
  const [diet, setDiet] = useState(user.diet);
  const [budget, setBudget] = useState(String(user.budget));
  const [allergens, setAllergens] = useState(user.allergens.join(", "));
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    setCity(user.city);
    setDiet(user.diet);
    setBudget(String(user.budget));
    setAllergens(user.allergens.join(", "));
  }, [user]);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError("");

    const parsedBudget = Number(budget);

    if (!Number.isFinite(parsedBudget) || parsedBudget <= 0) {
      setError("Please enter a valid budget greater than zero.");
      return;
    }

    const data: ProfileUpdate = {
      city,
      diet,
      budget: parsedBudget,
      allergens: [...new Set(
        allergens
          .split(",")
          .map((item) => item.trim().toLowerCase())
          .filter(Boolean)
      )],
    };

    setSaving(true);

    try {
      await onSave(data);
      onClose();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not update profile."
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div
        className="profile-modal"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="modal-header">
          <div className="modal-title">
            <div className="modal-icon">
              <User size={20} />
            </div>
            <div>
              <h2>My Profile</h2>
              <p>Manage your food preferences</p>
            </div>
          </div>

          <button
            type="button"
            className="modal-close"
            onClick={onClose}
            aria-label="Close profile"
          >
            <X size={20} />
          </button>
        </div>

        <div className="profile-email">
          <span>Email address</span>
          <strong>{user.email}</strong>
        </div>

        <form onSubmit={handleSubmit}>
          <label htmlFor="profile-city">City</label>
          <select
            id="profile-city"
            value={city}
            onChange={(event) => setCity(event.target.value)}
          >
            {CITIES.map((item) => (
              <option key={item} value={item}>{item}</option>
            ))}
          </select>

          <label htmlFor="profile-diet">Dietary preference</label>
          <select
            id="profile-diet"
            value={diet}
            onChange={(event) => setDiet(event.target.value)}
          >
            {DIETS.map((item) => (
              <option key={item} value={item}>
                {item.charAt(0).toUpperCase() + item.slice(1)}
              </option>
            ))}
          </select>

          <label htmlFor="profile-allergens">Allergens</label>
          <input
            id="profile-allergens"
            value={allergens}
            onChange={(event) => setAllergens(event.target.value)}
            placeholder="e.g. peanuts, dairy, soy"
          />
          <small>Separate multiple allergens with commas.</small>

          <label htmlFor="profile-budget">Budget (₹)</label>
          <input
            id="profile-budget"
            type="number"
            min="1"
            step="1"
            value={budget}
            onChange={(event) => setBudget(event.target.value)}
            required
          />

          {error && <div className="auth-error">{error}</div>}

          <div className="modal-actions">
            <button
              type="button"
              className="modal-cancel"
              onClick={onClose}
              disabled={saving}
            >
              Cancel
            </button>
            <button
              type="submit"
              className="auth-submit"
              disabled={saving}
            >
              {saving ? "Saving..." : "Save changes"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
