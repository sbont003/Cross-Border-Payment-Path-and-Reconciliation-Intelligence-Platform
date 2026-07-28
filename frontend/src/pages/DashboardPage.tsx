import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, type DashboardStats } from "../api";
import { useAuth } from "../auth";

const money = (v: number | string) =>
  new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 }).format(
    Number(v) || 0
  );

export default function DashboardPage() {
  const { token } = useAuth();
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!token) return;
    api.stats(token).then(setStats).catch((e) => setError(e.message));
  }, [token]);

  return (
    <>
      <div className="topbar">
        <h2>Operations dashboard</h2>
        <p>Delayed payments, open investigations, and corridor value leakage.</p>
      </div>
      {error && <div className="error">{error}</div>}
      <div className="stats">
        <div className="stat">
          <div className="label">Payments</div>
          <div className="value">{stats?.total_payments ?? "—"}</div>
        </div>
        <div className="stat">
          <div className="label">Delayed</div>
          <div className="value">{stats?.delayed ?? "—"}</div>
        </div>
        <div className="stat">
          <div className="label">Open cases</div>
          <div className="value">{stats?.open_cases ?? "—"}</div>
        </div>
        <div className="stat">
          <div className="label">Value leakage</div>
          <div className="value">{stats ? money(stats.total_value_leakage) : "—"}</div>
        </div>
      </div>
      <div className="panel">
        <h3 style={{ marginTop: 0 }}>Leakage trend (7 days)</h3>
        <div style={{ width: "100%", height: 260 }}>
          <ResponsiveContainer>
            <BarChart data={stats?.leakage_trend_7d || []}>
              <CartesianGrid stroke="#e5ebf2" strokeDasharray="3 3" />
              <XAxis dataKey="date" tick={{ fontSize: 12 }} />
              <YAxis tick={{ fontSize: 12 }} />
              <Tooltip />
              <Bar dataKey="value_leakage" fill="#0a3d4d" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
        <p className="muted">Average delay: {stats?.avg_delay_hours ?? 0} hours</p>
      </div>
    </>
  );
}
