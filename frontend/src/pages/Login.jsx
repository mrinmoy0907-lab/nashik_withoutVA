import React, { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, auth } from '../api'
import hero from '../assets/login-hero.webp'
import './login.css'

// Front page. The artwork carries the title, logos and feature tiles; the form and the
// animations sit on top of it at fixed positions (in % of the 1672 × 941 artwork).
const ROLE_DESC = {
  R1: 'Risk dashboard, overview, replay', R2: 'Live Monitor, alerts, AI assistant', R3: 'Zone views, calendar, approvals',
  R4: 'Department alerts & tasks', R6: 'Missing persons', R7: 'Planning workbench, zones', R8: 'Rules, feeds, users',
}
// feature tiles in the artwork: [left %, width %, name]
const TILES = [[2.6, 13.5, 'GIS & base maps'], [16.2, 13.5, '3D digital twin'], [29.8, 13.6, 'Mela operations'], [43.4, 13.6, 'Crowd analytics'],
  [57, 13.3, 'Asset management'], [70.3, 13.3, 'Incidents & alerts'], [83.7, 13.7, 'Analytics & reports']]
const PINS = [[46.4, 16.8], [42.7, 38.8], [43.7, 59.3]]

const User = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7"><circle cx="12" cy="8" r="4" /><path d="M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6" /></svg>
const Lock = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7"><rect x="5" y="10" width="14" height="11" rx="2" /><path d="M8 10V7a4 4 0 0 1 8 0v3" /><circle cx="12" cy="15.5" r="1.3" /></svg>
const Eye = ({ off }) => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z" /><circle cx="12" cy="12" r="3" />{off && <path d="M4 4l16 16" />}</svg>
const Arrow = () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2"><path d="M5 12h14M13 6l6 6-6 6" /></svg>

