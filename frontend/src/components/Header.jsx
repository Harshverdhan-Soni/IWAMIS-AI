import React from 'react'

// Mirrors WAMIS layout/Header.jsp chrome: navy bar + gold rule, sidebar toggle,
// user identity, gold-outline "WAMIS AI" launcher for the Copilot rail.
export default function Header({ domain, user, onToggleSide, onToggleAi, onLogout }) {
  const t = domain?.theme || {}
  return (
    <header className="header">
      <button className="toggle-btn" onClick={onToggleSide} aria-label="Toggle menu"><i className="fas fa-bars" /></button>
      <div className="brand-text">IWAMIS-AI<small>{domain?.long_name}</small></div>
      <div className="spacer" />
      <button type="button" className="wai-launch" onClick={onToggleAi}><i className="fas fa-wand-magic-sparkles" /> {t.copilot_launcher || 'WAMIS AI'}</button>
      <div className="wm-user">
        <b>{user.full_name || user.username}</b>
        <span>{user.role_label} · {user.scope_level === 'state' ? 'All divisions' : `${user.scope_ids.length} division(s)`}</span>
      </div>
      <button className="hdr-btn" onClick={onLogout} title="Sign out"><i className="fas fa-right-from-bracket" /></button>
    </header>
  )
}
