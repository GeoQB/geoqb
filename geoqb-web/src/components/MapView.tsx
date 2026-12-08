'use client'

import { useEffect, useRef } from 'react'
import type { Map as LeafletMap, LayerGroup } from 'leaflet'
import 'leaflet/dist/leaflet.css'

// Open tiles that need no account. Another server can be set at build time.
const TILE_URL =
  process.env.NEXT_PUBLIC_TILE_URL || 'https://tile.openstreetmap.org/{z}/{x}/{y}.png'
const TILE_ATTRIBUTION =
  process.env.NEXT_PUBLIC_TILE_ATTRIBUTION ||
  '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'

export interface MapArea {
  lat: number
  lon: number
  radiusKm: number
}

/** A translucent cell of an overlay, e.g. an H3 potential grid. */
export interface MapOverlayCell {
  boundary: [number, number][]
  color: string
  fillOpacity?: number
  tooltip?: string
}

interface MapViewProps {
  /** A stack's area, drawn as a circle. */
  area?: MapArea | null
  /** The box data is loaded for: [lat_min, lon_min, lat_max, lon_max]. */
  bbox?: number[] | null
  points?: [number, number][]
  /** A short label per point, e.g. a rank, drawn on the point. */
  pointLabels?: string[]
  pointColor?: string
  /** Translucent cells drawn under the points, e.g. an H3 potential overlay. */
  overlay?: MapOverlayCell[]
  /** Called with the clicked position; makes the map a position picker. */
  onPick?: (lat: number, lon: number) => void
  className?: string
}

/**
 * A small Leaflet map. The overlays are drawn by the map itself, so the area
 * and the points stay readable even when the tile server cannot be reached.
 */
export default function MapView({
  area,
  bbox,
  points,
  pointLabels,
  pointColor = '#fbbf24',
  overlay,
  onPick,
  className = 'h-72',
}: MapViewProps) {
  const container = useRef<HTMLDivElement>(null)
  const map = useRef<LeafletMap | null>(null)
  const overlays = useRef<LayerGroup | null>(null)
  const leaflet = useRef<typeof import('leaflet') | null>(null)
  const pick = useRef(onPick)
  const fitted = useRef('')

  const draw = () => {
    const L = leaflet.current
    if (!L || !map.current || !overlays.current) return
    overlays.current.clearLayers()

    let bounds: [[number, number], [number, number]] | null = null
    if (bbox && bbox.length === 4) {
      bounds = [
        [bbox[0], bbox[1]],
        [bbox[2], bbox[3]],
      ]
      L.rectangle(bounds, {
        color: '#1e293b',
        weight: 1.5,
        dashArray: '5 5',
        fill: false,
        interactive: false,
      }).addTo(overlays.current)
    }
    if (area) {
      const circle = L.circle([area.lat, area.lon], {
        radius: area.radiusKm * 1000,
        color: '#38bdf8',
        weight: 2,
        fillColor: '#38bdf8',
        fillOpacity: 0.06,
        interactive: false,
      }).addTo(overlays.current)
      if (!bounds) {
        const b = circle.getBounds()
        bounds = [
          [b.getSouth(), b.getWest()],
          [b.getNorth(), b.getEast()],
        ]
      }
      if (onPick) {
        L.circleMarker([area.lat, area.lon], {
          radius: 5,
          color: '#0c4a6e',
          weight: 2,
          fillColor: '#38bdf8',
          fillOpacity: 1,
          interactive: false,
        }).addTo(overlays.current)
      }
    }
    const renderer = L.canvas({ padding: 0.5 })

    // The overlay cells go under the points. Many polygons, so one canvas renderer.
    for (const cell of overlay ?? []) {
      const poly = L.polygon(cell.boundary, {
        renderer,
        color: cell.color,
        weight: 0.5,
        fillColor: cell.color,
        fillOpacity: cell.fillOpacity ?? 0.55,
      }).addTo(overlays.current)
      if (cell.tooltip) {
        // textContent, never HTML: the tooltip carries layer names from the data.
        const tip = document.createElement('div')
        tip.style.whiteSpace = 'pre-line'
        tip.textContent = cell.tooltip
        poly.bindTooltip(tip, { sticky: true })
      }
    }

    for (const [index, [lat, lon]] of (points ?? []).entries()) {
      const label = pointLabels?.[index]
      if (label) {
        // Labelled points are few (ranked places), so a marker each is cheap. The
        // label is set as text, never as HTML.
        const badge = document.createElement('span')
        badge.textContent = label
        badge.style.cssText = `display:flex;width:20px;height:20px;align-items:center;justify-content:center;border-radius:9999px;background:${pointColor};color:#111827;font:700 11px/1 sans-serif;box-shadow:0 0 0 1.5px #78350f`
        L.marker([lat, lon], {
          interactive: false,
          keyboard: false,
          icon: L.divIcon({ className: '', iconSize: [20, 20], html: badge }),
        }).addTo(overlays.current)
        continue
      }
      L.circleMarker([lat, lon], {
        renderer,
        radius: 3,
        color: '#78350f',
        weight: 0.5,
        fillColor: pointColor,
        fillOpacity: 0.85,
        interactive: false,
      }).addTo(overlays.current)
    }

    // Labelled points are an answer, such as the best places of a stack; show them
    // up close rather than the whole area, where they would overlap.
    const ranked = (points?.length ?? 0) > 0 && (pointLabels?.length ?? 0) > 0
    if (points && ranked) {
      const lats = points.map((p) => p[0])
      const lons = points.map((p) => p[1])
      bounds = [
        [Math.min(...lats), Math.min(...lons)],
        [Math.max(...lats), Math.max(...lons)],
      ]
    }

    // Fit when the area changes, not on every redraw: the user may have zoomed in.
    // Without animation: Leaflet ends an animated zoom in a timer that fails once the
    // map is removed, as it is when the user leaves the page during the zoom.
    const key = JSON.stringify(onPick ? 'pick' : bounds)
    if (bounds && key !== fitted.current) {
      map.current.fitBounds(
        bounds,
        ranked
          ? { padding: [24, 24], maxZoom: 16, animate: false }
          : { padding: [16, 16], animate: false }
      )
      fitted.current = key
    }
  }
  const drawRef = useRef(draw)
  // Refs may not be written during render. This effect runs before the ones below, so they
  // and the Leaflet click handler always use the current callbacks.
  useEffect(() => {
    pick.current = onPick
    drawRef.current = draw
  })

  useEffect(() => {
    let cancelled = false
    import('leaflet').then((module) => {
      const L = module.default ?? module
      if (cancelled || !container.current || map.current) return
      leaflet.current = L
      map.current = L.map(container.current, {
        center: [51, 10.5],
        zoom: 5,
        scrollWheelZoom: true,
        attributionControl: true,
      })
      L.tileLayer(TILE_URL, { attribution: TILE_ATTRIBUTION, maxZoom: 19 }).addTo(map.current)
      overlays.current = L.layerGroup().addTo(map.current)
      map.current.on('click', (event) => pick.current?.(event.latlng.lat, event.latlng.lng))
      drawRef.current()
    })
    return () => {
      cancelled = true
      map.current?.remove()
      map.current = null
    }
  }, [])

  useEffect(() => {
    drawRef.current()
  }, [area?.lat, area?.lon, area?.radiusKm, bbox, points, pointLabels, pointColor, overlay])

  return (
    <div
      ref={container}
      className={`w-full rounded-lg overflow-hidden bg-slate-800 z-0 ${className} ${
        onPick ? 'cursor-crosshair' : ''
      }`}
    />
  )
}
