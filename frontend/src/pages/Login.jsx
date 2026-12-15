import React, { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, auth } from '../api'

const ROLE_DESC = {
  R1: 'Risk dashboard, overview, replay', R2: 'Live Monitor, alerts, AI assistant', R3: 'Zone views, calendar, approvals',
  R4: 'Department alerts & tasks', R5: 'Field view on phone', R6: 'Missing persons', R7: 'Planning workbench, zones', R8: 'Rules, feeds, users',
}

export default function Login() {
  const [meta, setMeta] = useState(null)
  const [username, setU] = useState('operator')
  const [password, setP] = useState('kumbh123')
  const [otp, setOtp] = useState(null)
  const [code, setCode] = useState('')
  const [err, setErr] = useState(null)
  const nav = useNavigate()
  useEffect(() => { api.get('/api/meta').then(setMeta).catch((e) => setErr('The server is not reachable. Start it with run.bat and reload this page.')) }, [])

  const login = async (e) => {
    e && e.preventDefault()
    setErr(null)
    try {
      const r = await api.post('/api/auth/login', { username, password })
      if (r.otp_required) { setOtp(r); setCode(''); return }
      auth.set(r.token, r.user); nav('/'); location.reload()
    } catch (e) { setErr(e.message) }
  }
  const verify = async (e) => {
    e.preventDefault()
    try { const r = await api.post('/api/auth/otp', { username, otp: code }); auth.set(r.token, r.user); nav('/'); location.reload() } catch (e) { setErr(e.message) }
  }
  const users = (meta?.users || []).filter((u) => u.role !== 'R5')
  return (
    <div className="login-bg">
      <div className="login">
        <div className="hero">
          <div className="brand" style={{ fontSize: 18 }}><div className="logo" />Kumbh Digital Twin</div>
          <p className="muted" style={{ marginTop: 14 }}>Nashik–Trimbakeshwar Simhastha Kumbh 2027 · EoI Proof of Concept</p>
          <p style={{ lineHeight: 1.6 }}>Cameras and feeds → placed on the map → density, risk and forecasts → rules raise alerts → each alert becomes a task for a named team → the system confirms the area is back to normal → everything is logged for replay.</p>
          <ul className="muted" style={{ lineHeight: 1.8, paddingLeft: 18 }}>
            <li>AOI-1 Ramkund / Godavari ghats · AOI-2 Trimbakeshwar–Kushavarta</li>
            <li>Open-source stack: FastAPI, MapLibre GL, LightGBM, NetworkX, Shapely, Ollama (optional LLM)</li>
            <li>All live feeds simulated in the agreed formats (marked <span className="badge b-SIM">SIM</span>)</li>
          </ul>
          <a href="/field" className="badge b-Resolved">Field team? Open the phone field view</a>
        </div>
        <div className="form-side">
          <h1>Sign in</h1>
          {!otp ? (
            <form className="col" onSubmit={login}>
              <div className="muted" style={{ fontSize: 12 }}>Demo users (password <code>kumbh123</code>) – pick a role:</div>
              <div className="userpick">
                {users.map((u) => (
                  <button type="button" key={u.id} className={username === u.id ? 'on' : ''} onClick={() => setU(u.id)}>
                    <b>{u.role} · {u.name}</b><small className="muted">{ROLE_DESC[u.role]}{u.two_factor ? ' · 2FA' : ''}</small>
                  </button>
                ))}
              </div>
              <label className="field">Username<input value={username} onChange={(e) => setU(e.target.value)} autoComplete="username" /></label>
              <label className="field">Password<input type="password" value={password} onChange={(e) => setP(e.target.value)} autoComplete="current-password" /></label>
              <button className="primary" style={{ justifyContent: 'center', padding: 10 }}>Sign in</button>
            </form>
          ) : (
            <form className="col" onSubmit={verify}>
              <div>Two-factor login for <b>{otp.user.name}</b>. Enter the OTP sent by SMS.</div>
              <div className="card" style={{ fontSize: 12.5 }}>PoC: SMS is simulated – your OTP is <b className="mono" style={{ fontSize: 16 }}>{otp.sim_otp}</b></div>
              <label className="field">OTP<input value={code} onChange={(e) => setCode(e.target.value)} autoFocus inputMode="numeric" /></label>
              <button className="primary" style={{ justifyContent: 'center', padding: 10 }}>Verify</button>
              <button type="button" className="ghost" onClick={() => setOtp(null)}>Back</button>
            </form>
          )}
          {err && <div className="err">{err}</div>}
        </div>
      </div>
    </div>
  )
}
