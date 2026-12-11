import { useEffect, useMemo, useState } from 'react'
import L from 'leaflet'
import { removeLayer, useMap } from '../map/MapContext'
import { WEATHER_LAYERS, buildHeatGeoJSON, heatGradient } from '../../lib/weatherLayers'

const radiusForZoom = (z) => (z <= 5 ? 22 : z <= 7 ? 34 : z <= 9 ? 48 : z <= 11 ? 70 : 100)

/**
 * Heatmap of real forecast sample points (leaflet.heat canvas). Colour smoothing between points is a rendering
 * effect only; the small dots carry the actual forecast values (hover for the number).
 */
export default function WeatherHeatmap({ forecast, layer, hour, visible }) {
  const map = useMap()
  const [heat, setHeat] = useState(null)
  const data = useMemo(() => buildHeatGeoJSON(forecast, layer, hour), [forecast, layer, hour])

  // leaflet.heat registers itself on the global L, so load it lazily after exposing L.
  useEffect(() => {
    if (!map) return undefined
    let cancelled = false
    let layerRef = null
    const onZoom = () => layerRef?.setOptions({ radius: radiusForZoom(map.getZoom()) })
    ;(async () => {
      window.L = L
      await import('leaflet.heat')
      if (cancelled) return
      layerRef = L.heatLayer([], { radius: radiusForZoom(map.getZoom()), blur: 26, maxZoom: 1, max: 1, minOpacity: 0.05, gradient: heatGradient('rain') }).addTo(map)
      map.on('zoomend', onZoom)
      setHeat(layerRef)
    })()
    return () => { cancelled = true; try { map.off('zoomend', onZoom) } catch { /* map gone */ } removeLayer(layerRef); setHeat(null) }
  }, [map])

  useEffect(() => { heat?.setOptions({ gradient: heatGradient(layer) }) }, [heat, layer])

  useEffect(() => {
    if (!heat) return
    // Hidden = no points (keeps the canvas in place instead of re-adding it).
    heat.setLatLngs(visible ? data.features.filter((f) => f.properties.weight > 0).map((f) => [f.geometry.coordinates[1], f.geometry.coordinates[0], f.properties.weight]) : [])
  }, [heat, data, visible])

  // Real forecast values as hoverable dots.
  useEffect(() => {
    if (!map || !visible) return undefined
    const cfg = WEATHER_LAYERS[layer]
    const group = L.layerGroup().addTo(map)
    for (const f of data.features) {
      L.circleMarker([f.geometry.coordinates[1], f.geometry.coordinates[0]], {
        pane: 'weatherDots', radius: 3, color: '#ffffff', weight: 1, fillColor: '#0b2545', fillOpacity: 0.6, bubblingMouseEvents: false,
      }).bindTooltip(`${cfg.label}: ${Number(f.properties.value).toFixed(cfg.decimals + 1)} ${cfg.unit} (forecast sample)`).addTo(group)
    }
    return () => removeLayer(group)
  }, [map, data, layer, visible])

  return null
}
