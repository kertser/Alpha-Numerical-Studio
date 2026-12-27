// Text editing only. All quantity evaluation belongs to the engineering service.
export const literal = /^[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i
export const simple = /^\s*(?:[a-zA-Z]\w*|[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?(?:\s*\[[^\]]+\])?)\s*$/i

export function completion(value: string, start: number, end: number, name: string, whole = false) {
  if (whole && simple.test(value)) {
    start = 0
    end = value.length
  } else if (start === end) {
    const before = value.slice(0, start)
    const after = value.slice(start)
    const word = before.match(/\b[A-Za-z_]\w*$/)?.[0]
    if (word || /^[A-Za-z_]/.test(after)) {
      start -= word?.length || 0
      end += after.match(/^\w*/)?.[0].length || 0
    } else {
      // Replace the literal under the caret, including any attached unit.
      for (const match of value.matchAll(/\b(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?(?:\s*\[[^\]]+\])?/gi)) {
        const right = match.index + match[0].length
        if (match.index <= start && end <= right) {
          start = match.index
          end = right
          break
        }
      }
    }
  }
  const fn = name.endsWith('()')
  const reuse = fn && value[end] === '('
  const insert = reuse ? name.slice(0, -2) : name
  return {
    value: value.slice(0, start) + insert + value.slice(end),
    caret: start + insert.length + (reuse ? 1 : fn ? -1 : 0),
  }
}
