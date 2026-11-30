import React, { useEffect, useRef, useState } from 'react'
import { fmt, human } from '../api.js'

// Dependency-free charts in the WAMIS look. Forms follow the data's job:
//   hbar      — ranked magnitude, one hue (navy)
//   line      — trend over time, single series, crosshair + tooltip
//   segments  — one whole split into ordered stages (tall segmented bar + legend),
//               sequential navy ramp: earlier stage = lighter
const NAVY = '#0d2c5f'
export const STAGE_RAMP = ['#b9c8e3', '#7a96c6', '#3d6199', '#0d2c5f']   // light → dark (validated)

// Compact magnitude labels (lakh / crore are number magnitudes, not a currency claim)
export const compact = (v) => {
  if (typeof v !== 'number') return fmt(v)
  const a = Math.abs(v)
  if (a >= 1e7) return `${(v / 1e7).toFixed(a >= 1e9 ? 0 : 1)} Cr`
  if (a >= 1e5) return `${(v / 1e5).toFixed(1)} L`
  if (a >= 1e4) return `${(v / 1e3).toFixed(0)}k`
  return fmt(v)
}
// Amounts are stored in ₹ lakh: show "354 L" below 1 crore and "12.4 Cr" above (100 lakh = 1 crore)
export const isLakh = (label) => /lakh/i.test(String(label || ''))
export const compactFor = (v, label) => {
  if (typeof v !== 'number' || !isLakh(label)) return compact(v)
  const a = Math.abs(v)
  if (a === 0) return '0'
  if (a >= 100) return `${(v / 100).toLocaleString('en-IN', { maximumFractionDigits: a >= 100000 ? 0 : 1 })} Cr`
  return `${v.toLocaleString('en-IN', { maximumFractionDigits: 1 })} L`
}
const monthLabel = (s) => {
  const [y, m] = String(s).split('-'); const d = new Date(+y, +m - 1, 1)
  return isNaN(d) ? s : d.toLocaleString('en-IN', { month: 'short' }) + ' ' + String(y).slice(2)
}

function Tip({ tip }) {
  if (!tip) return null
  return <div className="ch-tip" style={{ left: tip.x, top: tip.y }}><b>{tip.title}</b><span>{tip.text}</span></div>
}

// ── Ranked horizontal bars ─────────────────────────────────────────
export function HBarChart({ rows, label, value, unit = '', labels = {}, max = 10, compactRows = false }) {
  const [tip, setTip] = useState(null)
  const box = useRef(null)
  if (!rows?.length) return <div className="empty">No data to chart.</div>
  const shown = rows.slice(0, max)
  const top = Math.max(...shown.map((r) => Math.abs(r[value] || 0)), 1)
  const move = (e, r) => {
    const b = box.current.getBoundingClientRect()
    setTip({ x: e.clientX - b.left + 12, y: e.clientY - b.top + 12, title: String(r[label] ?? '—'),
             text: `${labels[value] || human(value)}: ${fmt(r[value])}${unit}` })
  }
  return (
    <div className="ch-box" ref={box} onMouseLeave={() => setTip(null)}>
      <div className={`hbar${compactRows ? ' compact' : ''}`}>
        {shown.map((r, i) => (
          <div className="hbar-row" key={i} onMouseMove={(e) => move(e, r)}>
            <div className="hbar-label" title={String(r[label] ?? '')}>{String(r[label] ?? '—')}</div>
            <div className="hbar-track"><div className="hbar-fill" style={{ width: `${Math.max(1.5, (Math.abs(r[value] || 0) / top) * 100)}%`, background: NAVY }} /></div>
            <div className="hbar-val">{compactFor(r[value], labels[value])}{unit}</div>
          </div>
        ))}
      </div>
      {rows.length > max && <div className="ch-note">Top {max} of {rows.length} shown — full list in the table.</div>}
      <Tip tip={tip} />
    </div>
  )
}