export default function Login() {
  const [meta, setMeta] = useState(null)
  const [username, setU] = useState('operator')
  const [password, setP] = useState('kumbh123')
  const [show, setShow] = useState(false)
  const [otp, setOtp] = useState(null)
  const [code, setCode] = useState('')
  const [msg, setMsg] = useState(null)
  const [busy, setBusy] = useState(false)
  const nav = useNavigate()
  useEffect(() => { api.get('/api/meta').then(setMeta).catch(() => setMsg(['err', 'The server is not reachable. Start it and reload this page.'])) }, [])
  const users = (meta?.users || []).filter((u) => u.role !== 'R5')
  const done = (r) => { auth.set(r.token, r.user); nav('/'); location.reload() }

  const login = async (e) => {
    e && e.preventDefault()
    setMsg(null); setBusy(true)
    try {
      const r = await api.post('/api/auth/login', { username, password })
      if (r.otp_required) { setOtp(r); setCode(''); return }
      done(r)
    } catch (e) { setMsg(['err', e.message]) } finally { setBusy(false) }
  }
  const verify = async (e) => {
    e.preventDefault(); setMsg(null)
    try { done(await api.post('/api/auth/otp', { username, otp: code })) } catch (e) { setMsg(['err', e.message]) }
  }
  const forgot = () => setMsg(['info', 'Ask the portal administrator to reset your password.'])

  // diyas drifting up over the river (fixed seeds so the layout is stable)
  const diyas = useMemo(() => Array.from({ length: 18 }, (_, i) => ({ l: 14 + ((i * 37) % 40), t: 64 + ((i * 53) % 18), d: 6 + (i % 5) * 1.6, w: (i * 0.73) % 7 })), [])

  const userIn = (
    <label className="lp-in" style={{ top: '40.7%' }}><User />
      <input value={username} onChange={(e) => setU(e.target.value)} placeholder="Username" autoComplete="username" aria-label="Username" /></label>
  )
  const passIn = (
    <label className="lp-in" style={{ top: '48%', animationDelay: '.15s' }}><Lock />
      <input type={show ? 'text' : 'password'} value={password} onChange={(e) => setP(e.target.value)} placeholder="Password" autoComplete="current-password" aria-label="Password" />
      <button type="button" className="lp-eye" onClick={() => setShow(!show)} aria-label={show ? 'Hide password' : 'Show password'}><Eye off={!show} /></button></label>
  )
  const roleSel = users.length > 0 && (
    <select value={users.some((u) => u.id === username) ? username : ''} onChange={(e) => { setU(e.target.value); setP('kumbh123') }} aria-label="Demo role">
      <option value="" disabled>Choose a demo role…</option>
      {users.map((u) => <option key={u.id} value={u.id}>{u.role} · {u.name} – {ROLE_DESC[u.role] || ''}</option>)}
    </select>
  )

  return (
    <div className="lp-bg">
      <div className="lp-stage">
        <img className="lp-art" src={hero} alt="Nashik Kumbh 2027 – Web GIS and Digital Twin Portal" draggable="false" />
        <div className="lp-sheen" />
        <div className="lp-abs lp-title" />
        <svg className="lp-route" viewBox="0 0 1672 941" preserveAspectRatio="none" aria-hidden="true">
          <path d="M731 548 C 700 480, 690 430, 714 378 S 760 250, 776 172" />
        </svg>
        {PINS.map(([x, y], i) => <span key={i} className="lp-abs lp-pin" style={{ left: `${x}%`, top: `${y}%` }} />)}
        <div className="lp-abs lp-scan" />
        {diyas.map((p, i) => <span key={i} className="lp-abs lp-diya" style={{ left: `${p.l}%`, top: `${p.t}%`, animationDuration: `${p.d}s`, animationDelay: `${p.w}s` }} />)}
        <div className="lp-abs lp-card" />
        {TILES.map(([l, w, t], i) => <div key={t} className="lp-abs lp-tile" style={{ left: `${l}%`, width: `${w}%`, animationDelay: `${i}s` }} title={`${t} – available after sign-in`} />)}
        <svg className="lp-abs lp-waves" viewBox="0 0 1672 90" preserveAspectRatio="none" aria-hidden="true">
          <path d="M0 50 C 200 20, 400 80, 600 50 S 1000 20, 1200 50 S 1600 80, 1800 50" />
          <path d="M0 65 C 220 40, 420 90, 640 62 S 1040 35, 1260 62 S 1640 90, 1800 62" />
          <path d="M0 78 C 240 60, 460 95, 680 76 S 1080 55, 1300 76 S 1660 95, 1800 76" />
        </svg>

        {!otp ? (
          <form className="lp-form" onSubmit={login}>
            {userIn}{passIn}
            <button className="lp-btn" disabled={busy}>{busy ? 'Signing in…' : 'Login'} <Arrow /></button>
            <button type="button" className="lp-forgot" onClick={forgot} aria-label="Forgot password" />
            {msg && <div className={`lp-msg ${msg[0]}`} role="status">{msg[1]}</div>}
            {roleSel && <div className="lp-role"><span>Demo</span>{roleSel}</div>}
          </form>
        ) : (
          <form className="lp-otp" onSubmit={verify}>
            <b style={{ fontSize: '1.3cqw' }}>Two-step sign-in</b>
            <div>Enter the one-time code sent by SMS to <b>{otp.user.name}</b>.</div>
            {otp.sim_otp && <div style={{ color: '#b9cbe2' }}>Demo code: <b className="code">{otp.sim_otp}</b></div>}
            <label className="lp-in"><Lock /><input value={code} onChange={(e) => setCode(e.target.value)} autoFocus inputMode="numeric" placeholder="One-time code" aria-label="One-time code" /></label>
            <button className="lp-btn">Verify <Arrow /></button>
            <button type="button" className="ghost" onClick={() => setOtp(null)}>Back</button>
            {msg && <div className={`lp-msg ${msg[0]}`} style={{ position: 'static', width: 'auto' }}>{msg[1]}</div>}
          </form>
        )}
        <a href="/field" className="lp-field">Field team? Open the phone view</a>
      </div>

      <div className="lp-mobile">
        {!otp ? (
          <form className="lp-mform" onSubmit={login}>
            <h2>Sign in</h2>
            <div style={{ color: '#b9cbe2', fontSize: 14 }}>Access the integrated Mela management platform</div>
            {userIn}{passIn}
            <button className="lp-btn" disabled={busy}>{busy ? 'Signing in…' : 'Login'} <Arrow /></button>
            {msg && <div className={`lp-msg ${msg[0]}`}>{msg[1]}</div>}
            {roleSel}
            <a href="/field" style={{ color: '#b9cbe2', fontSize: 14 }}>Field team? Open the phone view</a>
          </form>
        ) : (
          <form className="lp-mform" onSubmit={verify}>
            <h2>Two-step sign-in</h2>
            {otp.sim_otp && <div>Demo code: <b>{otp.sim_otp}</b></div>}
            <label className="lp-in"><Lock /><input value={code} onChange={(e) => setCode(e.target.value)} inputMode="numeric" placeholder="One-time code" /></label>
            <button className="lp-btn">Verify <Arrow /></button>
            {msg && <div className={`lp-msg ${msg[0]}`}>{msg[1]}</div>}
          </form>
        )}
      </div>
    </div>
  )
}
