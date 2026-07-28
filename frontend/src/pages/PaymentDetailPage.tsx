import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, type Payment } from "../api";
import { useAuth } from "../auth";

const money = (v: number | string, ccy = "USD") =>
  new Intl.NumberFormat("en-US", { style: "currency", currency: ccy, maximumFractionDigits: 0 }).format(
    Number(v) || 0
  );

export default function PaymentDetailPage() {
  const { id } = useParams();
  const { token } = useAuth();
  const navigate = useNavigate();
  const [payment, setPayment] = useState<Payment | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!token || !id) return;
    api.payment(token, id).then(setPayment).catch((e) => setError(e.message));
  }, [token, id]);

  async function investigate() {
    if (!token || !id) return;
    try {
      const c = await api.investigate(token, id);
      navigate(`/cases/${c.id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed");
    }
  }

  if (!payment) {
    return (
      <div className="topbar">
        <h2>Payment</h2>
        <p>{error || "Loading…"}</p>
      </div>
    );
  }

  return (
    <>
      <div className="topbar" style={{ display: "flex", justifyContent: "space-between", gap: 12 }}>
        <div>
          <h2>{payment.transaction_id}</h2>
          <p>
            <Link to="/payments">← Payments</Link> · UETR <span className="mono">{payment.uetr}</span>
          </p>
        </div>
        <button className="btn teal" onClick={investigate}>
          Open investigation
        </button>
      </div>
      {error && <div className="error">{error}</div>}
      <div className="stats">
        <div className="stat">
          <div className="label">Original</div>
          <div className="value">{money(payment.original_amount, payment.source_currency)}</div>
        </div>
        <div className="stat">
          <div className="label">Expected</div>
          <div className="value">
            {money(payment.expected_beneficiary_amount, payment.target_currency)}
          </div>
        </div>
        <div className="stat">
          <div className="label">Received</div>
          <div className="value">
            {payment.received_beneficiary_amount != null
              ? money(payment.received_beneficiary_amount, payment.target_currency)
              : "—"}
          </div>
        </div>
        <div className="stat">
          <div className="label">Status</div>
          <div className="value">
            <span className={`badge ${payment.status}`}>{payment.status}</span>
          </div>
        </div>
      </div>
      <div className="panel">
        <h3 style={{ marginTop: 0 }}>Payment journey map</h3>
        <div className="journey">
          {(payment.hops || []).map((h) => (
            <div className={`hop ${h.status}`} key={h.id}>
              <div className="dot" />
              <div>
                <strong>
                  {h.stage} · {h.institution}
                </strong>
                <div className="muted">{h.message || h.delay_reason || ""}</div>
                <div className="mono muted">
                  fee {h.fee_amount} · delay {h.delay_hours}h · {h.iso_status_code || ""}
                </div>
              </div>
              <span className={`badge ${h.status}`}>{h.status}</span>
            </div>
          ))}
        </div>
      </div>
    </>
  );
}