// ── Line (trend) ───────────────────────────────────────────────────
export function LineChart({ rows, x, value, labels = {}, height = 220 }) {
  const box = useRef(null)
  const [w, setW] = useState(600)
  const [hover, setHover] = useState(null)
  useEffect(() => {
    if (!box.current) return
    const ro = new ResizeObserver(([e]) => setW(Math.max(280, e.contentRect.width)))
    ro.observe(box.current); return () => ro.disconnect()
  }, [])
  if (!rows?.length) return <div className="empty">No data to chart.</div>
  const pts = [...rows].sort((a, b) => String(a[x]).localeCompare(String(b[x])))
  const xl = (v) => (x === 'month' ? monthLabel(v) : String(v))      // e.g. financial years stay "2024-25"
  const pad = { l: 52, r: 22, t: 14, b: 26 }
  const iw = w - pad.l - pad.r, ih = height - pad.t - pad.b
  const vmax = Math.max(...pts.map((p) => p[value] || 0), 1) * 1.1
  const X = (i) => pad.l + (pts.length === 1 ? iw / 2 : (i / (pts.length - 1)) * iw)
  const Y = (v) => pad.t + ih - ((v || 0) / vmax) * ih
  const path = pts.map((p, i) => `${i ? 'L' : 'M'}${X(i).toFixed(1)},${Y(p[value]).toFixed(1)}`).join('')
  const area = `${path}L${X(pts.length - 1)},${pad.t + ih}L${X(0)},${pad.t + ih}Z`
  const ticks = [0, .25, .5, .75, 1].map((f) => vmax / 1.1 * f)
  const step = Math.ceil(pts.length / Math.max(2, Math.floor(iw / 70)))
  const onMove = (e) => {
    const b = box.current.getBoundingClientRect(); const mx = e.clientX - b.left
    const i = Math.max(0, Math.min(pts.length - 1, Math.round(((mx - pad.l) / iw) * (pts.length - 1))))
    setHover(i)
  }
  const last = pts.length - 1
  return (
    <div className="ch-box" ref={box} onMouseMove={onMove} onMouseLeave={() => setHover(null)}>
      <svg width={w} height={height} role="img" aria-label={`${labels[value] || human(value)} by ${x}`}>
        {ticks.map((t, i) => (
          <g key={i}>
            <line x1={pad.l} x2={w - pad.r} y1={Y(t)} y2={Y(t)} stroke="#e6eaf0" strokeWidth="1" />
            <text x={pad.l - 8} y={Y(t) + 4} textAnchor="end" className="ch-axis">{compactFor(Math.round(t), labels[value])}</text>
          </g>
        ))}
        {pts.map((p, i) => ((i % step === 0 && last - i >= step * 0.6) || i === last) &&
          <text key={i} x={X(i)} y={height - 8} textAnchor={i === last ? 'end' : i === 0 ? 'start' : 'middle'} className="ch-axis">{xl(p[x])}</text>)}
        <path d={area} fill={NAVY} opacity="0.07" />
        <path d={path} fill="none" stroke={NAVY} strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
        <circle cx={X(last)} cy={Y(pts[last][value])} r="4" fill={NAVY} stroke="#fff" strokeWidth="2" />
        {hover !== null && <>
          <line x1={X(hover)} x2={X(hover)} y1={pad.t} y2={pad.t + ih} stroke="#9aa8bb" strokeWidth="1" />
          <circle cx={X(hover)} cy={Y(pts[hover][value])} r="5" fill="#c8962a" stroke="#fff" strokeWidth="2" />
        </>}
      </svg>
      {hover !== null && <div className="ch-tip" style={{ left: Math.min(X(hover) + 10, w - 170), top: Math.max(4, Y(pts[hover][value]) - 46) }}>
        <b>{xl(pts[hover][x])}</b><span>{labels[value] || human(value)}: {fmt(pts[hover][value])}</span></div>}
    </div>
  )
}

