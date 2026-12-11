import { useQuery } from '@tanstack/react-query'
import { fetchRouteForecast } from '../../lib/api'

export function useRouteForecast(routeId) {
  return useQuery({
    queryKey: ['forecast', routeId],
    queryFn: ({ signal }) => fetchRouteForecast(routeId, signal),
    enabled: !!routeId,
    staleTime: 10 * 60 * 1000,
    retry: 1,
  })
}
