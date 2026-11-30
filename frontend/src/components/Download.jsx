import React, { useEffect, useRef, useState } from 'react'
import { asFormat } from '../export.js'

// Compact download menu: pass any of csv / png / svg callbacks (and optionally
// xlsx). A csv callback automatically also offers a formatted Excel workbook.
export default function Download({ csv, xlsx, png, svg, label = '', title = 'Download', light = false }) {
  const [open, setOpen] = useState(false)
  const ref = useRef(null)
  useEffect(() => {
    const off = (e) => ref.current && !ref.current.contains(e.target) && setOpen(false)
    document.addEventListener('mousedown', off); return () => document.removeEventListener('mousedown', off)
  }, [])
  const excel = xlsx || (csv && (() => asFormat('xlsx', csv)))
  const items = [excel && ['Excel (formatted)', 'fa-file-excel', excel], csv && ['CSV (raw data)', 'fa-file-csv', csv], png && ['PNG image', 'fa-file-image', png], svg && ['SVG (vector)', 'fa-bezier-curve', svg]].filter(Boolean)
  if (!items.length) return null
  const go = (fn) => (e) => { e.stopPropagation(); setOpen(false); fn() }
  return (
    <div className={`dl${light ? ' light' : ''}`} ref={ref} onClick={(e) => e.stopPropagation()}>
      <button type="button" className="dl-btn" title={title} aria-label={title}
              onClick={(e) => { e.stopPropagation(); items.length === 1 ? items[0][2]() : setOpen((o) => !o) }}>
        <i className="fas fa-download" />{label && <span>{label}</span>}
      </button>
      {open && <div className="dl-menu">{items.map(([t, ic, fn]) => <button key={t} type="button" onClick={go(fn)}><i className={`fas ${ic}`} />{t}</button>)}</div>}
    </div>
  )
}
