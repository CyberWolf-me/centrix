// A well-known company's logo beside its name (Yandex Go, Korzinka, Netflix, a bank), as a
// rounded tile. A name we do not know, or a logo that fails to load, shows the fallback.

import { useState, type ReactNode } from 'react'
import { brandLogo, brandOf } from '@/lib/brands'
import { cn } from '@/lib/utils'

export function MerchantLogo({
  name,
  size = 40,
  fallback = null,
  letter,
  className,
}: {
  name: string | null | undefined
  size?: number
  fallback?: ReactNode
  /** With no logo, show the name's first letter on a quiet tile (keeps a list's rows aligned). */
  letter?: boolean
  className?: string
}) {
  const brand = brandOf(name)
  const [broken, setBroken] = useState<string | null>(null)
  if (!brand || broken === brand) {
    if (!letter) return <>{fallback}</>
    const first = (name ?? '').replace(/[^\p{L}\d]/gu, '').charAt(0).toUpperCase()
    return (
      <span
        aria-hidden="true"
        className={cn('grid shrink-0 place-items-center rounded-[30%] bg-cloud font-semibold text-quiet ring-1 ring-line ring-inset', className)}
        style={{ width: size, height: size, fontSize: size * 0.46 }}
      >
        {first || '·'}
      </span>
    )
  }
  return (
    <img
      src={brandLogo(brand)}
      alt=""
      width={size}
      height={size}
      loading="lazy"
      decoding="async"
      onError={() => setBroken(brand)}
      className={cn('shrink-0 rounded-[30%] bg-white object-cover outline outline-1 -outline-offset-1 outline-ink/10', className)}
      style={{ width: size, height: size }}
    />
  )
}

/** A tile (an action's icon) with the logo of the company it concerns pinned to its corner. */
export function WithLogo({ name, size = 20, children }: { name: string | null | undefined; size?: number; children: ReactNode }) {
  return (
    <span className="relative inline-grid shrink-0">
      {children}
      <MerchantLogo name={name} size={size} className="absolute -right-1.5 -bottom-1.5 ring-2 ring-white" />
    </span>
  )
}
