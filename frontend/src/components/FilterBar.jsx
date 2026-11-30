import React, { useEffect, useState } from 'react'
import { api } from '../api.js'

// Common filters, in one row above a module's analytics (same in every module):
// division (honours the user's scope), district, financial year (Apr–Mar),
// asset type. Only filters that some analysis on the page supports are shown.
let OPTIONS = null
export const FILTER_KEYS = ['division', 'district', 'fy', 'asset_type']
export const FILTER_NAMES = { division: 'Division', district: 'District', fy: 'Financial year', asset_type: 'Asset type' }

export const qs = (f) => {
  const p = Object.entries(f || {}).filter(([, v]) => v !== '' && v !== null && v !== undefined)
  return p.length ? '?' + p.map(([k, v]) => `${k}=${encodeURIComponent(v)}`).join('&') : ''
}

export default function FilterBar({ supported = [], value = {}, onChange }) {
  const [opt, setOpt] = useState(OPTIONS)
  useEffect(() => { if (!OPTIONS) api('/filters').then((o) => { OPTIONS = o; setOpt(o) }).catch(() => {}) }, [])
  if (!opt) return null
  const keys = FILTER_KEYS.filter((k) => supported.includes(k) && !(k === 'division' && opt.division.length < 2))
  if (!keys.length) return null
  const set = (k, v) => onChange({ ...value, [k]: v })
  const active = Object.values(value).some((v) => v !== '' && v !== undefined)
  const sel = (k, items, all) => (
    <label className="fb-item" key={k}>
      <span>{FILTER_NAMES[k]}</span>
      <select value={value[k] ?? ''} onChange={(e) => set(k, e.target.value)}>
        <option value="">{all}</option>
        {items.map((o) => typeof o === 'string' ? <option key={o} value={o}>{o}</option> : <option key={o.id} value={o.id}>{o.name}</option>)}
      </select>
    </label>
  )
  return (
    <div className="filter-bar" role="group" aria-label="Filters">
      <i className="fas fa-filter fb-ico" />
      {keys.includes('division') && sel('division', opt.division, 'All divisions')}
      {keys.includes('district') && sel('district', opt.district, 'All districts')}
      {keys.includes('fy') && sel('fy', opt.fy, 'All years')}
      {keys.includes('asset_type') && sel('asset_type', opt.asset_type, 'Roads, bridges & buildings')}
      {active && <button type="button" className="fb-clear" onClick={() => onChange({})}><i className="fas fa-xmark" /> Clear</button>}
    </div>
  )
}

// Small tag on a card whose analysis cannot apply some of the active filters
export function NotFiltered({ keys }) {
  if (!keys?.length) return null
  return <span className="nf-tag" title={`This analysis has no ${keys.map((k) => FILTER_NAMES[k].toLowerCase()).join(' / ')} field, so it shows all of your scope.`}>
    <i className="fas fa-circle-info" /> Not filtered by {keys.map((k) => FILTER_NAMES[k].toLowerCase()).join(', ')}</span>
}
