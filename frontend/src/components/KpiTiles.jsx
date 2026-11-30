import React from 'react'
import { fmt } from '../api.js'

// Big amounts: whole numbers; shrink the figure so it never overflows the tile.
const tileText = (v) => fmt(typeof v === 'number' && Math.abs(v) >= 100000 ? Math.round(v) : v)
const tileSize = (txt) => (txt.length > 13 ? 18 : txt.length > 10 ? 22 : txt.length > 8 ? 26 : 30)

// WAMIS KPI tile palette: gold = counts/amounts, teal = averages, emerald = done/valid,
// terracotta = pending/delayed/expired (ATR), navy = everything else.
function look(key, label) {
  const s = `${key} ${label}`.toLowerCase()
  if (/delay|expired|terminat|blacklist|awaiting|overdue|barred|ungraded|killed|injur|fatal|vacan|escalat|slip|high-priority|left \(|not yet|past scheduled|pending|\(check|not recorded/.test(s)) return ['terracotta', 'fa-triangle-exclamation']
  if (/complet|approved|valid|passed|accorded|granted|decided|finally/.test(s)) return ['emerald', 'fa-circle-check']
  if (/amount|cost|value|allocation/.test(s)) return ['gold', 'fa-indian-rupee-sign']
  if (/avg|average|%|pci|progress/.test(s)) return ['teal', 'fa-chart-line']
  return ['navy', 'fa-chart-column']
}

export default function KpiTiles({ values = {}, labels = {} }) {
  const entries = Object.entries(values)
  if (!entries.length) return <div className="empty">No data.</div>
  return (
    <div className="tiles">
      {entries.map(([k, v]) => {
        const label = labels[k] || k.replaceAll('_', ' ')
        const [tone, icon] = look(k, label)
        return (
          <div key={k} className={`tile ${tone}`}>
            <i className={`fa-solid ${icon} wm`} />
            <div className="l">{label}</div>
            <div className="v" style={{ fontSize: tileSize(tileText(v)) }}>{tileText(v)}</div>
          </div>
        )
      })}
    </div>
  )
}
