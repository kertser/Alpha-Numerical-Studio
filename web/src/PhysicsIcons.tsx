import type { LucideIcon, LucideProps } from 'lucide-react'
import { forwardRef } from 'react'

function symbol(path: string): LucideIcon {
  return forwardRef<SVGSVGElement, LucideProps>(({ size = 20, strokeWidth = 1.8, ...props }, ref) => (
    <svg
      ref={ref}
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={strokeWidth}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      {...props}
    >
      <path d={path} />
    </svg>
  ))
}

export const physicsIcons = {
  'physics.es': symbol('M3 3v18M21 3v18M6 8h11l-3-3m3 3-3 3M6 16h11l-3-3m3 3-3 3'),
  'physics.ec': symbol('M3 6h18M3 18h18M5 12h13m-4-4 4 4-4 4'),
  'physics.mf': symbol('M2 17h3c-4-10 6-14 7-5 .4 4-2 6-3 4-3-7 6-13 8-6 2 5-1 9-3 6-4-5 5-11 7-3l1 4'),
  'physics.spf': symbol('M2 7q5-4 10 0t10 0M2 12q5-4 10 0t10 0M2 17q5-4 10 0t10 0'),
  'physics.optics': symbol('M2 13h20M3 3l9 10 9-10M10 7v4H6m11-8h4v4M12 13v8'),
  'physics.acpr': symbol('M3 11v2m4-6q5 5 0 10m5-13q8 8 0 16m5-18q10 10 0 20'),
  'physics.tds': symbol(
    'M4 7h.1M4 12h.1M4 17h.1M8 9h.1M8 15h.1M12 5h.1M12 12h.1M12 19h.1M17 7h.1M20 14h.1M21 20h.1',
  ),
}
