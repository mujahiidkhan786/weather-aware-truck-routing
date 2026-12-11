import { useEffect } from 'react'
import L from 'leaflet'
import { formatMiles, formatDuration, formatDateTime } from '../../lib/format'
import { STOP_KINDS } from '../routes/StopsList'
import { removeLayer, useMap } from './MapContext'

/** Rest / break / fuel stop markers (only present when the analysis was run with stops). */
export default function StopMarkers({ route }) {
  const map = useMap()
  useEffect(() => {
    if (!map || !route?.stops?.length) return undefined
    const group = L.layerGroup().addTo(map)
    for (const s of route.stops) {
      const info = STOP_KINDS[s.kind] ?? STOP_KINDS.break
      L.marker([s.latitude, s.longitude], {
        pane: 'checkpoints',
        icon: L.divIcon({ className: '', html: `<div class="stop-pin" style="background:${info.color}">${info.glyph}</div>`, iconSize: [24, 24], iconAnchor: [12, 12] }),
        keyboard: false,
      })
        .bindTooltip(`${info.label} · ${formatMiles(s.distance_miles)} · ${formatDuration(s.duration_minutes)} · arrive ${formatDateTime(s.arrive)}`)
        .addTo(group)
    }
    return () => removeLayer(group)
  }, [map, route])
  return null
}
