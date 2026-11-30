import React, { useEffect, useState } from 'react'
import { api } from '../api.js'
import KpiCard from '../components/KpiCard.jsx'
import Chat from '../components/Chat.jsx'

// Landing dashboard: one headline KPI card per permitted module + global chat.
export default function Dashboard({ modules, domain, onOpen }) {
  const [kpis, setKpis] = useState({})
  useEffect(() => {
    modules.forEach((m) => api(`/modules/${m.id}/kpis`).then((r) => setKpis((k) => ({ ...k, [m.id]: r }))).catch(() => {}))
  }, [modules])
  const later = (domain?.modules || []).filter((m) => !m.enabled)
  return (
    <>
      <h1>Dashboard</h1>
      <div className="sub">Modules available to your role. Click a module for its analytics.</div>
      <div className="grid">
        {modules.map((m) => {
          const first = kpis[m.id]?.kpis?.[0]
          return (
            <div key={m.id} className="card tile" onClick={() => onOpen(m.id)}>
              <div className="no">{m.no}</div><h3>{m.name}</h3>
              {first ? <KpiCard kpi={first} /> : <div className="sub">Loading…</div>}
            </div>
          )
        })}
      </div>
      <div style={{ marginTop: 16 }}><Chat examples={['How many works are delayed?', 'What is TS?', 'Contractors whose enlistment is expiring']} /></div>
      {later.length > 0 && <div className="sub" style={{ marginTop: 16 }}>Coming in later phases: {later.map((m) => `${m.no} ${m.name}`).join(' · ')}</div>}
    </>
  )
}
