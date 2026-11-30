import React from 'react'
import { fmt, human, isNum } from '../api.js'

export default function DataTable({ rows, labels = {}, compact = false }) {
  if (!rows?.length) return <div className="empty">No matching records.</div>
  const cols = Object.keys(rows[0])
  return (
    <div className="table-wrap">
      <table className="wm-table">
        <thead><tr>{!compact && <th>Sl.No</th>}{cols.map((c) => <th key={c}>{labels[c] || human(c)}</th>)}</tr></thead>
        <tbody>{rows.map((r, i) => (
          <tr key={i}>{!compact && <td>{i + 1}</td>}{cols.map((c) => <td key={c} className={isNum(r[c]) ? 'num' : ''}>{c.endsWith('_id') ? r[c] : fmt(r[c])}</td>)}</tr>
        ))}</tbody>
      </table>
    </div>
  )
}
