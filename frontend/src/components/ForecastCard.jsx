import React from 'react'
import { fmt } from '../api.js'
import { ForecastChart, compact } from './Charts.jsx'
import Download from './Download.jsx'
import { downloadCSV, downloadPNG, downloadSVG, forecastRows } from '../export.js'

const monthName = (ym) => { const [y, m] = ym.split('-'); return new Date(+y, +m - 1, 1).toLocaleString('en-IN', { month: 'short', year: 'numeric' }) }

// Arrow shows direction; colour shows whether that direction is good for this series
// (e.g. more EOT requests = bad). Neutral series stay grey.
export function Change({ pct, good = 'up' }) {
  if (pct === null || pct === undefined) return <span className="fc-chg flat">—</span>
  const dir = pct > 2 ? 'up' : pct < -2 ? 'down' : 'flat'
  const tone = dir === 'flat' || good === 'neutral' ? 'flat' : dir === good ? 'good' : 'bad'
  const icon = dir === 'up' ? 'fa-arrow-trend-up' : dir === 'down' ? 'fa-arrow-trend-down' : 'fa-arrow-right'
  return <span className={`fc-chg ${tone}`} title={tone === 'good' ? 'favourable' : tone === 'bad' ? 'unfavourable' : ''}><i className={`fas ${icon}`} /> {pct > 0 ? '+' : ''}{Number(pct).toFixed(1)}%</span>
}

// Outlook card: forecast chart, key computed figures, method + accuracy, suggested measures (HITL).
export default function ForecastCard({ f, small = false }) {
  if (!f) return <div className="card viz-card"><div className="card-body"><div className="empty">Computing forecast…</div></div></div>
  const m = f.metrics || {}
  return (
    <div className="card viz-card fc-card">
      <div className="card-header"><i className="fas fa-chart-line" />Outlook — {f.series}
        {f.ok && <Download csv={() => downloadCSV(forecastRows(f), { lower_80: '80% range — lower', upper_80: '80% range — upper' }, `forecast ${f.series}`, { template: f.template, scope: f.scope })}
          png={() => downloadPNG({ kind: 'forecast', f }, `Forecast — ${f.series}`, `${f.method} · ${f.scope || ''}`, { template: f.template })}
          svg={() => downloadSVG({ kind: 'forecast', f }, `Forecast — ${f.series}`, `${f.method} · ${f.scope || ''}`, { template: f.template })} />}</div>
      <div className="card-body">
        {!f.ok ? <div className="empty">{f.reason}</div> : <>
          <div className="fc-stats">
            <div title={fmt(m.next_6_total)}><span>Next 6 months</span><b>{compact(m.next_6_total)}</b></div>
            {m.yoy_change_pct !== null && m.yoy_change_pct !== undefined && <div><span>vs same months last year</span><b><Change pct={m.yoy_change_pct} good={f.good_direction} /></b></div>}
            <div><span>vs last 6 months</span><b><Change pct={m.change_pct} good={f.good_direction} /></b></div>
            <div><span>Backtested accuracy</span><b>{f.accuracy_pct !== null && f.accuracy_pct !== undefined ? `${fmt(f.accuracy_pct)}%` : 'n/a'}</b></div>
          </div>
          <ForecastChart f={f} height={small ? 180 : 240} historyMonths={small ? 12 : 18} />
          {!small && f.advice?.length > 0 && <div className="fc-advice">
            <div className="fc-advice-h"><i className="fas fa-lightbulb" /> Suggested provisional measures <span>for officer decision</span></div>
            <ul>{f.advice.map((a, i) => <li key={i}>{a}</li>)}</ul>
          </div>}
          <div className="ch-note">{f.method} · forecast starts after the last month in the data ({monthName(m.last_month_in_data)}) · computed in code, not by the AI model.</div>
        </>}
      </div>
    </div>
  )
}
