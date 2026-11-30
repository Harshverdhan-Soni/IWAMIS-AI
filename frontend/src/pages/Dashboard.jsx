import React, { useEffect, useState } from 'react'
import { api, fmt } from '../api.js'
import { Change } from '../components/ForecastCard.jsx'
import { compact, compactFor, ChartFor } from '../components/Charts.jsx'
import Download from '../components/Download.jsx'
import DataTable from '../components/DataTable.jsx'
import { downloadCSV, downloadPNG, downloadSVG, specFor } from '../export.js'

// Home: one card per permitted module with its headline KPIs (click → module page).
function Headline({ home, onOpen }) {
  if (!home?.headline?.length) return null
  return (
    <div className="headline">
      {home.headline.map((t) => (
        <button key={t.label} type="button" className={`hl ${t.tone || ''}`} title={t.hint || `Open ${t.module || ''}`}
                onClick={() => t.module && onOpen(t.module)} disabled={!t.module}>
          <i className={t.icon} /><b title={fmt(t.value)}>{typeof t.value === 'number' && t.value >= 100000 ? compact(t.value) : fmt(t.value)}</b><span>{t.label}</span>
        </button>
      ))}
    </div>
  )
}

function QuickTrace({ onTrace }) {
  const [q, setQ] = useState('')
  return (
    <form className="quick-trace" onSubmit={(e) => { e.preventDefault(); q.trim() && onTrace(null, q.trim()) }}>
      <i className="fas fa-route" />
      <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Work Trace — enter a work ID or title words" maxLength={80} />
      <button className="btn btn-primary sm">Trace</button>
    </form>
  )
}

export default function Dashboard({ modules, onOpen, home, onTrace }) {
  const [kpis, setKpis] = useState({})
  const [outlook, setOutlook] = useState({})
  const fcTemplates = modules.flatMap((m) => m.templates.filter((t) => t.forecast).map((t) => ({ ...t, module: m })))
  useEffect(() => {
    modules.forEach((m) => api(`/modules/${m.id}/kpis`).then((r) => setKpis((k) => ({ ...k, [m.id]: r }))).catch(() => {}))
    fcTemplates.forEach((t) => api(`/templates/${t.id}/forecast`).then((r) => setOutlook((o) => ({ ...o, [t.id]: r }))).catch(() => {}))
  }, [modules])
  return (
    <>
      <h1 className="page-title">Dashboard</h1>
      <div className="sub">Modules available to your role. Open a module for its analytics, or ask IWAMS Sahayak.{home?.scope ? ` Scope: ${home.scope}.` : ''}</div>
      <Headline home={home} onOpen={onOpen} />
      {home?.trace_available && <QuickTrace onTrace={onTrace} />}
      {home?.budget?.rows?.length > 0 && (() => { const b = home.budget; return (
        <div className="card" style={{ marginBottom: 14 }}>
          <div className="card-header"><i className="fas fa-scale-balanced" />{b.title}
            <span className="sub" style={{ margin: '0 0 0 auto', fontWeight: 500 }}>latest year is part-spent</span>
            <Download csv={() => downloadCSV(b.rows, b.labels, b.title, { template: b.template, scope: b.scope })}
              png={() => downloadPNG(specFor(b.chart, b.rows, null, b.labels), b.title, b.scope, { template: b.template })}
              svg={() => downloadSVG(specFor(b.chart, b.rows, null, b.labels), b.title, b.scope, { template: b.template })} /></div>
          <div className="card-body budget-grid">
            <ChartFor chart={b.chart} rows={b.rows} labels={b.labels} />
            <DataTable rows={b.rows} labels={b.labels} index={false} />
          </div>
        </div>) })()}
      {fcTemplates.length > 0 && <div className="card" style={{ marginBottom: 14 }}>
        <div className="card-header"><i className="fas fa-wand-magic-sparkles" />Outlook — next 6 months <span className="sub" style={{ margin: '0 0 0 auto', fontWeight: 500 }}>next 6 months vs same months last year · computed from history · click to open</span>
          <Download csv={() => downloadCSV(fcTemplates.filter((t) => outlook[t.id]?.ok).map((t) => { const m = outlook[t.id].metrics; return {
            series: t.forecast.series, module: t.module.name, last_month_in_data: m.last_month_in_data, next_6_months_total: m.next_6_total,
            change_pct: m.headline_change_pct, compared_with: m.basis, backtested_accuracy_pct: outlook[t.id].accuracy_pct, method: outlook[t.id].method } }), null, 'outlook next 6 months')} /></div>
        <div className="card-body" style={{ paddingTop: 4, paddingBottom: 4 }}>
          {fcTemplates.map((t) => {
            const f = outlook[t.id]; const m = f?.metrics || {}
            return (
              <div key={t.id} className="outlook-row" onClick={() => onOpen(t.module.id)}>
                <div className="nm"><i className={t.module.icon} />{t.forecast.series[0].toUpperCase() + t.forecast.series.slice(1)} <span className="sub" style={{ margin: 0 }}>· {t.module.menu_label}</span></div>
                <div className="tot" title={f?.ok ? fmt(m.next_6_total) : ''}>{f ? (f.ok ? compactFor(m.next_6_total, f.value_label) : '—') : '…'}</div>
                <div title={f?.ok ? `vs ${m.basis}` : ''}>{f?.ok ? <Change pct={m.headline_change_pct} good={f.good_direction} /> : <span className="sub" style={{ margin: 0 }}>{f ? 'insufficient history' : ''}</span>}</div>
              </div>
            )
          })}
        </div>
      </div>}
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
