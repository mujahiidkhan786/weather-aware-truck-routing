import { useQuery } from '@tanstack/react-query'
import { searchLocations } from '../../lib/api'
import { useDebouncedValue } from '../../lib/hooks'

export function useLocationSuggestions(text, enabled) {
  const debounced = useDebouncedValue(text.trim(), 300)
  return useQuery({
    queryKey: ['geocode', debounced],
    queryFn: ({ signal }) => searchLocations(debounced, signal),
    enabled: enabled && debounced.length >= 3,
    staleTime: 5 * 60 * 1000,
    retry: false,
  })
}
