
import { useCallback, useEffect, useState } from "react";
import { X, RefreshCw, ShoppingBag, Clock } from "lucide-react";
import { getOrders } from "../services/api";
import type { Order } from "../types";

interface Props {
  token: string;
  onClose: () => void;
}

const STATUS_LABELS: Record<string, string> = {
  placed: "Order placed",
  accepted: "Accepted",
  preparing: "Preparing",
  out_for_delivery: "Out for delivery",
  delivered: "Delivered",
  cancelled: "Cancelled",
};

export default function OrdersPanel({ token, onClose }: Props) {
  const [orders, setOrders] = useState<Order[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadOrders = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const result = await getOrders(token);
      setOrders(result);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to load orders."
      );
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void loadOrders();
  }, [loadOrders]);

  return (
    <div className="modal-overlay" onClick={onClose}>
      <section
        className="orders-panel"
        onClick={(event) => event.stopPropagation()}
      >
        <header className="orders-header">
          <div>
            <h2>My Orders</h2>
            <p>Your order history and delivery status</p>
          </div>

          <div className="orders-header-actions">
            <button
              className="modal-close"
              onClick={() => void loadOrders()}
              disabled={loading}
              aria-label="Refresh orders"
              title="Refresh orders"
            >
              <RefreshCw size={18} />
            </button>

            <button
              className="modal-close"
              onClick={onClose}
              aria-label="Close orders"
            >
              <X size={20} />
            </button>
          </div>
        </header>

        {loading ? (
          <div className="orders-message">Loading your orders...</div>
        ) : error ? (
          <div className="orders-message orders-error">
            {error}
            <button onClick={() => void loadOrders()}>Try again</button>
          </div>
        ) : orders.length === 0 ? (
          <div className="orders-empty">
            <ShoppingBag size={38} />
            <h3>No orders yet</h3>
            <p>Your placed orders will appear here.</p>
          </div>
        ) : (
          <div className="orders-list">
            {orders.map((order) => (
              <article className="order-card" key={order.order_id}>
                <div className="order-card-header">
                  <div>
                    <h3>{order.restaurant}</h3>
                    <span>
                      {new Date(order.created_at).toLocaleString()}
                    </span>
                  </div>

                  <span className={`order-status status-${order.status}`}>
                    {STATUS_LABELS[order.status] || order.status}
                  </span>
                </div>

                <div className="order-items">
                  {order.items.map((item, index) => (
                    <div
                      className="order-item"
                      key={`${order.order_id}-${index}`}
                    >
                      <span>
                        {item.dish_name} × {item.quantity}
                      </span>
                      <span>₹{item.subtotal}</span>
                    </div>
                  ))}
                </div>

                <div className="order-card-footer">
                  <div className="order-eta">
                    <Clock size={14} />
                    <span>
                      {order.status === "delivered"
                        ? "Delivered"
                        : order.status === "cancelled"
                          ? "Cancelled"
                          : `ETA: ${order.eta_minutes} min`}
                    </span>
                  </div>

                  <strong>₹{order.total_amount}</strong>
                </div>

                <div className="order-id">
                  Order ID: {order.order_id}
                </div>
              </article>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
