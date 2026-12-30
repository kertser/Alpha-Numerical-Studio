import { useMemo, useState } from 'react'
import type { AnalysisRun } from '../../experiments/p2/contracts'
import { download } from './api'
import { FacePicker } from './FacePicker'
import type { FaceMesh, Pose } from './faceMap'
import { describe, reading } from './ScientificChart'

type Film = {
  mesh: FaceMesh
  indices: number[]
  boundaries: number[]
  area_m2: number[]
  mean: number[]
  standard_error: number[]
}

export type FilmView = { pose?: Pose; error?: boolean; face?: number }

export function restoreFilm(value?: FilmView): FilmView | undefined {
  if (!value) return
  const p = value.pose
  return { pose: p && Number.isFinite(p.azimuth) && Number.isFinite(p.elevation) &&
    Math.abs(p.elevation) <= Math.PI / 2 ? { azimuth: p.azimuth, elevation: p.elevation } : undefined,
    error: value.error === true, face: Number.isSafeInteger(value.face) ? value.face : undefined }
}

export type SurfaceAmount = {
  duration_s: number
  area_m2: number
  count: number
  rows: { boundary: number; area_m2: number; mean_mol_m2: number; total_mol: number; se_mol: number }[]
  preview: Film | null
}

const none: number[] = []
export function ChemicalSurface({ data, source, yieldHash, shareHash, view, remember }: {
  view?: FilmView; remember: (value: FilmView) => void
  data: SurfaceAmount; source: AnalysisRun; yieldHash: string; shareHash: string
}) {
  const film = data.preview
  const picked = view?.face && view.face > 0 && view.face <= data.count ? view.face : 1
  const [hover, inspect] = useState<number>()
  const error = !!view?.error
  const i = (hover ?? picked) - 1
  const density = useMemo(() => film ? {
    label: error ? 'Surface amount standard error' : 'Surface amount density',
    values: error ? film.standard_error : film.mean, unit: 'mol/m²',
  } : undefined, [film, error])
  function csv(field: Film) {
    const header = 'run,revision,artifact,duration_s,yield_sha256,share_sha256,face_index,boundary,area_m2,mean_mol_m2,se_mol_m2,' +
      'x1_m,y1_m,z1_m,x2_m,y2_m,z2_m,x3_m,y3_m,z3_m'
    const rows = field.mesh.faces.map(([id, ...points], j) =>
      [source.run, source.revision, source.artifact, data.duration_s, yieldHash, shareHash, field.indices[id-1],
        field.boundaries[j], field.area_m2[j], field.mean[j], field.standard_error[j],
        ...points.flatMap(index => field.mesh.points[index])].join(','))
    download(new Blob([header, '\r\n', rows.join('\r\n')], {type:'text/csv'}), source.run + '-surface-amount.csv')
  }
  return <section aria-label="Surface totals">
    <h3>{data.count.toLocaleString()} triangles · {reading(data.area_m2, 'm²')}</h3>
    {film ? <>
      <div className="engineering-actions">
        <select aria-label="Surface quantity" value={error ? 'error' : 'mean'} onChange={e => remember({ ...view, error: e.target.value === 'error' })}>
          <option value="mean">Amount per area</option>
          <option value="error">Optical standard error</option>
        </select>
        <button onClick={() => csv(film)}>Export triangles CSV</button>
      </div>
      <FacePicker mesh={film.mesh} density={density} selected={none} highlight={inspect}
        initial={view?.pose} remember={pose => remember({ ...view, pose })}
        toggle={face => remember({ ...view, face })} />
      <p>Face {film.indices[i]} · Boundary {film.boundaries[i]} · {reading(film.mean[i], 'mol/m²')} ·
        {' '}SE {reading(film.standard_error[i], 'mol/m²')}</p>
    </> : <p>All triangles contribute to the totals. Select up to 24,000 triangles to inspect or export the map.</p>}
    <div className="analysis-table">
      <table><thead><tr><th>Boundary</th><th>Area (m²)</th><th>Mean (mol/m²)</th><th>Total (mol)</th><th>SE (mol)</th></tr></thead>
        <tbody>{data.rows.map(row => <tr key={row.boundary} aria-current={film?.boundaries[i] === row.boundary}>
          <th scope="row">{row.boundary}</th>
          {[row.area_m2,row.mean_mol_m2,row.total_mol,row.se_mol].map((v,j) => <td key={j}>{describe(v)}</td>)}
        </tr>)}</tbody></table>
    </div>
  </section>
}
