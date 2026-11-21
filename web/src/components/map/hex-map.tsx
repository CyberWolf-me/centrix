// The hexagon map (hexagon style, Centrix palette). Loaded on its own: MapLibre is large, so import
// `HexMap` from '@/components/map' (a lazy wrapper), not this file. See index.ts for the props.
//
// Layers, bottom to top: the calm basemap, residents per hexagon (sequential brand), the walking
// rings (5 and 10 minutes), the analysis circle, shops that bring customers (small teal dots),
// anchors (ink letter badges), competitors (loss-red shapes, one per category) and the owner's
// spot (an ink pin with a pulsing brand ring).

import 'maplibre-gl/dist/maplibre-gl.css'
import {
  AttributionControl,
  type GeoJSONSource,
  Map as MapLibre,
  type MapLayerMouseEvent,
  Marker,
  NavigationControl,
  Popup,
} from 'maplibre-gl'
import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import type { LatLon } from '@/lib/api'
import { number } from '@/lib/format'
import { cn } from '@/lib/utils'
import { circle, EMPTY, reducedMotion, ringBox, ringPoints, setUpMaps } from './core'
import { HexMapLegend } from './legend'
import { anchorImage, BRAND_INK, HEX_RAMP, INK, rivalImage, SHAPES, TEAL, VIOLET } from './shapes'
import { mapStyle } from './style'
import { ALL_LAYERS, type HexMapProps, type MapLayer } from './types'

const METRES_PER_DEGREE = (Math.PI * 6_371_008.8) / 180
const RIVAL_LAYERS = ['rivals', 'rivals-focus']
const POPUP_LAYERS = ['rivals', 'anchors', 'helpers', 'hexes']
const HEX_OPACITY = 0.55

type Feature = {
  type: 'Feature'
  id: number
  properties: Record<string, string | number | boolean | null>
  geometry: { type: 'Point'; coordinates: [number, number] } | { type: 'Polygon'; coordinates: [number, number][][] }
}

function collection(features: Feature[]) {
  return { type: 'FeatureCollection' as const, features }
}

function hexFeatures(hexes: NonNullable<HexMapProps['site']>['hexes'], centre: [number, number] | null): Feature[] {
  if (!hexes?.cells.length) return []
  const size = hexes.size_m
  const cos0 = Math.cos((hexes.origin[0] * Math.PI) / 180)
  const max = Math.max(1, hexes.max)
  const corners = Array.from({ length: 7 }, (_, k) => {
    const angle = ((k % 6) * Math.PI) / 3
    return [(size * Math.cos(angle)) / (METRES_PER_DEGREE * cos0), (size * Math.sin(angle)) / METRES_PER_DEGREE]
  })
  const [clat, clon] = centre ?? hexes.cells.reduce(([a, b], [x, y]) => [a + x / hexes.cells.length, b + y / hexes.cells.length], [0, 0])
  const reach = hexes.radius_m
  return hexes.cells.map(([lat, lon, people], index) => {
    // The field fades out towards its edge, so it reads as a glow around the spot, not a carpet.
    const d = Math.hypot((lat - clat) * METRES_PER_DEGREE, (lon - clon) * METRES_PER_DEGREE * cos0) / reach
    return {
    type: 'Feature',
    id: index,
    properties: { t: people > 0 ? Math.max(0.06, Math.min(1, Math.pow(people / max, 0.8))) : 0, people, fade: d < 0.55 ? 1 : Math.max(0.12, 1 - (d - 0.55) / 0.5) },
    geometry: { type: 'Polygon', coordinates: [corners.map(([dx, dy]) => [lon + dx, lat + dy] as [number, number])] },
  } as Feature
  })
}

function pointFeatures<T extends { lat: number; lon: number }>(items: T[], props: (item: T) => Feature['properties']): Feature[] {
  return items.map((item, index) => ({
    type: 'Feature',
    id: index,
    properties: props(item),
    geometry: { type: 'Point', coordinates: [item.lon, item.lat] },
  }))
}

/** The rings' labels: a point on each ring, at its top. */
function ringLabels(center: LatLon, rings: { metres: number; label: string }[]): Feature[] {
  return rings.map((ring, index) => {
    const top = ringPoints(center, ring.metres, 4)[1] // the first quarter: north
    return {
      type: 'Feature',
      id: index,
      properties: { label: ring.label },
      geometry: { type: 'Point', coordinates: top },
    }
  })
}

