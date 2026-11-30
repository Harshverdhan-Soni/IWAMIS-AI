import React, { useEffect, useState } from 'react'
import { api, fmt } from '../api.js'

// Home: one card per permitted module with its headline KPIs (click → module page).
export default function Dashboard({ modules, onOpen }) {
  const [kpis, setKpis] = useState({})
  useEffect(() => {
    modules.forEach((m) => api(`/modules/${m.id}/kpis`).then((r) => setKpis((k) => ({ ...k, [m.id]: r }))).catch(() => {}))
  }, [modules])
  return (
    <>
      <h1 className="page-title">Dashboard</h1>
      <div className="sub">Modules available to your role. Open a module for its analytics, or ask the WAMIS Copilot.</div>
      <div className="grid">
        {modules.map((m) => {
          const first = kpis[m.id]?.kpis?.find((k) => !k.error)
          return (
            <div key={m.id} className="card mod-card" onClick={() => onOpen(m.id)}>
              <div className="card-header"><i className={m.icon} /><span className="no">{m.no}</span>{m.name}</div>
              <div className="card-body">
                {!kpis[m.id] ? <div className="empty">Loading…</div> : !first ? <div className="empty">No data available.</div> : (
                  <div className="mini">{Object.entries(first.values).slice(0, 4).map(([k, v]) => (
                    <div key={k}><div className="v">{fmt(v)}</div><div className="l">{first.labels?.[k] || k}</div></div>
                  ))}</div>
                )}
              </div>
            </div>
          )
        })}
      </div>
    </>
  )
}
