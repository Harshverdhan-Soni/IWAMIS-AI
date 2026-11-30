import React from 'react'

// Mirrors WAMIS layout/Menu.jsp: brand header (logo, IWAMS-style brand, gold
// divider, Cinzel department), section headings, Font Awesome menu items.
const badgeText = (n) => (n > 9999 ? `${Math.round(n / 1000)}k` : n.toLocaleString('en-IN'))

export default function Sidebar({ domain, modules, active, onOpen, badges = {}, traceAvailable = false, mapAvailable = false }) {
  const t = domain?.theme || {}
  const allowed = new Set(modules.map((m) => m.id))
  const later = (domain?.modules || []).filter((m) => !m.enabled)
  return (
    <nav className="side-navbar">
      <div className="sidenav-header">
        <img className="wm-brand-logo" src={t.logo || '/iwams.png'} alt="IWAMS" />
        <div className="wm-brand">{t.brand || 'IWAMS'} <span className="wm-brand-gold">{t.brand_gold || 'AI'}</span></div>
        <div className="wm-divider" aria-hidden="true" />
        <span className="wm-dept">{t.dept}</span>
        <span className="wm-dept-sub">{t.dept_sub}</span>
      </div>
      <h5 className="sidenav-heading">Main</h5>
      <ul className="side-menu">
        <li><a className={active === 'home' ? 'active' : ''} onClick={() => onOpen('home')}><i className="fas fa-home" />Home</a></li>
        {mapAvailable && <li><a className={active === 'map' ? 'active' : ''} onClick={() => onOpen('map')}><i className="fas fa-map-location-dot" />GIS Map</a></li>}
        {traceAvailable && <li><a className={active === 'trace' ? 'active' : ''} onClick={() => onOpen('trace')}><i className="fas fa-route" />Work Trace</a></li>}
      </ul>
      <h5 className="sidenav-heading">Modules</h5>
      <ul className="side-menu">
        {modules.map((m) => (
          <li key={m.id}><a className={active === m.id ? 'active' : ''} onClick={() => onOpen(m.id)} title={m.name}>
            <i className={m.icon || 'fas fa-circle'} />{m.menu_label || m.name}
            {badges[m.id]?.count > 0 && <span className="m-badge" title={badges[m.id].hint}>{badgeText(badges[m.id].count)}</span>}</a></li>
        ))}
      </ul>
      {later.length > 0 && <>
        <h5 className="sidenav-heading">Coming next</h5>
        <ul className="side-menu">
          {later.map((m) => (
            <li key={m.id}><a className="disabled" title={`${m.name} — phase ${m.phase}`}>
              <i className={m.icon || 'fas fa-circle'} />{m.menu_label || m.name}<span className="phase">{m.phase}</span></a></li>
          ))}
        </ul>
      </>}
      <div className="s-foot">C-DAC · {domain?.name || 'IWAMS AI'} v0.1</div>
    </nav>
  )
}