function makePin(): HTMLDivElement {
  const element = document.createElement('div')
  element.className = 'hexmap-pin'
  element.innerHTML =
    '<span class="hexmap-pin-pulse"></span><span class="hexmap-pin-pulse hexmap-pin-pulse-late"></span>' +
    '<svg class="hexmap-pin-body" width="30" height="40" viewBox="0 0 30 40" aria-hidden="true">' +
    `<path d="M15 39c0 0 13-13.4 13-23.6C28 7.9 22.2 2 15 2S2 7.9 2 15.4C2 25.6 15 39 15 39z" fill="${INK}" stroke="#fff" stroke-width="2.4"/>` +
    '<circle cx="15" cy="15.2" r="5.2" fill="#4f8fff" stroke="#fff" stroke-width="1.6"/></svg>'
  return element
}

/** A suggested spot: a violet pin with a white ring and its number. A button, so it can be tabbed to. */
function makeSuggestion(n: number, label: string): HTMLButtonElement {
  const element = document.createElement('button')
  element.type = 'button'
  // MapLibre places the marker with `transform`; scaling the marker itself would scale that
  // offset too and slide the pin away from under the pointer. Only the drawing inside grows.
  element.className =
    'group block cursor-pointer rounded-full p-0 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet'
  element.setAttribute('aria-label', label)
  element.dataset.suggestion = String(n)
  element.innerHTML =
    '<svg width="30" height="38" viewBox="0 0 30 38" aria-hidden="true" class="block origin-bottom transition-[scale] duration-200 group-hover:scale-110 group-data-[active=true]:scale-115" style="filter: drop-shadow(0 2px 3px rgba(13,27,42,0.3))">' +
    `<path d="M15 37c0 0 12.6-12.4 12.6-22C27.6 8 22 2.4 15 2.4S2.4 8 2.4 15c0 9.6 12.6 22 12.6 22z" fill="${VIOLET}" stroke="#fff" stroke-width="2.6"/>` +
    `<text x="15" y="15.4" text-anchor="middle" dominant-baseline="central" fill="#fff" font-size="13" font-weight="700" font-family="'Golos Text Variable', 'Segoe UI', system-ui, sans-serif">${n}</text></svg>`
  return element
}

function makeFocus(): HTMLDivElement {
  const element = document.createElement('div')
  element.className = 'hexmap-focus'
  element.innerHTML = '<span></span><span></span>'
  return element
}

