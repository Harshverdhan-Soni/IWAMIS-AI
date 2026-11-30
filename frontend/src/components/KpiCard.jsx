import React from 'react'
import { fmt } from '../api.js'

export default function KpiCard({ kpi }) {
  return (
    <div className="card">
      <h3>{kpi.title}</h3>
      {kpi.error ? <div className="err">{kpi.error}</div> : (
        <div className="kpis">
          {Object.entries(kpi.values || {}).map(([k, v]) => (
            <div className="kpi" key={k}><div className="v">{fmt(v)}</div><div className="l">{kpi.labels?.[k] || k}</div></div>
          ))}
        </div>
      )}
    </div>
  )
}
