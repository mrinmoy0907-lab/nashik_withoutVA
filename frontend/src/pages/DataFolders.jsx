import React, { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, withToken } from '../api'
import { useAsync, useLive } from '../store'
import TwinMap, { boundsOf, getMapPrefs, setMapPrefs } from '../components/TwinMap'
import { refreshInbox } from '../components/inboxLayers'
import { Badge, Card, Empty, Kpi, PageHead, Table, useBusy } from '../components/ui'
import Icon from '../components/Icon'

const FOLDER_UI = {
  map_layers: ['Map layers', 'layers', 'KML · KMZ · Shapefile · GeoJSON · GeoPackage'],
  cameras: ['Camera lists', 'camera', 'Excel / CSV with name + latitude / longitude'],
  videos: ['Videos (not used)', 'play', 'kept, not read – no video analytics in this edition'],
  va_counts: ['VA counts (not used)', 'users', 'kept, not read – no video analytics in this edition'],
  tables: ['Other tables', 'data', 'Excel / CSV'],
  documents: ['Documents', 'doc', 'PDF · Word · images'],
}
const ST = { ready: ['Low', 'Ready'], check: ['Medium', 'Check'], error: ['Critical', 'Problem'], 'not used': ['Medium', 'Not used'] }
const KIND = { layer: 'Map layer', table: 'Table', video: 'Video', document: 'Document', other: 'Other' }
const size = (b) => (b > 1 << 30 ? `${(b / (1 << 30)).toFixed(1)} GB` : b > 1 << 20 ? `${(b / (1 << 20)).toFixed(1)} MB` : `${Math.max(1, Math.round(b / 1024))} KB`)
const n0 = (v) => Number(v || 0).toLocaleString('en-IN')
const useOnLayers = () => {
  const [on, setOn] = useState(() => getMapPrefs().inbox || [])
  useEffect(() => { const h = (e) => setOn(e.detail.inbox || []); window.addEventListener('kdt-mapprefs', h); return () => window.removeEventListener('kdt-mapprefs', h) }, [])
  const flip = (id, v) => { const s = new Set(getMapPrefs().inbox || []); (v ?? !s.has(id)) ? s.add(id) : s.delete(id); setMapPrefs({ inbox: [...s] }) }
  return [on, flip]
}

function FolderTree({ s }) {
  const sub = s.purposes.map((p) => p.id)
  return (
    <pre className="ib-tree">{`${s.root.replace(/[\\/]+$/, '').split(/[\\/]/).pop() || 'kumbh_data'}/
  map_layers/
${sub.map((p, i) => `    ${p}/${' '.repeat(Math.max(1, 16 - p.length))}${s.purposes[i].help}`).join('\n')}
  cameras/            camera lists (Excel / CSV) with latitude / longitude
  tables/             any other Excel / CSV
  documents/          PDF, Word, images`}</pre>
  )
}

