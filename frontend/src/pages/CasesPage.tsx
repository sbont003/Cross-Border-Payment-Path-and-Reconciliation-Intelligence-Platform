import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, type Case } from "../api";
import { useAuth } from "../auth";

const money = (v: number | string) =>
  new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 }).format(
    Number(v) || 0
  );

export default function CasesPage() {
  const { token } = useAuth();
  const [rows, setRows] = useState<Case[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!token) return;
    api.cases(token).then(setRows).catch((e) => setError(e.message));
  }, [token]);

  return (
    <>
      <div className="topbar">
        <h2>Investigation cases</h2>
        <p>Delay and value-leakage attribution queue</p>
      </div>
      {error && <div className="error">{error}</div>}
      <div className="panel">
        <table className="table">
          <thead>
            <tr>
              <th>Priority</th>
              <th>Title</th>
              <th>Leakage</th>
              <th>Delay</th>
              <th>Location</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((c) => (
              <tr key={c.id}>
                <td>
                  <span className={`badge ${c.priority}`}>{c.priority}</span>
                </td>
                <td>
                  <Link to={`/cases/${c.id}`}>{c.title}</Link>
                </td>
                <td>{money(c.value_difference)}</td>
                <td>{c.delay_duration_hours}h</td>
                <td>{c.delay_location || "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
