import { useEffect, useRef } from 'react'
import L from 'leaflet'
import { routeColor } from '../../lib/risk'
import { removeLayer, toLatLng, useMap } from './MapContext'

/** Popup content as a text node: place labels are user/geocoder supplied and must never be parsed as HTML. */
function textNode(text) {
  const el = document.createElement('span')
  el.textContent = text
  return el
}

function pin(color, letter, title) {
  return L.divIcon({
    className: '',
    iconSize: [28, 28],
    iconAnchor: [14, 14],
    html: `<div title="${title}" style="width:28px;height:28px;border-radius:9999px;background:${color};border:3px solid #fff;box-shadow:0 2px 6px rgba(0,0,0,.35);color:#fff;font:700 12px sans-serif;display:flex;align-items:center;justify-content:center">${letter}</div>`,
  })
}

/** Route polylines (white casing + coloured line per route), origin/destination markers, fit-to-bounds. */
export default function RouteLayers({ analysis, selectedId, onSelect }) {
  const map = useMap()
  const lines = useRef(new Map()) // routeId -> { casing, line }
  const selectRef = useRef(onSelect)
  selectRef.current = onSelect

  // Rebuild when a new analysis arrives.
  useEffect(() => {
    if (!map || !analysis) return undefined
    const group = L.featureGroup().addTo(map)
    lines.current = new Map()

    for (const route of analysis.routes) {
      const latlngs = route.geometry.map(toLatLng)
      const common = { pane: 'routes', lineCap: 'round', lineJoin: 'round', smoothFactor: 1.5, bubblingMouseEvents: false }
      const casing = L.polyline(latlngs, { ...common, color: '#ffffff', weight: 8, opacity: 0.9, interactive: false })
      const line = L.polyline(latlngs, { ...common, color: routeColor(route.index), weight: 5, opacity: 0.9 })
      line.on('click', () => selectRef.current(route.id))
      line.bindTooltip(`${route.name}${route.is_recommended ? ' · recommended' : ''}`, { sticky: true })
      group.addLayer(casing).addLayer(line)
      lines.current.set(route.id, { casing, line })
    }

    const { origin, destination } = analysis
    L.marker([origin.latitude, origin.longitude], { icon: pin('#0b2545', 'A', 'Origin'), zIndexOffset: 1000 })
      .bindPopup(textNode(`Origin: ${origin.label}`)).addTo(group)
    L.marker([destination.latitude, destination.longitude], { icon: pin('#0f766e', 'B', 'Destination'), zIndexOffset: 1000 })
      .bindPopup(textNode(`Destination: ${destination.label}`)).addTo(group)

    map.fitBounds(group.getBounds(), { padding: [48, 48], maxZoom: 11 })
    return () => { removeLayer(group); lines.current = new Map() }
  }, [map, analysis])

  // Cheap restyle on selection: selected + recommended emphasised, others muted.
  useEffect(() => {
    if (!map || !analysis) return
    for (const route of analysis.routes) {
      const pair = lines.current.get(route.id)
      if (!pair) continue
      const selected = route.id === selectedId
      pair.line.setStyle({ weight: selected ? 7 : route.is_recommended ? 5.5 : 4, opacity: selected ? 1 : 0.55 })
      pair.casing.setStyle({ weight: selected ? 11 : 7 })
      if (selected) { pair.casing.bringToFront(); pair.line.bringToFront() }
    }
  }, [map, analysis, selectedId])

  return null
}