export default function DataFolders() {
  const { toast } = useLive()
  const d = useAsync(() => api.get('/api/inbox'), [], 15000)
  const L = useAsync(() => api.get('/api/inbox/layers'), [d.data?.scanned_at])
  const [busy, run] = useBusy()
  const [folder, setFolder] = useState(null)
  const [q, setQ] = useState('')
  const [sel, setSel] = useState(null)
  const [on, flip] = useOnLayers()
  const s = d.data
  const metas = L.data?.layers || []
  const byId = useMemo(() => Object.fromEntries(metas.map((m) => [m.id, m])), [metas])

  const rescan = async () => {
    try {
      const r = await run(() => api.post('/api/inbox/scan'))
      d.setData(r); refreshInbox()
      toast(`Folders read: ${r.totals.files} files`, 'success')
    } catch (e) { toast(e.message, 'danger') }
  }
  useEffect(() => { if (s?.status === 'scanning') { const h = setTimeout(() => d.reload?.(), 3000); return () => clearTimeout(h) } return undefined }, [s?.status, s?.progress])

  if (!s) return <div className="page"><PageHead title="Data Folders" /></div>
  const items = s.items.filter((i) => (!folder || i.folder === folder) && (!q || i.path.toLowerCase().includes(q.toLowerCase())))
  const item = s.items.find((i) => i.id === sel)
  const lay = item?.layer ? byId[item.layer] : null
  const tableLayers = item?.table ? metas.filter((m) => m.path === item.path) : []
  const fit = lay?.bbox ? [[lay.bbox[0], lay.bbox[1]], [lay.bbox[2], lay.bbox[3]]] : tableLayers[0]?.bbox ? [[tableLayers[0].bbox[0], tableLayers[0].bbox[1]], [tableLayers[0].bbox[2], tableLayers[0].bbox[3]]] : null
  const pick = (i) => {
    setSel(i.id)
    if (i.layer) flip(i.layer, true)
    if (i.table) for (const m of metas.filter((m) => m.path === i.path)) flip(m.id, true)
  }
  const t = s.totals

  return (
    <div className="page">
      <PageHead title="Data Folders" desc="Put files in the folders on the server – the portal reads them by itself and uses them on every map and screen."
        actions={<button className="primary" disabled={busy || s.status === 'scanning'} onClick={rescan}
          data-explain="Reads all the data folders again. New or changed files are picked up; unchanged files are taken from the last read, so it is quick."
          data-explain-do="Reading the folders… new layers appear in every map's Layers menu">
          <Icon name="refresh" /> {s.status === 'scanning' ? 'Reading…' : 'Read folders again'}</button>} />

      <div className="ib-status">
        <span className={`ib-dot ${s.status}`} />
        {s.status === 'scanning' ? <span>Reading the folders… <span className="muted">{s.progress}</span></span>
          : s.status === 'error' ? <span style={{ color: 'var(--critical)' }}>{s.error}</span>
            : <span>Last read {s.scanned_at ? new Date(s.scanned_at).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' }) : '—'} · {n0(t.files)} files
              {s.auto_arranged && <span className="chip" style={{ marginLeft: 8 }} data-explain="The folder is used as the department keeps it. Every file was sorted by what it is: videos, camera lists, map layers (the use guessed from folder and file names), counts, tables and documents. Nothing is written into it.">sorted automatically</span>}</span>}
        <span className="muted" style={{ marginLeft: 'auto' }} data-explain="The folder on the server where the data is kept. Copy files into its sub-folders." data-explain-info="" data-explain-title="Data folder">
          <Icon name="data" size={14} /> <span className="mono">{s.root}</span></span>
      </div>

      <div className="kpis">
        <Kpi label="Map layers" value={n0(t.layers)} sub="in every map's Layers menu" x="Map layers read from map_layers, camera lists and tables. Switch them on in the Layers menu of any map." />
        <Kpi label="Cameras with location" value={n0(t.cameras)} sub="from the camera lists" x="Cameras found in the camera lists with a latitude / longitude." />
        <Kpi label="Need attention" value={n0(t.problems)} color={t.problems ? 'var(--high)' : undefined} sub={t.problems ? 'see the reason in the list' : 'all files read'} x="Files that could not be read or are in the wrong folder. The list says why and what to do." />
      </div>

      <div className="ib-folders">
        {s.folders.map((f) => {
          const [label, ico, types] = FOLDER_UI[f.id] || [f.id, 'data', '']
          return (
            <button key={f.id} className={`ib-folder ${folder === f.id ? 'on' : ''}`} onClick={() => setFolder(folder === f.id ? null : f.id)}
              data-explain={f.help} data-explain-title={`${f.id}/`} data-explain-quiet="">
              <span className="ib-fi"><Icon name={ico} /></span>
              <span className="ib-ft"><b>{label}</b>{!s.auto_arranged && <span className="mono">{f.id}/</span>}<span className="muted">{types}</span></span>
              <span className="ib-fn"><b>{f.files}</b>{f.problems > 0 && <Badge v="Medium">{f.problems} to check</Badge>}</span>
            </button>
          )
        })}
      </div>

      <div className="split-poc">
        <div className="col">
          <Card title={folder ? `${FOLDER_UI[folder]?.[0] || folder}` : 'All files'} flush
            right={<input placeholder="Find a file" value={q} onChange={(e) => setQ(e.target.value)} style={{ width: 180 }} data-explain="Type part of a file or folder name to filter the list." />}>
            {items.length === 0 ? <Empty>{s.items.length ? 'No file matches.' : 'The folders are empty. Copy files into them (see "How to add data") and click "Read folders again".'}</Empty>
              : <Table rows={items} rowKey={(r) => r.id} selected={sel} onRow={pick} maxHeight={520} cols={[
                { h: '', r: (r) => (r.layer ? <input type="checkbox" checked={on.includes(r.layer)} onClick={(e) => e.stopPropagation()} onChange={() => flip(r.layer)} aria-label="Show on map"
                  data-explain="Shows this layer on every map in the portal (Overview, Live Monitor, M0, M1, M2 …). Untick to hide it." /> : null) },
                { h: 'File', r: (r) => <><b style={{ wordBreak: 'break-word' }}>{r.file}</b><div className="muted" style={{ fontSize: 11 }}>{r.path.split('/').slice(0, -1).join(' / ')}</div>
                  {r.reason && <div style={{ fontSize: 12, color: r.status === 'ready' ? 'var(--muted)' : 'var(--high)' }}>{r.reason}</div>}
                  {r.used_in?.length > 0 && <div className="ib-used">In the twin: {r.used_in.join(' · ')}</div>}</> },
                { h: 'What', r: (r) => <span>{r.purpose_label || KIND[r.kind]}<div className="muted" style={{ fontSize: 11 }}>{
                  r.kind === 'layer' && r.n != null ? `${n0(r.n)} features` : r.kind === 'table' ? `${n0(r.n)} rows${r.points ? ` · ${n0(r.points)} on map` : ''}${r.cameras ? ` · ${r.cameras} cameras` : ''}`
                    : r.kind === 'video' ? (r.located ? r.camera || 'placed' : 'location not found') : size(r.size)}</div></span> },
                { h: 'Status', r: (r) => <Badge v={ST[r.status]?.[0] || 'Low'}>{ST[r.status]?.[1] || r.status}</Badge> },
              ]} />}
          </Card>
          <TwinUse twin={s.twin} />
          <Card title="How to add data">
            <div className="hint" style={{ marginBottom: 6 }}>Copy files into these folders on the server and click <b>Read folders again</b> – or just wait: the portal checks the folders every few seconds and updates every map by itself. Files are never changed.</div>
            {s.auto_arranged && <div className="hint" style={{ marginBottom: 6 }}>This data folder keeps the department's own layout – no need to rearrange it. Each file is sorted by type: Excel / CSV with camera names and coordinates (camera lists), SHP / KML / KMZ / GeoJSON (map layers, grouped by what their folder and file names say), other tables and documents. The list above shows how each file was understood.</div>}
            <FolderTree s={s} />
            <div className="hint">Any coordinate system is fine – the portal converts it. A shapefile needs its .dbf, .shx and .prj next to it.</div>
          </Card>
        </div>
        <div className="col">
          <TwinMap center={[73.7921, 20.0085]} zoom={13} fit={fit} style={{ minHeight: 460 }} />
          {item ? <ItemDetail item={item} lay={lay} tableLayers={tableLayers} on={on} flip={flip} /> :
            <Card title="Pick a file"><div className="muted">Click a file in the list to see it on the map and look at its contents. Ticked layers stay on in every map.</div></Card>}
        </div>
      </div>
    </div>
  )
}

const ROLE = { op: 'Outer Parking', ip: 'Inner Parking', shuttle_main: 'Shuttle route', shuttle_alt: 'Alternate shuttle route', nh_approach: 'NH approach',
  walk_in: 'Walking route in', walk_out: 'Walking route out', fob: 'FOB', bridge_in: 'River crossing (in)', bridge_out: 'River crossing (out)' }

/** What the twin took from the map-layer folders: corridor (M0 / M1 / M2), zone outlines, parking, draft zones. */
function TwinUse({ twin }) {
  const nav = useNavigate()
  if (!twin) return null
  const rows = [
    ...twin.corridor.map((r) => ({ k: 'c' + r.role, what: `M0 corridor – ${ROLE[r.role] || 'Junction ' + r.role.toUpperCase()}`, name: r.feature, file: r.file })),
    ...twin.zones.map((r) => ({ k: 'z' + r.id, what: 'Zone outline replaced', name: r.name, file: r.file })),
    ...twin.parking.map((r) => ({ k: 'p' + r.id, what: 'Parking lot outline', name: r.name, file: r.file })),
    ...twin.drafts.map((r) => ({ k: 'd' + r.id, what: r.status === 'Draft' || r.status === 'Review' ? 'New zone – waiting for confirmation' : 'New zone', name: r.name, file: r.file, draft: true })),
  ]
  return <Card title="Used in the twin" right={twin.drafts.length > 0 && <button className="sm" onClick={() => nav('/planning/zones')} data-explain="Opens Zone Management, where the zone in-charge confirms new zones from the data folders.">Confirm new zones</button>}>
    <div className="hint" style={{ marginBottom: 6 }}>Map layers are matched to the twin by the name of each shape (e.g. “Outer Parking”, “MSRTC shuttle route”, “Holding Area S1”). A matched shape replaces the twin's outline everywhere – M0, M1, M2, capacity and cameras. Remove the file and the original comes back.</div>
    {rows.length ? <Table rows={rows} rowKey={(r) => r.k} cols={[{ h: 'Used for', r: (r) => <b>{r.what}</b> }, { h: 'Shape', r: (r) => r.name }, { h: 'File', r: (r) => <span className="muted" style={{ fontSize: 11, wordBreak: 'break-word' }}>{r.file}</span> }]} />
      : <div className="muted">No shape in the map layers is named like a twin zone, parking lot or corridor element yet – they are shown on the maps only.</div>}
    {twin.skipped?.length > 0 && <div style={{ marginTop: 8, fontSize: 12 }}>{twin.skipped.map((r, i) => <div key={i} style={{ color: 'var(--high)' }}>{r.feature}: {r.why}</div>)}</div>}
    {twin.at && <div className="muted" style={{ fontSize: 11, marginTop: 6 }}>Last applied at twin time {new Date(twin.at).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })}</div>}
  </Card>
}

