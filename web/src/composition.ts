import type { CadNode } from '../../experiments/p2/contracts'

// A single expandable occurrence per definition bounds the layout by nodes + links,
// even for a deep DAG of retained operands. Additional uses are direct references.
export function composition(nodes: CadNode[]) {
  const location = new Map(nodes.map((n, i) => [n.node, i]))
  const parent = new Map(nodes.map((n) => [n.node, n.parent]))
  const refs = new Map<string, CadNode[]>()
  const roles = new Map<string, string>()
  for (const [index, consumer] of nodes.entries()) {
    for (const [field, ids] of Object.entries(consumer.operands)) {
      for (const id of ids) {
        const at = location.get(id)
        if (at === undefined || at >= index || nodes[at].parent !== consumer.parent) continue
        const role =
          field === 'tools'
            ? 'Tool'
            : consumer.kind === 'geom.difference'
              ? 'Base'
              : ['geom.extrude', 'geom.revolve'].includes(consumer.kind)
                ? 'Profile'
                : 'Input'
        roles.set(consumer.node + id, role)
        if (parent.get(id) === consumer.parent) parent.set(id, consumer.node)
        else refs.set(consumer.node, [...(refs.get(consumer.node) || []), nodes[at]])
      }
    }
  }
  return { parent, refs, roles }
}
