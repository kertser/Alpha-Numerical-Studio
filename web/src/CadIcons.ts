import { createLucideIcon } from 'lucide-react'

// Original paths on the same 24-unit grid as adjacent Studio commands.
function glyph(name: string, ...paths: string[]) {
  return createLucideIcon(
    name,
    paths.map((d, i) => ['path', { d, key: String(i) }]),
  )
}
export const cadIcons = {
  sphere: glyph(
    'Sphere',
    'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0',
    'M12 2c6 4 6 16 0 20M2 12c4 5 16 5 20 0',
  ),
  workplane: glyph('WorkPlane', 'm2 13 8-8 12 5-8 8z', 'm5 10 12 5M8 15l8-8'),
  union: glyph('Union', 'M12 6a7 7 0 1 0 0 12 7 7 0 1 0 0-12Z', 'M9 12h6m-3-3v6'),
  difference: glyph('Difference', 'M12 6a7 7 0 1 0 0 12 7 7 0 0 1 0-12Z', 'M14 12h8'),
  intersection: glyph(
    'Intersection',
    'M12 6a7 7 0 1 0 0 12 7 7 0 1 0 0-12Z',
    'M12 6q-7 6 0 12 7-6 0-12Z',
    'M10 11h4m-4 3h4',
  ),
  finalize: glyph('Finalize', 'm3 7 9-5 9 5-9 5zM3 7v10l9 5V12m9-5v5', 'm15 18 2 2 5-6'),
  extrude: glyph('Extrude', 'm3 14 9-4 9 4-9 4zM3 14v4l9 4 9-4v-4m-9 4v4', 'M12 12V2m-4 4 4-4 4 4'),
  revolve: glyph('Revolve', 'M12 2v20M9 5H4v10h5', 'M16 7c9 2 7 9 0 10m3-4-3 4 4 2'),
  fillet3d: glyph('Fillet', 'M4 21V12a9 9 0 0 1 9-9h8', 'M9 21v-8a5 5 0 0 1 5-5h7'),
  chamfer3d: glyph('Chamfer', 'M4 21V11l8-8h9', 'M9 21v-8l5-5h7M4 11l5 2m3-10 2 5'),
}
