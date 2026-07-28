import { NavLink, Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth";
import LoginPage from "./pages/LoginPage";
import DashboardPage from "./pages/DashboardPage";
import PaymentsPage from "./pages/PaymentsPage";
import PaymentDetailPage from "./pages/PaymentDetailPage";
import CasesPage from "./pages/CasesPage";
import CaseDetailPage from "./pages/CaseDetailPage";

function Shell({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div>
          <div className="brand-kicker">Cross-Border Platform</div>
          <h1>Payment Path Intelligence</h1>
        </div>
        <nav className="nav">
          <NavLink to="/" end>
            Dashboard
          </NavLink>
          <NavLink to="/payments">Payments</NavLink>
          <NavLink to="/cases">Investigations</NavLink>
        </nav>
        <div className="sidebar-foot">
          <div>{user?.full_name}</div>
          <div className="muted" style={{ color: "#9ec4cc", marginTop: 4 }}>
            {user?.role}
          </div>
          <button className="btn secondary" style={{ marginTop: 12, width: "100%" }} onClick={logout}>
            Sign out
          </button>
        </div>
      </aside>
      <main className="main">{children}</main>
    </div>
  );
}

function Private({ children }: { children: React.ReactNode }) {
  const { token, loading } = useAuth();
  if (loading) return <div className="login-page">Loading…</div>;
  if (!token) return <Navigate to="/login" replace />;
  return <Shell>{children}</Shell>;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/" element={<Private><DashboardPage /></Private>} />
      <Route path="/payments" element={<Private><PaymentsPage /></Private>} />
      <Route path="/payments/:id" element={<Private><PaymentDetailPage /></Private>} />
      <Route path="/cases" element={<Private><CasesPage /></Private>} />
      <Route path="/cases/:id" element={<Private><CaseDetailPage /></Private>} />
    </Routes>
  );
}
