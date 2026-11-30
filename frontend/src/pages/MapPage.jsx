import React, { useEffect, useState } from 'react'
import { api, fmt } from '../api.js'
import MapView from '../components/MapView.jsx'
import FilterBar, { qs, FILTER_NAMES } from '../components/FilterBar.jsx'
import Download from '../components/Download.jsx'
import { downloadCSV } from '../export.js'

// GIS map: one layer per kind of geotagged record (works, accidents, QC sites,
// snow clearance, road cutting). Each layer is fetched under the user's role
// and division scope; the common filters apply to every layer that supports them.
export default function MapPage({ onTrace }) {
  const [cfg, setCfg] = useState(null); const [err, setErr] = useState('')
  const [on, setOn] = useState({}); const [data, setData] = useState({})
  const [filters, setFilters] = useState({}); const [sel, setSel] = useState(null)
  const fkey = qs(filters)

  useEffect(() => { api('/map').then((c) => { setCfg(c); setOn(Object.fromEntries(c.layers.map((l, i) => [l.template, l.on ?? i < 2]))) }).catch((e) => setErr(e.message)) }, [])
  useEffect(() => {
    if (!cfg) return
    setSel(null)
    const params = { ...Object.fromEntries(Object.entries(filters).filter(([, v]) => v !== '')), limit: 15000 }
    cfg.layers.forEach((l) => {
      setData((d) => ({ ...d, [l.template]: { ...(d[l.template] || {}), loading: true } }))
      api(`/templates/${l.template}/run`, { method: 'POST', body: { params } })
        .then((r) => setData((d) => ({ ...d, [l.template]: r })))
        .catch((e) => setData((d) => ({ ...d, [l.template]: { error: e.message, rows: [] } })))
    })
  }, [cfg, fkey])

  if (err) return <div className="err">{err}</div>
  if (!cfg) return <div className="empty">Loading…</div>
  const supported = [...new Set(cfg.layers.flatMap((l) => l.filters || []))]
  const shown = cfg.layers.filter((l) => on[l.template]).map((l) => ({ ...l, rows: data[l.template]?.rows || [] }))
  const fitKey = shown.map((l) => `${l.template}:${l.rows.length}`).join('|') + fkey
  const scope = Object.values(data).find((d) => d?.scope)?.scope || cfg.scope

  return (
    <>
      <h1 className="page-title"><i className="fas fa-map-location-dot" style={{ color: 'var(--wm-gold)', marginRight: 8 }} />GIS Map</h1>
      <div className="sub">Geotagged records across modules, for your role and divisions. Scope: {scope}.</div>
      <FilterBar supported={supported} value={filters} onChange={setFilters} />
      <div className="map-layers">
        {cfg.layers.map((l) => {
          const d = data[l.template]; const n = d?.rows?.length
          return (
            <div key={l.template} className={`map-chip${on[l.template] ? ' on' : ''}`}>
              <button type="button" onClick={() => setOn((o) => ({ ...o, [l.template]: !o[l.template] }))} aria-pressed={!!on[l.template]}
                      title={`${on[l.template] ? 'Hide' : 'Show'} ${l.name} · ${l.module_name}`}>
                <i className="dot" style={{ background: l.color }} /><i className={l.icon} />{l.name}
                <b>{d?.loading ? '…' : d?.error ? '!' : fmt(n ?? 0)}</b>
                {d?.not_applied?.length > 0 && <i className="fas fa-circle-info nf-dot"
                  title={`This layer has no ${d.not_applied.map((k) => FILTER_NAMES[k].toLowerCase()).join(' / ')} field, so that filter is not applied to it.`} />}
              </button>
              {n > 0 && <Download csv={() => downloadCSV(d.rows, d.labels, l.name + ' locations', { template: l.template, scope: d.scope })} />}
            </div>
          )
        })}
      </div>
      <div className="map-wrap">
        <div className="card map-card">
          <MapView layers={shown} tileUrl={cfg.tile_url} attribution={cfg.attribution} center={cfg.center} zoom={cfg.zoom}
                   onSelect={setSel} selected={sel} fitKey={fitKey} />
        </div>
        <div className="card map-side">
          <div className="card-header"><i className="fas fa-location-dot" />{sel ? sel.L.name : 'Details'}</div>
          <div className="card-body">
            {!sel ? <div className="empty">Click a point on the map to see its details.</div> : (
              <>
                <div className="map-kv">{Object.entries(sel.r).filter(([k]) => !k.endsWith('_id')).map(([k, v]) => (
                  <div key={k}><span>{sel.L.labels?.[k] || k.replaceAll('_', ' ')}</span><b>{fmt(v)}</b></div>))}</div>
                {sel.r.project_id && onTrace && <button className="btn btn-primary sm mt" onClick={() => onTrace(sel.r.project_id)}>
                  <i className="fas fa-route" /> Open Work Trace</button>}
                <div className="sub" style={{ marginTop: 10 }}>Source: {sel.L.module_name}</div>
              </>
            )}
          </div>
        </div>
      </div>
      {shown.some((l) => data[l.template]?.not_applied?.length) && <div className="sub" style={{ marginTop: 8 }}>
        <i className="fas fa-circle-info" style={{ color: 'var(--wm-gold)' }} /> Layers marked ⓘ cannot use every chosen filter
        (accidents, snow clearance and road cutting have no road / bridge / building field) and show all records in your scope for it.</div>}
      <div className="sub mt">Only records with valid coordinates inside Jammu &amp; Kashmir are plotted. Base map tiles are loaded by your browser; the data points come from IWAMS AI.</div>
    </>
  )
}