export default function HexMap(props: HexMapProps) {
  const { t } = useTranslation()
  const box = useRef<HTMLDivElement>(null)
  const map = useRef<MapLibre | null>(null)
  const pin = useRef<Marker | null>(null)
  const focus = useRef<Marker | null>(null)
  const suggested = useRef<Marker[]>([])
  // When a suggested pin was last pressed: the map's own click right after it is not a new pin.
  const pinPressed = useRef(0)
  const flown = useRef(false)
  const [ready, setReady] = useState(false)
  const [failed, setFailed] = useState(false)
  const live = useRef(props)
  useLayoutEffect(() => {
    live.current = props
  })

  const interactive = props.interactive ?? true
  const shown = new Set<MapLayer>(props.layers ?? ALL_LAYERS)

  // Create the map once; remount (key) to change the language.
  useEffect(() => {
    if (!box.current) return
    setUpMaps()
    const first = live.current
    const tr = (key: string) => String(t(key))
    const centre = first.point ?? first.start ?? null
    const still = reducedMotion()
    let instance: MapLibre
    try {
      instance = new MapLibre({
        container: box.current,
        style: mapStyle(first.lang),
        center: centre ? [centre.lon, centre.lat] : [69.2401, 41.2995],
        zoom: first.intro && !still ? 11.2 : 15,
        minZoom: 9,
        maxZoom: 18,
        interactive: first.interactive ?? true,
        attributionControl: false,
        dragRotate: false,
        pitchWithRotate: false,
        touchPitch: false,
        cooperativeGestures: (first.interactive ?? true) && (first.cooperative ?? true),
        fadeDuration: still ? 0 : 250,
        locale: {
          'NavigationControl.ZoomIn': tr('map.zoomIn'),
          'NavigationControl.ZoomOut': tr('map.zoomOut'),
          'CooperativeGesturesHandler.WindowsHelpText': tr('map.gestureDesktop'),
          'CooperativeGesturesHandler.MacHelpText': tr('map.gestureMac'),
          'CooperativeGesturesHandler.MobileHelpText': tr('map.gesturePhone'),
        },
      })
    } catch {
      setFailed(true)
      first.onFail?.() // no WebGL: the facts beside the map still say everything
      return
    }
    map.current = instance
    let started = false
    instance.getCanvas().setAttribute('aria-hidden', 'true')
    instance.addControl(new AttributionControl({ compact: true }), 'bottom-right')
    if (first.interactive ?? true) {
      instance.touchZoomRotate.disableRotation()
      if (first.controls ?? true) instance.addControl(new NavigationControl({ showCompass: false }), 'top-right')
    }

    const report = () => {
      live.current.onProject?.((p: LatLon) => {
        const at = instance.project([p.lon, p.lat])
        return { x: at.x, y: at.y }
      })
    }

    const popup = new Popup({ closeButton: false, closeOnClick: false, offset: 12, className: 'hexmap-popup' })
    const showPopup = (event: MapLayerMouseEvent) => {
      const feature = event.features?.[0]
      if (!feature) return
      const p = feature.properties as Record<string, string | number | boolean>
      const html = document.createElement('div')
      const name = document.createElement('p')
      name.className = 'hexmap-popup-name'
      const meta = document.createElement('p')
      meta.className = 'hexmap-popup-meta'
      const say = (key: string, params: Record<string, unknown>) => String(t(key, params))
      if (feature.layer.id === 'hexes') {
        name.textContent = say('map.popup.people', { n: number(Number(p.people)) })
        meta.textContent = say('map.legend.people', {})
      } else {
        name.textContent = String(p.name || say('map.unnamed', {}))
        meta.textContent = [p.kind, p.chain ? say('map.chain', {}) : null, say('map.popup.metres', { n: number(Number(p.distance)) })]
          .filter(Boolean)
          .join(' · ')
      }
      html.append(name, meta)
      popup.setLngLat(event.lngLat).setDOMContent(html).addTo(instance)
    }

    instance.on('load', () => {
      for (const shape of SHAPES) {
        const image = rivalImage(shape)
        if (image) instance.addImage(`rival-${shape}`, image, { pixelRatio: 2 })
      }
      for (const letter of ['M', 'B', 'S', 'U', 'O', '+', 'Q', 'K', 'T', 'A', 'P']) {
        const image = anchorImage(letter)
        if (image) instance.addImage(`anchor-${letter}`, image, { pixelRatio: 2 })
      }
      for (const id of ['hexes', 'walk', 'walk-labels', 'ring', 'helpers', 'anchors', 'rivals']) {
        instance.addSource(id, { type: 'geojson', data: EMPTY })
      }
      instance.addLayer({
        id: 'hexes',
        type: 'fill',
        source: 'hexes',
        paint: {
          'fill-color': ['interpolate', ['linear'], ['get', 't'], ...HEX_RAMP.flat()] as never,
          'fill-opacity': 0,
          'fill-opacity-transition': { duration: still ? 0 : 900, delay: 0 },
        },
      })
      instance.addLayer({
        id: 'hexes-line',
        type: 'line',
        source: 'hexes',
        paint: { 'line-color': '#ffffff', 'line-width': 1, 'line-opacity': 0, 'line-opacity-transition': { duration: still ? 0 : 900, delay: 0 } },
      })
      instance.addLayer({
        id: 'walk',
        type: 'line',
        source: 'walk',
        paint: { 'line-color': INK, 'line-width': 1.2, 'line-opacity': 0.4, 'line-dasharray': [1.5, 2.5] },
      })
      instance.addLayer({
        id: 'walk-labels',
        type: 'symbol',
        source: 'walk-labels',
        layout: {
          'text-field': ['get', 'label'],
          'text-font': ['Noto Sans Medium'],
          'text-size': 11,
          'text-allow-overlap': true,
          'text-ignore-placement': true,
        },
        paint: { 'text-color': INK, 'text-halo-color': '#ffffff', 'text-halo-width': 2, 'text-opacity': 0.75 },
      })
      instance.addLayer({
        id: 'ring-fill',
        type: 'fill',
        source: 'ring',
        paint: { 'fill-color': '#1463ff', 'fill-opacity': 0.05 },
      })
      instance.addLayer({
        id: 'ring',
        type: 'line',
        source: 'ring',
        paint: { 'line-color': BRAND_INK, 'line-width': 1.8, 'line-opacity': 0.85 },
      })
      instance.addLayer({
        id: 'helpers',
        type: 'circle',
        source: 'helpers',
        paint: {
          'circle-radius': ['interpolate', ['linear'], ['zoom'], 12, 2.5, 16, 4.5],
          'circle-color': TEAL,
          'circle-stroke-color': '#ffffff',
          'circle-stroke-width': 1.2,
          'circle-opacity': 0.9,
        },
      })
      instance.addLayer({
        id: 'anchors',
        type: 'symbol',
        source: 'anchors',
        layout: {
          'icon-image': ['concat', 'anchor-', ['get', 'letter']],
          'icon-size': ['interpolate', ['linear'], ['zoom'], 12, 0.7, 15, 1, 17, 1.15],
          'icon-allow-overlap': true,
          'icon-ignore-placement': true,
        },
      })
      instance.addLayer({
        id: 'rivals',
        type: 'symbol',
        source: 'rivals',
        layout: {
          'icon-image': ['concat', 'rival-', ['get', 'shape']],
          'icon-size': ['interpolate', ['linear'], ['zoom'], 12, 0.6, 15, 0.95, 17, 1.1],
          'icon-allow-overlap': true,
          'icon-ignore-placement': true,
          'symbol-sort-key': ['-', 0, ['get', 'distance']],
        },
      })
      instance.addLayer({
        id: 'rivals-focus',
        type: 'symbol',
        source: 'rivals',
        filter: ['==', ['id'], -1],
        layout: {
          'icon-image': ['concat', 'rival-', ['get', 'shape']],
          'icon-size': 1.6,
          'icon-allow-overlap': true,
          'icon-ignore-placement': true,
        },
      })
      started = true
      setReady(true)
      report()
      live.current.onReady?.()
    })
    instance.on('move', report)
    instance.on('resize', report)

    if (first.interactive ?? true) {
      for (const layer of POPUP_LAYERS) {
        instance.on('mouseenter', layer, (event) => {
          if (layer !== 'hexes') instance.getCanvas().style.cursor = 'pointer'
          showPopup(event)
        })
        instance.on('mousemove', layer, (event) => {
          if (layer === 'hexes') {
            const above = instance.queryRenderedFeatures(event.point, { layers: ['rivals', 'anchors', 'helpers'] })
            if (!above.length) showPopup(event)
          }
        })
        instance.on('mouseleave', layer, () => {
          instance.getCanvas().style.cursor = ''
          popup.remove()
        })
      }
      instance.on('click', (event) => {
        // A tap on a suggested pin picks that spot (its own handler), not the point under the finger.
        const target = event.originalEvent.target
        if (target instanceof Element && target.closest('[data-suggestion]')) return
        if (performance.now() - pinPressed.current < 800) return
        const hit = instance.queryRenderedFeatures(event.point, { layers: [...RIVAL_LAYERS, 'anchors', 'helpers'] })
        if (hit.length) {
          showPopup({ ...event, features: hit } as MapLayerMouseEvent)
          return
        }
        popup.remove()
        live.current.onMove?.({ lat: event.lngLat.lat, lon: event.lngLat.lng })
      })
    }
    instance.on('error', (event) => {
      // A missing tile is not worth a message; a map that never started at all is. (`loaded()`
      // is also false while tiles load after the first start, so it is not the test.)
      if (!started && !(event as { sourceId?: string }).sourceId) {
        setFailed(true)
        live.current.onFail?.()
      }
    })

    return () => {
      setReady(false)
      pin.current?.remove()
      pin.current = null
      focus.current?.remove()
      focus.current = null
      for (const marker of suggested.current) marker.remove()
      suggested.current = []
      popup.remove()
      instance.remove()
      map.current = null
      flown.current = false
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const { point, site, radius = props.site?.radius ?? 500, reveal, highlight } = props
  const lat = point?.lat
  const lon = point?.lon
  const rivals = site?.competitors?.items
  const helpers = site?.complements?.nearest
  const anchors = site?.anchors?.items
  const hexes = site?.hexes
  const walk = site?.walk
  const layerKey = [...shown].sort().join(',')

  // The data layers.
  useEffect(() => {
    const instance = map.current
    if (!instance || !ready) return
    const here = lat !== undefined && lon !== undefined ? { lat, lon } : null
    const on = (layer: MapLayer) => layerKey.split(',').includes(layer)
    const set = (id: string, data: unknown) => instance.getSource<GeoJSONSource>(id)?.setData(data as never)

    set('hexes', collection(on('hexes') && here ? hexFeatures(hexes, [here.lat, here.lon]) : []))
    instance.setPaintProperty('hexes', 'fill-opacity', on('hexes') && hexes ? ['*', HEX_OPACITY, ['get', 'fade']] : 0)
    instance.setPaintProperty('hexes-line', 'line-opacity', on('hexes') && hexes ? ['*', 0.7, ['get', 'fade']] : 0)

    const rings =
      here && on('walk')
        ? (walk?.minutes ?? [5, 10]).map((minutes) => ({
            metres: minutes * (walk?.metres_per_minute ?? 80),
            label: String(t('map.ring.min', { n: minutes })),
          }))
        : []
    set('walk', collection(rings.map((ring, index) => ({ ...circle(here!, ring.metres), id: index }) as Feature)))
    set('walk-labels', collection(here ? ringLabels(here, rings) : []))
    set('ring', here && on('radius') ? circle(here, radius) : EMPTY)

    const unnamed = String(t('map.unnamed'))
    const count = reveal === undefined ? Infinity : reveal
    set(
      'rivals',
      collection(
        here && on('competitors')
          ? pointFeatures((rivals ?? []).slice(0, count), (r) => ({
              name: r.name ?? unnamed,
              kind: r.category_name,
              distance: r.distance_m,
              chain: r.chain,
              shape: r.shape ?? 'circle',
            }))
          : [],
      ),
    )
    set(
      'helpers',
      collection(
        here && on('complements')
          ? pointFeatures(helpers ?? [], (r) => ({ name: r.name ?? unnamed, kind: r.category_name, distance: r.distance_m, chain: r.chain }))
          : [],
      ),
    )
    set(
      'anchors',
      collection(
        here && on('anchors')
          ? pointFeatures(anchors ?? [], (a) => ({ name: a.name ?? a.kind_name, kind: a.kind_name, distance: a.distance_m, letter: a.letter }))
          : [],
      ),
    )
  }, [ready, lat, lon, radius, rivals, helpers, anchors, hexes, walk, reveal, layerKey, t])

  // The owner's spot: an ink pin with a pulsing brand ring. Draggable when picking.
  useEffect(() => {
    const instance = map.current
    if (!instance || !ready) return
    const want = lat !== undefined && lon !== undefined && layerKey.split(',').includes('pin')
    if (!want) {
      pin.current?.remove()
      pin.current = null
      return
    }
    if (pin.current) {
      pin.current.setLngLat([lon!, lat!])
      return
    }
    const element = makePin()
    element.setAttribute('role', 'img')
    element.setAttribute('aria-label', String(t('map.legend.spot')))
    const picking = Boolean(live.current.onMove) && interactive
    const created = new Marker({ element, anchor: 'bottom', draggable: picking }).setLngLat([lon!, lat!]).addTo(instance)
    if (picking) {
      created.on('dragend', () => {
        const at = created.getLngLat()
        live.current.onMove?.({ lat: at.lat, lon: at.lng })
      })
    }
    pin.current = created
  }, [ready, lat, lon, layerKey, interactive, t])

  // Centrix's suggested spots: numbered violet pins. A tap hands the index to the parent.
  const suggestions = props.suggestions
  const suggestKey = (suggestions ?? []).map((s) => `${s.lat},${s.lon}`).join(';')
  useEffect(() => {
    const instance = map.current
    for (const marker of suggested.current) marker.remove()
    suggested.current = []
    if (!instance || !ready || !suggestions?.length) return
    suggested.current = suggestions.map((spot, index) => {
      const where = spot.district?.name
      const label = where ? t('map.suggest.pinIn', { n: index + 1, place: where }) : t('map.suggest.pin', { n: index + 1 })
      const element = makeSuggestion(index + 1, String(label))
      // Pointer taps pick on release (the browser may not send `click` to the pin itself once
      // the map has seen the press); Enter and Space on the focused pin arrive as a `click`.
      let press: { x: number; y: number } | null = null
      element.addEventListener('pointerdown', (event) => {
        pinPressed.current = performance.now()
        press = { x: event.clientX, y: event.clientY }
      })
      element.addEventListener('pointerup', (event) => {
        const tap = press && Math.hypot(event.clientX - press.x, event.clientY - press.y) < 10
        press = null
        if (!tap) return
        pinPressed.current = performance.now()
        live.current.onSuggestion?.(index)
      })
      element.addEventListener('click', (event) => {
        if (event.detail === 0) live.current.onSuggestion?.(index)
      })
      return new Marker({ element, anchor: 'bottom' }).setLngLat([spot.lon, spot.lat]).addTo(instance)
    })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready, suggestKey, t])
  const active = props.activeSuggestion
  useEffect(() => {
    suggested.current.forEach((marker, index) => {
      const element = marker.getElement()
      element.dataset.active = String(index === active)
      element.style.zIndex = index === active ? '2' : ''
    })
  }, [active, suggestKey, ready])

  // The camera: fit the circle (and fly in from the city the first time, when asked).
  const fit = props.fit
  const pad = props.padding
  const padKey = pad ? `${pad.top},${pad.right},${pad.bottom},${pad.left}` : ''
  useEffect(() => {
    const instance = map.current
    if (!instance || !ready) return
    const target = lat !== undefined && lon !== undefined ? { lat, lon } : (props.start ?? null)
    if (!target) return
    const metres = fit ?? (lat !== undefined ? radius * 1.12 : 1400)
    const padding = pad ?? { top: 40, bottom: 40, left: 40, right: 40 }
    // Without a spot, suggested pins are all kept in view (with room above for their bodies).
    const spots = lat === undefined ? (suggestions ?? []) : []
    const bounds = spots.length
      ? ([
          [Math.min(...spots.map((s) => s.lon)), Math.min(...spots.map((s) => s.lat))],
          [Math.max(...spots.map((s) => s.lon)), Math.max(...spots.map((s) => s.lat))],
        ] as [[number, number], [number, number]])
      : ringBox(target, metres)
    // Room above the pins for their bodies and for a hint a page may lay over the map's top.
    const room = spots.length ? { ...padding, top: padding.top + 80, left: padding.left + 16, right: padding.right + 16 } : padding
    const camera = instance.cameraForBounds(bounds, { padding: room, maxZoom: spots.length ? 15 : 17 })
    if (!camera) return
    const still = reducedMotion()
    if (!flown.current && live.current.intro && !still) {
      flown.current = true
      instance.flyTo({ ...camera, duration: 3600, curve: 1.5, essential: true })
      return
    }
    flown.current = true
    instance.easeTo({ ...camera, duration: still ? 0 : 700 })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready, lat, lon, radius, fit, padKey, suggestKey])

  // The spotlight: the run screen points at the competitor or anchor it is looking at.
  useEffect(() => {
    const instance = map.current
    if (!instance || !ready) return
    let at: LatLon | null = null
    let rival = -1
    if (highlight) {
      if (highlight.kind === 'competitor') {
        const item = rivals?.[highlight.index]
        if (item) {
          at = item
          rival = highlight.index
        }
      } else if (highlight.kind === 'anchor') {
        at = anchors?.[highlight.index] ?? null
      } else if (highlight.kind === 'complement') {
        at = helpers?.[highlight.index] ?? null
      } else if (highlight.kind === 'point') {
        at = { lat: highlight.lat, lon: highlight.lon }
      }
    }
    instance.setFilter('rivals-focus', ['==', ['id'], rival])
    if (!at) {
      focus.current?.remove()
      focus.current = null
      return
    }
    if (!focus.current) focus.current = new Marker({ element: makeFocus(), anchor: 'center' })
    focus.current.setLngLat([at.lon, at.lat]).addTo(instance)
  }, [ready, highlight, rivals, anchors, helpers])

  const legend = props.legend ?? false
  return (
    <div className={cn('hexmap relative overflow-hidden bg-frost', props.className)} aria-label={String(t('map.label'))} role="region">
      <div ref={box} className="size-full" />
      {failed && (
        <div className="dotgrid absolute inset-0 grid place-items-center bg-frost p-6 text-center text-sm text-quiet">
          {t('map.failed')}
        </div>
      )}
      {legend && site && (
        <HexMapLegend
          site={site}
          layers={[...shown]}
          radius={radius}
          compact={legend === 'compact'}
          suggested={!point && !!suggestions?.length}
          className="absolute bottom-3 left-3 z-10 max-w-[calc(100%-1.5rem)]"
        />
      )}
    </div>
  )
}
