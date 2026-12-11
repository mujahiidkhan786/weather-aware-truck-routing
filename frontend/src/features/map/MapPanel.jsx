import CheckpointDetails from './CheckpointDetails'
import CheckpointMarkers from './CheckpointMarkers'
import StopMarkers from './StopMarkers'
import MapLegend from './MapLegend'
import RouteLayers from './RouteLayers'
import RouteMap from './RouteMap'
import WeatherHeatmap from '../weather/WeatherHeatmap'

/**
 * Composes the map layers. Child order matters: layers are stacked in the order they are added,
 * so the heatmap goes first (bottom), then route lines, then checkpoints (top).
 */
export default function MapPanel({ analysis, selectedRoute, selectedId, onSelectRoute, activeCheckpoint, onSelectCheckpoint, forecast, layer, hour, heatVisible }) {
  return (
    <RouteMap className="h-full w-full">
      <WeatherHeatmap forecast={forecast} layer={layer} hour={hour} visible={heatVisible} />
      <RouteLayers analysis={analysis} selectedId={selectedId} onSelect={onSelectRoute} />
      <StopMarkers route={selectedRoute} />
      <CheckpointMarkers route={selectedRoute} activeId={activeCheckpoint?.id ?? null} onSelect={onSelectCheckpoint} />
      {analysis && <MapLegend />}
      <CheckpointDetails checkpoint={activeCheckpoint} onClose={() => onSelectCheckpoint(null)} />
    </RouteMap>
  )
}
