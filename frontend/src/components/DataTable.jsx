import React from 'react'
import { fmt, human, isNum } from '../api.js'

// Rows that carry a project_id open that work's Work Trace when onTrace is given.
export default function DataTable({ rows, labels = {}, compact = false, prefer = null, onTrace = null, index = true }) {
  if (!rows?.length) return <div className="empty">No matching records.</div>
  const all = Object.keys(rows[0])
  // In the narrow assistant panel: hide internal id columns and show at most 4 columns
  // (the Download button always exports every column).
  let cols = all
  if (compact) {     // 2 leading descriptive columns + the analysis' key measure
    const ids = all.filter((c) => !c.endsWith('_id'))
    cols = ids.slice(0, 2)
    const key = prefer && ids.includes(prefer) ? prefer : ids[ids.length - 1]
    if (key && !cols.includes(key)) cols.push(key)
  }
  const hidden = all.length - cols.length
  return (
    <div className="table-wrap">
      <table className="wm-table">
        <thead><tr>{!compact && index && <th>Sl.No</th>}{cols.map((c) => <th key={c}>{labels[c] || human(c)}</th>)}</tr></thead>
        <tbody>{rows.map((r, i) => (
          <tr key={i} className={onTrace && r.project_id ? 'traceable' : ''} title={onTrace && r.project_id ? 'Open Work Trace' : undefined}
              onClick={onTrace && r.project_id ? () => onTrace(r.project_id) : undefined}>{!compact && index && <td>{i + 1}</td>}{cols.map((c) => <td key={c} className={isNum(r[c]) ? 'num' : ''}>{c.endsWith('_id') ? r[c] : fmt(r[c])}</td>)}</tr>
        ))}</tbody>
      </table>
      {onTrace && rows[0]?.project_id && <div className="ch-note"><i className="fas fa-route" /> Click a work to open its Work Trace.</div>}
      {compact && hidden > 0 && <div className="ch-note">{hidden} more column(s) in the download.</div>}
    </div>
  )
}