// ── Tall segmented bar (stages of one whole) ───────────────────────
export function SegmentedBar({ values = {}, parts = [], labels = {}, mini = false }) {
  const [tip, setTip] = useState(null)
  const box = useRef(null)
  const vals = parts.map((p) => Math.max(0, Number(values[p]) || 0))
  const total = vals.reduce((a, b) => a + b, 0)
  if (!total) return <div className="empty">No items.</div>
  const ramp = STAGE_RAMP.slice(STAGE_RAMP.length - parts.length)   // keep darkest = last stage
  return (
    <div className="ch-box" ref={box} onMouseLeave={() => setTip(null)}>
      <div className={`seg${mini ? ' mini' : ''}`}>
        {parts.map((p, i) => vals[i] > 0 && (
          <div key={p} className="seg-block" style={{ flexGrow: vals[i], background: ramp[i], color: i < 2 && ramp.length > 2 ? '#14202e' : '#fff' }}
               onMouseMove={(e) => { const b = box.current.getBoundingClientRect(); setTip({ x: e.clientX - b.left + 12, y: e.clientY - b.top + 12, title: labels[p] || human(p), text: `${fmt(vals[i])} · ${Math.round(vals[i] / total * 100)}%` }) }}>
            {!mini && vals[i] / total >= 0.09 && <span>{Math.round(vals[i] / total * 100)}%</span>}
          </div>
        ))}
      </div>
      <div className="seg-legend">
        {parts.map((p, i) => <div key={p}><i style={{ background: ramp[i] }} />{labels[p] || human(p)} <b>{fmt(vals[i])}</b></div>)}
      </div>
      <Tip tip={tip} />
    </div>
  )
}

// ── Grouped columns: 2–3 series with one unit (e.g. budget vs expenditure) ──
export const SERIES = ['#0d2c5f', '#c8962a', '#3d8b7a']        // navy, gold, teal — fixed order, never cycled
export function ColumnsChart({ rows, x, series = [], labels = {}, height = 240 }) {
  const box = useRef(null)
  const [w, setW] = useState(600)
  const [hover, setHover] = useState(null)
  useEffect(() => {
    if (!box.current) return
    const ro = new ResizeObserver(([e]) => setW(Math.max(280, e.contentRect.width)))
    ro.observe(box.current); return () => ro.disconnect()
  }, [])
  if (!rows?.length) return <div className="empty">No data to chart.</div>
  const pts = [...rows].sort((a, b) => String(a[x]).localeCompare(String(b[x])))
  const pad = { l: 60, r: 16, t: 14, b: 28 }
  const iw = w - pad.l - pad.r, ih = height - pad.t - pad.b
  const vmax = Math.max(...pts.flatMap((p) => series.map((s) => p[s] || 0)), 1) * 1.1
  const slot = iw / pts.length, gap = 2
  const bw = Math.min(34, (slot * 0.7 - gap * (series.length - 1)) / series.length)
  const gx = (i) => pad.l + i * slot + (slot - (bw * series.length + gap * (series.length - 1))) / 2
  const Y = (v) => pad.t + ih - ((v || 0) / vmax) * ih
  const ticks = [0, .25, .5, .75, 1].map((f) => vmax / 1.1 * f)
  const lab0 = labels[series[0]]
  const maxCh = Math.max(4, Math.floor(slot / 6.2))
  const fit = (t) => (t.length > maxCh ? t.slice(0, maxCh - 1) + '…' : t)     // full name in the tooltip
  return (
    <div className="ch-box" ref={box} onMouseLeave={() => setHover(null)}>
      <div className="col-legend">{series.map((s, k) => <span key={s}><i style={{ background: SERIES[k] }} />{labels[s] || human(s)}</span>)}</div>
      <svg width={w} height={height} role="img" aria-label={series.map((s) => labels[s] || s).join(' vs ') + ' by ' + x}>
        {ticks.map((t, i) => <g key={i}>
          <line x1={pad.l} x2={w - pad.r} y1={Y(t)} y2={Y(t)} stroke="#e6eaf0" strokeWidth="1" />
          <text x={pad.l - 8} y={Y(t) + 4} textAnchor="end" className="ch-axis">{compactFor(Math.round(t), lab0)}</text></g>)}
        {pts.map((p, i) => <g key={i} onMouseMove={() => setHover(i)}>
          <rect x={pad.l + i * slot} y={pad.t} width={slot} height={ih} fill={hover === i ? '#f2f5fa' : 'transparent'} />
          {series.map((s, k) => {
            const v = p[s] || 0, y = Y(v), h = Math.max(1, pad.t + ih - y), bx = gx(i) + k * (bw + gap)
            return <path key={s} fill={SERIES[k]} d={`M${bx},${pad.t + ih}V${y + Math.min(4, h)}Q${bx},${y} ${bx + Math.min(4, bw / 2)},${y}H${bx + bw - Math.min(4, bw / 2)}Q${bx + bw},${y} ${bx + bw},${y + Math.min(4, h)}V${pad.t + ih}Z`} />
          })}
          <text x={pad.l + i * slot + slot / 2} y={height - 9} textAnchor="middle" className="ch-axis">{fit(String(p[x]))}</text>
        </g>)}
        <line x1={pad.l} x2={w - pad.r} y1={pad.t + ih} y2={pad.t + ih} stroke="#c9d2de" />
      </svg>
      {hover !== null && <div className="ch-tip" style={{ left: Math.min(pad.l + hover * slot + slot * .6, w - 220), top: 30 }}>
        <b>{String(pts[hover][x])}</b>
        {series.map((s) => <span key={s}>{labels[s] || human(s)}: {fmt(pts[hover][s])}</span>)}
        {Object.keys(pts[hover]).filter((k) => k !== x && !series.includes(k)).map((k) => <span key={k}>{labels[k] || human(k)}: {fmt(pts[hover][k])}</span>)}
      </div>}
    </div>
  )
}

