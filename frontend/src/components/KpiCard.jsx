import React from "react";

export default function KpiCard({ label, value, subtext = "" }) {
  return (
    <div className="kpi-card">
      <div className="kpi-label">{label}</div>
      <div className="kpi-value">{value}</div>
      {subtext ? <div className="kpi-sub">{subtext}</div> : null}
    </div>
  );
}
