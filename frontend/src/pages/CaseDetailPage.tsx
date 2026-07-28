import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, type Case } from "../api";
import { useAuth } from "../auth";

const money = (v: unknown, ccy = "USD") =>
  new Intl.NumberFormat("en-US", { style: "currency", currency: ccy, maximumFractionDigits: 0 }).format(
    Number(v) || 0
  );

export default function CaseDetailPage() {
  const { id } = useParams();
  const { token } = useAuth();
  const [row, setRow] = useState<Case | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!token || !id) return;
    api.case(token, id).then(setRow).catch((e) => setError(e.message));
  }, [token, id]);

  if (!row) {
    return (
      <div className="topbar">
        <h2>Case</h2>
        <p>{error || "Loading…"}</p>
      </div>
    );
  }

  const leak = row.leakage_report as {
    original_payment?: number;
    currency?: string;
    fee_lines?: { label: string; fee_amount: number; fee_currency: string }[];
    foreign_exchange_difference?: number;
    total_value_difference?: number;
    main_delay?: string;
    delay_location?: string;
    delay_duration_hours?: number;
  };

  return (
    <>
      <div className="topbar">
        <h2>{row.title}</h2>
        <p>
          <Link to="/cases">← Cases</Link>
        </p>
      </div>
      {error && <div className="error">{error}</div>}
      <div className="panel" style={{ marginBottom: "1rem" }}>
        <h3 style={{ marginTop: 0 }}>Value leakage & delay attribution</h3>
        <p>{row.summary}</p>
        <div className="leakage-lines">
          <div>
            <span>Original payment</span>
            <span>{money(leak.original_payment, leak.currency || "USD")}</span>
          </div>
          {(leak.fee_lines || []).map((f) => (
            <div key={f.label}>
              <span>{f.label}</span>
              <span>- {money(f.fee_amount, f.fee_currency)}</span>
            </div>
          ))}
          <div>
            <span>Foreign-exchange difference</span>
            <span>- {money(leak.foreign_exchange_difference)}</span>
          </div>
          <div>
            <strong>Total value difference</strong>
            <strong>{money(leak.total_value_difference ?? row.value_difference)}</strong>
          </div>
          <div>
            <span>Main delay</span>
            <span>
              {leak.main_delay || "—"} @ {leak.delay_location || "—"} ({leak.delay_duration_hours || 0}h)
            </span>
          </div>
        </div>
      </div>
      <div className="split">
        <div className="panel">
          <h3 style={{ marginTop: 0 }}>Technical report</h3>
          <div className="report">{JSON.stringify(row.technical_report, null, 2)}</div>
        </div>
        <div className="panel">
          <h3 style={{ marginTop: 0 }}>Business impact report</h3>
          <div className="report">{JSON.stringify(row.business_report, null, 2)}</div>
        </div>
      </div>
    </>
  );
}
