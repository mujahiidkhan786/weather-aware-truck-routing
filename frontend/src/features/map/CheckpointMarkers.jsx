import { useEffect, useRef } from 'react'
import L from 'leaflet'
import { riskInfo } from '../../lib/risk'
import { formatMiles } from '../../lib/format'
import { removeLayer, useMap } from './MapContext'

// Fingers need a bigger target than a mouse pointer.
const TOUCH = typeof window !== 'undefined' && !!window.matchMedia?.('(pointer: coarse)').matches

/** Risk-coloured checkpoint circles for the selected route, plus a ring on the active checkpoint. */
export default function CheckpointMarkers({ route, activeId, onSelect }) {
  const map = useMap()
  const selectRef = useRef(onSelect)
  selectRef.current = onSelect
  const ring = useRef(null)

  useEffect(() => {
    if (!map || !route) return undefined
    const group = L.layerGroup().addTo(map)
    for (const c of route.checkpoints) {
      const end = c.is_origin || c.is_destination
      const marker = L.circleMarker([c.latitude, c.longitude], {
        pane: 'checkpoints', radius: (end ? 8 : 6) + (TOUCH ? 3 : 0), fillColor: riskInfo(c.overall_risk).color, fillOpacity: 1,
        color: '#ffffff', weight: 2, bubblingMouseEvents: false,
      })
      marker.bindTooltip(`${formatMiles(c.distance_miles)} · ${riskInfo(c.overall_risk).label}`)
      marker.on('click', () => selectRef.current(c.id))
      marker.addTo(group)
    }
    return () => removeLayer(group) // the ring is owned (and removed) by the effect below
  }, [map, route])

  useEffect(() => {
    if (!map) return undefined
    removeLayer(ring.current)
    ring.current = null
    const active = route?.checkpoints.find((c) => c.id === activeId)
    if (active) {
      ring.current = L.circleMarker([active.latitude, active.longitude], {
        pane: 'checkpoints', radius: TOUCH ? 16 : 13, fill: false, color: '#0b2545', weight: 3, interactive: false,
      }).addTo(map)
    }
    return () => { removeLayer(ring.current); ring.current = null }
  }, [map, route, activeId])

  return null
}
