import Icon from '../components/Icon'
import React, { useMemo, useState } from 'react'
import TwinMap from '../components/TwinMap'
import { api, auth } from '../api'
import { useAsync, useLive } from '../store'
import { Badge, Card, Field, PageHead, Table, useBusy } from '../components/ui'
import { AOI, baseLayers, fc, pt } from '../mapstyle'

export default function Suitability() {
  const { layers: L, toast } = useLive()
  const presets = useAsync(() => api.get('/api/suitability/presets'), [])
  const [fac, setFac] = useState('medical_camp')
  const [w, setW] = useState(null)
  const [excl, setExcl] = useState(['river_buffer', 'heritage', 'private'])
  const [n, setN] = useState(5)
  const [minArea, setMinArea] = useState(2000)
  const [res, setRes] = useState(null)
  const [pick, setPick] = useState([])
  const [busy, run] = useBusy()
  const P = presets.data
  const weights = w || (P ? P.presets[fac] : {})
  const total = Object.values(weights).reduce((a, b) => a + Number(b), 0)
  const go = () => run(async () => { try { const r = await api.post('/api/suitability/run', { facility: fac, weights, exclusions: excl, n_sites: n, min_area: minArea }); setRes(r); setPick(r.sites.map((s) => s.rank)) } catch (e) { toast(e.message, 'danger') } })
  const layers = useMemo(() => {
    if (!L) return []
    const out = [...baseLayers(L)]
    if (res) {
      out.push({ id: 'suit', type: 'fill', data: res.map, paint: { 'fill-color': ['match', ['get', 'class'], 'High', '#2ecc71', 'Medium', '#f1c40f', '#e67e22'], 'fill-opacity': 0.35 }, tooltip: (p) => `Suitability: <b>${p.class}</b>` })
      out.push({ id: 'excl', type: 'fill', data: res.exclusions, paint: { 'fill-color': '#8e44ad', 'fill-opacity': 0.18 }, tooltip: (p) => `Excluded: ${p.exclusion}` })
      out.push({ id: 'sites', type: 'fill', data: fc(res.sites.map((s) => ({ type: 'Feature', geometry: s.geometry, properties: { rank: s.rank, score: s.score } }))), paint: { 'fill-color': '#00e5ff', 'fill-opacity': 0.5, 'fill-outline-color': '#fff' } })
      out.push({ id: 'sitep', type: 'circle', data: fc(res.sites.map((s) => pt(s.lon, s.lat, { rank: s.rank, score: s.score }))), paint: { 'circle-radius': 10, 'circle-color': '#0b1424', 'circle-stroke-color': '#00e5ff', 'circle-stroke-width': 2 }, tooltip: (p) => `Site #${p.rank} · score ${p.score}` })
    }
    return out
  }, [L, res])
  // zoom to the result: the best sites are often 1-2 km from the ghats, outside the opening view
  const fit = useMemo(() => {
    if (!res?.sites?.length) return null
    const xs = [...res.sites.map((s) => s.lon), AOI['AOI-1'].center[0]], ys = [...res.sites.map((s) => s.lat), AOI['AOI-1'].center[1]]
    return [[Math.min(...xs), Math.min(...ys)], [Math.max(...xs), Math.max(...ys)]]
  }, [res])
  return (
    <div className="page">
      <PageHead title="Site suitability of temporary infrastructure" desc="UC-01 · Weighted overlay (AHP-style weights) on a 20 m grid: slope from DTM, flood / river distance, road access, network walk distance to ghats and hospitals; exclusions removed; best-location search with minimum area and spacing; publish as Planned in the temporary layer." />
      <div className="split-l">
        <Card title="Criteria">
          <Field label="Facility type"><select value={fac} onChange={(e) => { setFac(e.target.value); setW(null) }}>{P && Object.keys(P.presets).map((k) => <option key={k} value={k}>{k.replace('_', ' ')}</option>)}</select></Field>
          <h3 style={{ marginTop: 10 }}>Weights <span className={Math.round(total) === 100 ? 'muted' : 'sample'}>(sum {total}%)</span></h3>
          {P && Object.entries(weights).map(([k, v]) => (
            <div key={k} className="row" style={{ fontSize: 12.5 }}><span style={{ width: 170 }}>{P.labels[k]}</span>
              <input type="range" min="0" max="60" value={v} className="grow" onChange={(e) => setW({ ...weights, [k]: Number(e.target.value) })} /><b style={{ width: 30 }}>{v}</b></div>
          ))}
          <h3 style={{ marginTop: 10 }}>Exclusions</h3>
          {P && Object.entries(P.exclusions).map(([k, l]) => <label key={k} className="row" style={{ fontSize: 13 }}><input type="checkbox" checked={excl.includes(k)} onChange={() => setExcl(excl.includes(k) ? excl.filter((x) => x !== k) : [...excl, k])} />{l}</label>)}
          <div className="form" style={{ marginTop: 10 }}>
            <Field label="Number of sites"><input type="number" value={n} onChange={(e) => setN(Number(e.target.value))} /></Field>
            <Field label="Minimum area m²"><input type="number" value={minArea} onChange={(e) => setMinArea(Number(e.target.value))} /></Field>
          </div>
          <div className="row" style={{ marginTop: 10 }}><button className="primary" disabled={busy} onClick={go}>{busy ? 'Running…' : <><Icon name="play" size={14} />Run analysis</>}</button>
            {res && ['R7', 'R8'].includes(auth.user.role) && <button onClick={async () => { try { const r = await api.post('/api/suitability/publish', { run_id: res.run_id, ranks: pick }); toast(`Published ${r.published.length} site(s) as Planned`, 'ok') } catch (e) { toast(e.message, 'danger') } }}>Publish {pick.length} as Planned</button>}</div>
          {busy && <div className="hint" style={{ marginTop: 6 }}>Scoring every 20 m cell and walking distances on the network – a few seconds.</div>}
          {res && !res.sites.length && <div className="warnbox" style={{ marginTop: 8 }}>No site meets the minimum area outside the exclusions. Lower the minimum area, untick an exclusion or change the weights, then run again.</div>}
          {res && <div className="muted" style={{ fontSize: 12, marginTop: 6 }}>{res.cells.toLocaleString('en-IN')} cells scored, {res.eligible_cells.toLocaleString('en-IN')} eligible · {res.seconds} s</div>}
        </Card>
        <div className="col">
          <TwinMap center={AOI['AOI-1'].center} zoom={14.9} layers={layers} fit={fit} style={{ height: 460 }}>
            <div className="map-overlay bl legend">{[['High', '#2ecc71'], ['Medium', '#f1c40f'], ['Low', '#e67e22'], ['Excluded', '#8e44ad'], ['Top sites', '#00e5ff']].map(([k, c]) => <div className="item" key={k}><span className="sw" style={{ background: c }} />{k}</div>)}</div>
          </TwinMap>
          {res && res.sites.length > 0 && <Card title={`Top sites (${res.sites.length}) – shown in cyan on the map`} flush><Table rows={res.sites} rowKey={(s) => s.rank} cols={[
            { h: '', r: (s) => <input type="checkbox" checked={pick.includes(s.rank)} onChange={() => setPick(pick.includes(s.rank) ? pick.filter((x) => x !== s.rank) : [...pick, s.rank])} /> },
            { h: '#', k: 'rank' }, { h: 'Score', r: (s) => <b>{s.score}</b> }, { h: 'Area', r: (s) => `${s.area_m2} m²` },
            { h: 'Breakdown', r: (s) => <span style={{ fontSize: 11 }}>{Object.entries(s.breakdown).map(([k, v]) => `${k} ${v}`).join(' · ')}</span> },
            { h: 'Road', r: (s) => `${s.dist_road_m} m` }, { h: 'Ghat (walk)', r: (s) => `${s.walk_to_ghat_m} m` }, { h: 'Hospital', r: (s) => `${s.hospital_walk_min} min` }]} /></Card>}
        </div>
      </div>
    </div>
  )
}
