import { createContext, useContext } from 'react'

export const MapContext = createContext(null)
export const useMap = () => useContext(MapContext)

// Pane z-indexes (Leaflet defaults: tiles 200, overlayPane 400, markers 600). The heatmap canvas lives in
// overlayPane, so every vector pane below sits above it without depending on DOM insertion order.
export const PANES = { weatherDots: 410, routes: 420, checkpoints: 450 }

/**
 * Remove a Leaflet layer without throwing when its map was already destroyed. React runs the parent's cleanup
 * (map.remove()) before the children's, so layer cleanups must tolerate a dead map.
 */
export function removeLayer(layer) {
  try { layer?.remove() } catch { /* map already torn down */ }
}

/** [lon, lat] (GeoJSON order, as sent by the API) -> [lat, lon] (Leaflet order). */
export const toLatLng = ([lon, lat]) => [lat, lon]
