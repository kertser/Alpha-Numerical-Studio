import { useEffect, useState } from 'react'
import type { Client, Row } from './api'
import type { Job } from './Science'
import { readScene, type Layer, type Manifest } from './scene'
import { compatibleQuality, isQuality, type MeshComparisonReference } from './meshQuality'

type Reference = { key: string; loaded?: Manifest; error?: string }

// The comparison reuses the same validated scene pipeline. Keep only the small manifest.
export function useMeshReference(client: Client, rows: Row[] | undefined, layer: Layer, current?: Manifest,
  pinned?: MeshComparisonReference) {
  const [selection, select] = useState<string>()
  const id = selection ?? pinned?.run ?? ''
  const [reference, set] = useState<Reference>()
  const choices = rows?.filter(r => r.op === 'mesh' && r.status === 'completed' && r.run !== layer.run &&
      !!r.foam === !!layer.nativeMesh)
    .map(({ run, rev }) => ({ run, rev })) ?? []
  if (pinned && pinned.run !== layer.run && !choices.some(item => item.run === pinned.run))
    choices.push({ run: pinned.run, rev: pinned.revision })
  const target = choices.find(r => r.run === id)
  const { metric, project, cut } = layer
  const pinnedArtifact = pinned?.run === id ? pinned.artifact : undefined
  const pinnedRevision = pinned?.run === id ? pinned.revision : undefined
  const key = target && isQuality(metric) ? JSON.stringify([project, target.run, target.rev, metric, cut, pinnedArtifact]) : ''
  const rev = target?.rev
  useEffect(() => {
    if (!key || rev === undefined || !metric) return
    const abort = new AbortController()
    const { signal } = abort
    async function load(revision: number) {
      const job = await client.query<Job>({ op: 'run', run: id }, signal)
      const artifact = job.result?.artifact
      if (!artifact || job.intent.op !== 'mesh' || job.status !== 'completed' || job.revision !== revision ||
          job.run !== id || pinnedArtifact && (artifact !== pinnedArtifact || revision !== pinnedRevision))
        throw Error('Mesh unavailable')
      const request: Layer = { project, revision, run: id, artifact, source: null, metric, cut }
      const { m } = await readScene(await client.scene(request, signal), request)
      if (!signal.aborted) set({ key, loaded: m })
    }
    load(rev).catch(() => {
      if (!signal.aborted) set({ key, error: 'Cannot display this mesh with the selected measure or section.' })
    })
    return () => abort.abort()
  }, [key, rev, client, project, id, metric, cut, pinnedArtifact, pinnedRevision])
  const active = key && reference?.key === key ? reference : undefined
  const valid = active?.loaded && current && compatibleQuality(active.loaded, current)
  return {
    choices, select, id: target?.run ?? '', pending: !!key && !active,
    error: active?.error ?? (valid === false ? 'Choose the same geometry, coordinate system, element type and section.' : ''),
    baseline: valid ? active?.loaded : undefined,
  }
}
