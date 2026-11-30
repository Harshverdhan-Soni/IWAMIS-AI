import React, { useEffect, useMemo, useRef, useState } from 'react'
import { fmt } from '../api.js'

// Dependency-free slippy map: Web-Mercator tiles as <img> (any {z}/{x}/{y}
// tile server, or none) + an SVG layer of points. Drag to pan, wheel / buttons
// to zoom, hover for a tooltip, click for details. If the tile server cannot be
// reached (offline / blocked network) the points still plot on a plain grid.
const TILE = 256
const MIN_Z = 5, MAX_Z = 17
const clampLat = (lat) => Math.max(-85, Math.min(85, lat))
const project = (lat, lng, z) => {
  const s = TILE * 2 ** z, r = (clampLat(lat) * Math.PI) / 180
  return [((lng + 180) / 360) * s, ((1 - Math.log(Math.tan(r) + 1 / Math.cos(r)) / Math.PI) / 2) * s]
}
const unproject = (x, y, z) => {
  const s = TILE * 2 ** z, lng = (x / s) * 360 - 180
  const n = Math.PI - (2 * Math.PI * y) / s
  return [(180 / Math.PI) * Math.atan(0.5 * (Math.exp(n) - Math.exp(-n))), lng]
}

export default function MapView({ layers = [], tileUrl = '', attribution = '', center = [33.6, 75], zoom = 7,
                                  height = 560, onSelect, selected, fitKey }) {
  const box = useRef(null)
  const [size, setSize] = useState({ w: 900, h: height })
  const [view, setView] = useState({ lat: center[0], lng: center[1], z: zoom })
  const [tip, setTip] = useState(null)
  const [tileErr, setTileErr] = useState(0); const [tileOk, setTileOk] = useState(0)
  const drag = useRef(null)

  useEffect(() => {
    if (!box.current) return
    const ro = new ResizeObserver(([e]) => setSize({ w: Math.max(300, e.contentRect.width), h: height }))
    ro.observe(box.current); return () => ro.disconnect()
  }, [height])

  const pts = useMemo(() => layers.flatMap((L) => (L.rows || []).filter((r) => typeof r[L.chart.lat] === 'number' && typeof r[L.chart.lng] === 'number')
    .map((r) => ({ L, r, lat: r[L.chart.lat], lng: r[L.chart.lng] }))), [layers])

  // fit to the data whenever the data set changes (filters, layers toggled)
  useEffect(() => {
    if (!pts.length) return
    const lats = pts.map((p) => p.lat), lngs = pts.map((p) => p.lng)
    const [n, s, e, w] = [Math.max(...lats), Math.min(...lats), Math.max(...lngs), Math.min(...lngs)]
    let z = MAX_Z
    for (; z > MIN_Z; z--) {
      const [x1, y1] = project(n, w, z), [x2, y2] = project(s, e, z)
      if (x2 - x1 < size.w - 80 && y2 - y1 < size.h - 80) break
    }
    setView({ lat: (n + s) / 2, lng: (e + w) / 2, z: Math.min(z, 12) })
  }, [fitKey, size.w])     // eslint-disable-line react-hooks/exhaustive-deps

  const [cx, cy] = project(view.lat, view.lng, view.z)
  const ox = cx - size.w / 2, oy = cy - size.h / 2
  const toScreen = (lat, lng) => { const [x, y] = project(lat, lng, view.z); return [x - ox, y - oy] }

  const tiles = []
  if (tileUrl) {
    const n = 2 ** view.z
    for (let tx = Math.floor(ox / TILE); tx <= Math.floor((ox + size.w) / TILE); tx++)
      for (let ty = Math.floor(oy / TILE); ty <= Math.floor((oy + size.h) / TILE); ty++) {
        if (ty < 0 || ty >= n) continue
        const wx = ((tx % n) + n) % n
        tiles.push({ key: `${view.z}/${tx}/${ty}`, left: tx * TILE - ox, top: ty * TILE - oy,
                     src: tileUrl.replace('{z}', view.z).replace('{x}', wx).replace('{y}', ty).replace('{s}', 'abc'[(wx + ty) % 3]) })
      }
  }
  const baseDown = tileUrl && tileErr > 2 && tileOk === 0
  // Without a base map, label each division at the centre of its points (computed from the data)
  const divLabels = useMemo(() => {
    const g = {}
    pts.forEach((p) => { const d = p.r.division_name; if (d) (g[d] = g[d] || []).push(p) })
    return Object.entries(g).filter(([, a]) => a.length >= 3).map(([d, a]) => ({
      name: d.replace(/^R&B Division /, '').replace(/^Mechanical Division /, 'Mech. '),
      lat: a.reduce((s, p) => s + p.lat, 0) / a.length, lng: a.reduce((s, p) => s + p.lng, 0) / a.length }))
  }, [pts])

  const zoomAt = (dz, sx = size.w / 2, sy = size.h / 2) => setView((v) => {
    const z = Math.max(MIN_Z, Math.min(MAX_Z, v.z + dz)); if (z === v.z) return v
    const [vx, vy] = project(v.lat, v.lng, v.z)
    const [plat, plng] = unproject(vx - size.w / 2 + sx, vy - size.h / 2 + sy, v.z)   // keep the point under the cursor fixed
    const [px, py] = project(plat, plng, z)
    const [lat, lng] = unproject(px - sx + size.w / 2, py - sy + size.h / 2, z)
    return { lat, lng, z }
  })
  const onWheel = (e) => { e.preventDefault(); const b = box.current.getBoundingClientRect(); zoomAt(e.deltaY < 0 ? 1 : -1, e.clientX - b.left, e.clientY - b.top) }
  useEffect(() => {
    const el = box.current; if (!el) return
    el.addEventListener('wheel', onWheel, { passive: false }); return () => el.removeEventListener('wheel', onWheel)
  })
  const down = (e) => { if (e.button !== 0 || e.target.tagName === 'circle') return; /* clicks on points select them */ drag.current = { x: e.clientX, y: e.clientY, cx, cy, moved: false }; box.current.setPointerCapture?.(e.pointerId) }
  const move = (e) => {
    const d = drag.current; if (!d) return
    const dx = e.clientX - d.x, dy = e.clientY - d.y
    if (Math.abs(dx) + Math.abs(dy) > 3) d.moved = true
    const [lat, lng] = unproject(d.cx - dx, d.cy - dy, view.z); setView((v) => ({ ...v, lat, lng }))
  }
  const up = () => { setTimeout(() => { drag.current = null }, 0) }

  // marker size: by the layer's size field (e.g. persons killed), 5–11 px
  const maxSize = useMemo(() => Object.fromEntries(layers.map((L) => [L.template,
    Math.max(1, ...(L.rows || []).map((r) => Number(r[L.chart.size]) || 0))])), [layers])
  const k = view.z >= 10 ? 1.25 : view.z >= 8 ? 1 : 0.85        // a little larger when zoomed in
  const radius = (p) => k * (p.L.chart.size ? 4 + 5 * Math.sqrt((Number(p.r[p.L.chart.size]) || 0) / maxSize[p.L.template]) : 4.5)

  return (
    <div className={`map-box${baseDown || !tileUrl ? ' no-base' : ''}`} ref={box} style={{ height }}
         onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerLeave={() => { up(); setTip(null) }}>
      {!baseDown && tiles.map((t) => <img key={t.key} className="map-tile" src={t.src} alt="" draggable={false} referrerPolicy="strict-origin-when-cross-origin" style={{ left: t.left, top: t.top }}
                             onError={(e) => { e.currentTarget.style.visibility = 'hidden'; setTileErr((n) => n + 1) }} onLoad={() => setTileOk((n) => n + 1)} />)}
      <svg className="map-svg" width={size.w} height={height} role="img" aria-label="Map of points">
        {pts.map((p, i) => {
          const [x, y] = toScreen(p.lat, p.lng)
          if (x < -20 || y < -20 || x > size.w + 20 || y > height + 20) return null
          const sel = selected && selected.r === p.r
          return <circle key={i} cx={x} cy={y} r={radius(p) + (sel ? 3 : 0)} fill={p.L.color} fillOpacity={sel ? 1 : 0.82}
                         stroke={sel ? '#c8962a' : '#fff'} strokeWidth={sel ? 3 : 1.5} style={{ cursor: 'pointer' }}
                         onPointerEnter={() => setTip({ x, y, p })} onPointerLeave={() => setTip(null)}
                         onClick={(e) => { e.stopPropagation(); if (!drag.current?.moved) onSelect?.(p) }} />
        })}
        {(baseDown || !tileUrl) && divLabels.map((d) => { const [x, y] = toScreen(d.lat, d.lng)
          return <text key={d.name} x={x} y={y - 16} textAnchor="middle" className="map-label">{d.name}</text> })}
      </svg>
      {tip && <div className="ch-tip" style={{ left: Math.min(tip.x + 12, size.w - 230), top: Math.max(6, tip.y - 52) }}>
        <b>{String(tip.p.r[tip.p.L.chart.label] ?? tip.p.L.name)}</b><span>{tip.p.L.name}</span>
        {tip.p.L.chart.size && <span>{tip.p.L.labels?.[tip.p.L.chart.size] || tip.p.L.chart.size}: {fmt(tip.p.r[tip.p.L.chart.size])}</span>}
      </div>}
      <div className="map-ctl" onPointerDown={(e) => e.stopPropagation()}>
        <button type="button" onClick={() => zoomAt(1)} aria-label="Zoom in">+</button>
        <button type="button" onClick={() => zoomAt(-1)} aria-label="Zoom out">−</button>
      </div>
      {(baseDown || !tileUrl) && <div className="map-note">Base map not available on this network — points are plotted at their coordinates.</div>}
      {tileUrl && !baseDown && attribution && <div className="map-attr">{attribution}</div>}
      {!pts.length && <div className="map-empty">No points to show for the chosen layers and filters.</div>}
    </div>
  )
}
