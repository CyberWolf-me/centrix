// What every map shares: MapLibre set up once,
// circles in metres, and the reduced-motion check. Loaded only with a map.

import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url'
import { addProtocol, setWorkerUrl } from 'maplibre-gl'
import { Protocol } from 'pmtiles'
import type { LatLon } from '@/lib/api'

let protocolReady = false
export function setUpMaps(): void {
  if (protocolReady) return
  setWorkerUrl(workerUrl)
  addProtocol('pmtiles', new Protocol().tile)
  protocolReady = true
}

export function reducedMotion(): boolean {
  return window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false
}

export type Ring = [number, number][]

/** Points `radius` metres from the centre, as [lon, lat], first point repeated at the end. */
export function ringPoints(center: LatLon, radius: number, steps = 96): Ring {
  const R = 6_371_008.8
  const lat = (center.lat * Math.PI) / 180
  const lon = (center.lon * Math.PI) / 180
  const d = radius / R
  const ring: Ring = []
  for (let i = 0; i <= steps; i++) {
    const bearing = (i / steps) * 2 * Math.PI
    const lat2 = Math.asin(Math.sin(lat) * Math.cos(d) + Math.cos(lat) * Math.sin(d) * Math.cos(bearing))
    const lon2 =
      lon + Math.atan2(Math.sin(bearing) * Math.sin(d) * Math.cos(lat), Math.cos(d) - Math.sin(lat) * Math.sin(lat2))
    ring.push([(lon2 * 180) / Math.PI, (lat2 * 180) / Math.PI])
  }
  return ring
}

export function circle(center: LatLon, radius: number, steps = 96) {
  return {
    type: 'Feature' as const,
    properties: {},
    geometry: { type: 'Polygon' as const, coordinates: [ringPoints(center, radius, steps)] },
  }
}

/** The box around a circle: west-south and east-north corners, for fitting the camera. */
export function ringBox(center: LatLon, radius: number): [[number, number], [number, number]] {
  const ring = ringPoints(center, radius, 16)
  const lons = ring.map((c) => c[0])
  const lats = ring.map((c) => c[1])
  return [
    [Math.min(...lons), Math.min(...lats)],
    [Math.max(...lons), Math.max(...lats)],
  ]
}

export const EMPTY = { type: 'FeatureCollection' as const, features: [] }
