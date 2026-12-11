import { useEffect, useRef, useState } from 'react'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { MapContext, PANES } from './MapContext'
import { useTheme } from '../../lib/theme'

const API_KEY = import.meta.env.VITE_GEOAPIFY_API_KEY
// {r} expands to "@2x" on retina screens (Geoapify serves 512px tiles at /{z}/{x}/{y}@2x.png).
const tileUrl = (style) => `https://maps.geoapify.com/v1/tile/${style}/{z}/{x}/{y}{r}.png?apiKey=${API_KEY}`
const TILE_STYLE = { light: 'osm-bright', dark: 'dark-matter' }
const ATTRIBUTION =
  'Powered by <a href="https://www.geoapify.com/" target="_blank" rel="noreferrer">Geoapify</a> | ' +
  '© <a href="https://www.openmaptiles.org/" target="_blank" rel="noreferrer">OpenMapTiles</a> ' +
  '© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap</a> contributors'

/** Owns the Leaflet instance (Geoapify raster tiles). Children are layers and render once the map exists. */
export default function RouteMap({ children, className = '' }) {
  const container = useRef(null)
  const [map, setMap] = useState(null)
  const tiles = useRef(null)
  const { theme } = useTheme()

  useEffect(() => {
    const instance = L.map(container.current, { center: [39.5, -98.5], zoom: 4, zoomControl: false, worldCopyJump: true })
    L.control.zoom({ position: 'topright' }).addTo(instance)
    tiles.current = L.tileLayer(tileUrl(TILE_STYLE[document.documentElement.classList.contains('dark') ? 'dark' : 'light']), { attribution: ATTRIBUTION, maxZoom: 20, detectRetina: false }).addTo(instance)
    for (const [name, z] of Object.entries(PANES)) instance.createPane(name).style.zIndex = z
    setMap(instance)
    const ro = new ResizeObserver(() => instance.invalidateSize())
    ro.observe(container.current)
    return () => { ro.disconnect(); setMap(null); tiles.current = null; instance.remove() }
  }, [])

  // Theme switch: swap the basemap style in place (layers and view are kept).
  useEffect(() => { tiles.current?.setUrl(tileUrl(TILE_STYLE[theme])) }, [theme])

  return (
    <MapContext.Provider value={map}>
      <div className={`relative ${className}`}>
        {/* `isolate` keeps Leaflet's high internal z-indexes below our overlay cards. */}
        <div ref={container} className="absolute inset-0 isolate" role="application" aria-label="Interactive route map" />
        {map && children}
      </div>
    </MapContext.Provider>
  )
}