// Pick the right chart for a template result
export function ChartFor({ chart, rows, values, labels, compactRows }) {
  if (!chart) return null
  if (chart.type === 'segments') return <SegmentedBar values={values || rows?.[0]} parts={chart.parts} labels={labels} mini={compactRows} />
  if (chart.type === 'line') return <LineChart rows={rows} x={chart.x} value={chart.value} labels={labels} height={compactRows ? 160 : 220} />
  if (chart.type === 'columns') return <ColumnsChart rows={rows} x={chart.x} series={chart.series} labels={labels} height={compactRows ? 180 : 240} />
  if (chart.type === 'hbar') return <HBarChart rows={rows} label={chart.label} value={chart.value} unit={chart.unit || ''} labels={labels} max={compactRows ? 6 : 10} compactRows={compactRows} />
  return null
}

// ── Forecast: actual (solid) + forecast (dashed) + 80% band ─────────
export function ForecastChart({ f, height = 240, historyMonths = 18 }) {
  const vl = f?.value_label
  const box = useRef(null)
  const [w, setW] = useState(600)
  const [hover, setHover] = useState(null)
  useEffect(() => {
    if (!box.current) return
    const ro = new ResizeObserver(([e]) => setW(Math.max(280, e.contentRect.width)))
    ro.observe(box.current); return () => ro.disconnect()
  }, [])
  if (!f?.ok) return <div className="empty">{f?.reason || 'No forecast available.'}</div>
  const hist = f.history.slice(-historyMonths).map((h) => ({ month: h.month, actual: h.value }))
  const fut = f.points.map((p) => ({ month: p.month, value: p.value, lo: p.lo, hi: p.hi }))
  const all = [...hist, ...fut]
  const pad = { l: 56, r: 22, t: 16, b: 26 }
  const iw = w - pad.l - pad.r, ih = height - pad.t - pad.b
  const vmax = Math.max(...hist.map((h) => h.actual), ...fut.map((p) => p.hi), 1) * 1.08
  const X = (i) => pad.l + (i / (all.length - 1)) * iw
  const Y = (v) => pad.t + ih - (v / vmax) * ih
  const h0 = hist.length - 1
  const histPath = hist.map((h, i) => `${i ? 'L' : 'M'}${X(i).toFixed(1)},${Y(h.actual).toFixed(1)}`).join('')
  const fcPath = `M${X(h0)},${Y(hist[h0].actual)}` + fut.map((p, k) => `L${X(h0 + k + 1).toFixed(1)},${Y(p.value).toFixed(1)}`).join('')
  const band = `M${X(h0)},${Y(hist[h0].actual)}` + fut.map((p, k) => `L${X(h0 + k + 1)},${Y(p.hi)}`).join('') +
    [...fut].reverse().map((p, k) => `L${X(all.length - 1 - k)},${Y(p.lo)}`).join('') + `L${X(h0)},${Y(hist[h0].actual)}Z`
  const ticks = [0, .25, .5, .75, 1].map((t) => (vmax / 1.08) * t)
  const step = Math.ceil(all.length / Math.max(2, Math.floor(iw / 70)))
  const last = all.length - 1
  const onMove = (e) => {
    const b = box.current.getBoundingClientRect()
    setHover(Math.max(0, Math.min(last, Math.round(((e.clientX - b.left - pad.l) / iw) * last))))
  }
  const hv = hover !== null ? all[hover] : null
  const hy = hv ? Y(hv.actual ?? hv.value) : 0
  return (
    <div className="ch-box" ref={box} onMouseMove={onMove} onMouseLeave={() => setHover(null)}>
      <svg width={w} height={height} role="img" aria-label="Actual and forecast">
        {ticks.map((t, i) => <g key={i}>
          <line x1={pad.l} x2={w - pad.r} y1={Y(t)} y2={Y(t)} stroke="#e6eaf0" strokeWidth="1" />
          <text x={pad.l - 8} y={Y(t) + 4} textAnchor="end" className="ch-axis">{compactFor(Math.round(t), vl)}</text></g>)}
        {all.map((p, i) => ((i % step === 0 && last - i >= step * 0.6) || i === last) &&
          <text key={i} x={X(i)} y={height - 8} textAnchor={i === last ? 'end' : i === 0 ? 'start' : 'middle'} className="ch-axis">{monthLabel(p.month)}</text>)}
        <rect x={X(h0)} y={pad.t} width={X(last) - X(h0)} height={ih} fill="#faf3e2" opacity="0.6" />
        <line x1={X(h0)} x2={X(h0)} y1={pad.t} y2={pad.t + ih} stroke="#c8962a" strokeWidth="1" />
        <text x={X(h0) + 6} y={pad.t + 12} className="ch-axis" style={{ fill: '#8a6a15', fontWeight: 700 }}>Forecast →</text>
        <path d={band} fill={NAVY} opacity="0.12" />
        <path d={histPath} fill="none" stroke={NAVY} strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
        <path d={fcPath} fill="none" stroke={NAVY} strokeWidth="2" strokeDasharray="6 5" strokeLinecap="round" />
        <circle cx={X(h0)} cy={Y(hist[h0].actual)} r="4" fill={NAVY} stroke="#fff" strokeWidth="2" />
        {hv && <><line x1={X(hover)} x2={X(hover)} y1={pad.t} y2={pad.t + ih} stroke="#9aa8bb" strokeWidth="1" />
          <circle cx={X(hover)} cy={hy} r="5" fill="#c8962a" stroke="#fff" strokeWidth="2" /></>}
      </svg>
      <div className="fc-legend"><span><i className="solid" />Actual</span><span><i className="dash" />Forecast</span><span><i className="band" />80% range</span></div>
      {hv && <div className="ch-tip" style={{ left: Math.min(X(hover) + 10, w - 190), top: Math.max(4, hy - 58) }}>
        <b>{monthLabel(hv.month)}{hv.actual === undefined ? ' · forecast' : ''}</b>
        {hv.actual !== undefined ? <span>Actual: {fmt(hv.actual)}</span>
          : <><span>Forecast: {fmt(hv.value)}</span><span>80% range: {fmt(hv.lo)} – {fmt(hv.hi)}</span></>}
      </div>}
    </div>
  )
}
