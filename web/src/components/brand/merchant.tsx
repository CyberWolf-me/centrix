// A well-known company's logo beside its name (Yandex Go, Korzinka, Netflix, a bank), as a
// rounded tile. A name we do not know, or a logo that fails to load, shows the fallback.

import { useState, type ReactNode } from 'react'
import { brandLogo, brandOf } from '@/lib/brands'
import { cn } from '@/lib/utils'

export function MerchantLogo({ name, size = 40, fallback = null, className }: { name: string | null | undefined; size?: number; fallback?: ReactNode; className?: string }) {
  const brand = brandOf(name)
  const [broken, setBroken] = useState<string | null>(null)
  if (!brand || broken === brand) return <>{fallback}</>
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
