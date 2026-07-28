import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, type Payment } from "../api";
import { useAuth } from "../auth";

const money = (v: number | string, ccy = "USD") =>
  new Intl.NumberFormat("en-US", { style: "currency", currency: ccy, maximumFractionDigits: 0 }).format(
    Number(v) || 0
  );

export default function PaymentsPage() {
  const { token } = useAuth();
  const [rows, setRows] = useState<Payment[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!token) return;
    api.payments(token).then(setRows).catch((e) => setError(e.message));
  }, [token]);

  return (
    <>
      <div className="topbar">
        <h2>Payment journeys</h2>
        <p>Sender → compliance → FX → intermediaries → beneficiary</p>
      </div>
      {error && <div className="error">{error}</div>}
      <div className="panel">
        <table className="table">
          <thead>
            <tr>
              <th>Transaction</th>
              <th>Corridor</th>
              <th>Amount</th>
              <th>Location</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((p) => (
              <tr key={p.id}>
                <td>
                  <Link to={`/payments/${p.id}`} className="mono">
                    {p.transaction_id}
                  </Link>
                </td>
                <td>
                  {p.sender_country} → {p.beneficiary_country}
                </td>
                <td>{money(p.original_amount, p.source_currency)}</td>
                <td>{p.current_location}</td>
                <td>
                  <span className={`badge ${p.status}`}>{p.status}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