function ItemDetail({ item, lay, tableLayers, on, flip }) {
  if (item.kind === 'layer' && lay) return <LayerDetail lay={lay} on={on} flip={flip} />
  if (item.kind === 'table' && item.table) return <TableDetail item={item} layers={tableLayers} on={on} flip={flip} />
  return (
    <Card title={item.file}>
      {item.reason && <div style={{ color: item.status === 'ready' ? undefined : 'var(--high)' }}>{item.reason}</div>}
      <div className="muted" style={{ fontSize: 12 }}>{size(item.size)} · changed {item.modified ? new Date(item.modified).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' }) : '—'}</div>
      <a className="btn sm" style={{ marginTop: 8, display: 'inline-flex' }} href={withToken(`/api/inbox/files/${item.id}`)} target="_blank" rel="noreferrer" data-explain="Downloads the original file.">
        <Icon name="download" /> Download</a>
    </Card>
  )
}

function LayerDetail({ lay, on, flip }) {
  const fc = useAsync(() => api.get(`/api/inbox/layers/${lay.id}`), [lay.id])
  const feats = fc.data?.features || []
  const cols = lay.columns.filter((c) => c !== 'description').slice(0, 5)
  return (
    <Card title={lay.name} flush right={<label className="row" style={{ gap: 6, fontSize: 12 }}><input type="checkbox" checked={on.includes(lay.id)} onChange={() => flip(lay.id)} />on every map</label>}>
      <div className="row" style={{ gap: 6, flexWrap: 'wrap', padding: '8px 12px' }}>
        <span className="chip"><span className="dot" style={{ background: lay.color }} />{lay.purpose_label}</span>
        <span className="chip"><b>{n0(lay.n)}</b> {lay.geom === 'point' ? 'points' : lay.geom === 'line' ? 'lines' : lay.geom === 'polygon' ? 'areas' : 'features'}</span>
        {lay.dataset && <span className="chip" data-explain="This layer now replaces the placeholder data for this item in Data Sources." data-explain-info="">Used for {lay.dataset}</span>}
        {lay.note && <span className="chip">{lay.note}</span>}
        {lay.big && <span className="chip">large layer – maps load the part in view</span>}
      </div>
      <Table rows={feats.slice(0, 300)} rowKey={(r) => r.properties._i} maxHeight={300} empty="Loading…" cols={[
        { h: 'Name', r: (r) => <b>{r.properties.name || `#${r.properties._i + 1}`}</b> },
        ...cols.filter((c) => c !== 'name').map((c) => ({ h: c, r: (r) => <span style={{ fontSize: 12 }}>{String(r.properties[c] ?? '')}</span> }))]} />
      {feats.length > 300 && <div className="hint" style={{ padding: '4px 12px' }}>First 300 of {n0(feats.length)} shown.</div>}
    </Card>
  )
}

function TableDetail({ item, layers, on, flip }) {
  const [sheet, setSheet] = useState(null)
  const [q, setQ] = useState('')
  const t = useAsync(() => api.get(`/api/inbox/tables/${item.table}?limit=300${sheet ? `&sheet=${encodeURIComponent(sheet)}` : ''}${q ? `&q=${encodeURIComponent(q)}` : ''}`), [item.table, sheet, q])
  const x = t.data
  const sheets = x?.meta?.sheets || []
  const cur = sheets.find((s) => s.sheet === (x?.sheet || sheet))
  return (
    <Card title={item.file} flush right={<input placeholder="Search rows" value={q} onChange={(e) => setQ(e.target.value)} style={{ width: 150 }} />}>
      <div className="row" style={{ gap: 6, flexWrap: 'wrap', padding: '8px 12px' }}>
        {sheets.length > 1 && <span className="seg">{sheets.map((s) => <button key={s.sheet} className={(x?.sheet || sheet) === s.sheet ? 'on' : ''} onClick={() => setSheet(s.sheet)}>{s.sheet}</button>)}</span>}
        {cur && <span className="chip">{n0(cur.n)} rows</span>}
        {cur?.coord_cols ? <span className="chip" data-explain-info="" data-explain="The columns the portal found the location in.">location from <b>{cur.coord_cols}</b></span> : <span className="chip">no location columns</span>}
        {layers.map((m) => <label key={m.id} className="row chip" style={{ gap: 4 }}><input type="checkbox" checked={on.includes(m.id)} onChange={() => flip(m.id)} />on every map</label>)}
      </div>
      <Table rows={x?.rows || []} rowKey={(r, i) => i} maxHeight={340} empty={t.data ? 'No rows' : 'Loading…'}
        cols={(x?.columns || []).slice(0, 8).map((c) => ({ h: c, r: (r) => <span style={{ fontSize: 12 }}>{String(r[c] ?? '')}</span> }))} />
      {x && x.total > (x.rows || []).length && <div className="hint" style={{ padding: '4px 12px' }}>First {x.rows.length} of {n0(x.total)} rows shown – search to find others.</div>}
    </Card>
  )
}
