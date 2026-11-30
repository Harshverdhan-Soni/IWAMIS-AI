import React from 'react'
import { fmt } from '../api.js'

export default function ResultTable({ rows, labels = {} }) {
  if (!rows?.length) return <div className="sub">No matching records.</div>
  const cols = Object.keys(rows[0])
  return (
    <div style={{ overflowX: 'auto' }}>
      <table><thead><tr>{cols.map((c) => <th key={c}>{labels[c] || c.replaceAll('_', ' ')}</th>)}</tr></thead>
        <tbody>{rows.map((r, i) => <tr key={i}>{cols.map((c) => <td key={c}>{fmt(r[c])}</td>)}</tr>)}</tbody></table>
    </div>
  )
}
