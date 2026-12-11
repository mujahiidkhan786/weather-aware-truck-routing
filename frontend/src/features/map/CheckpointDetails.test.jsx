import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import CheckpointDetails from './CheckpointDetails'

const cp = (over = {}) => ({
  id: 'c1', sequence: 3, is_origin: false, is_destination: false, distance_miles: 30, eta: '2026-03-11T14:30:00Z',
  wind_risk: 'severe', rain_risk: 'moderate', snow_risk: 'low', overall_risk: 'no_travel',
  load_rule: 'Wind 45-54 mph with a load over 30,000 lb: No Travel',
  weather: { available: true, wind_mph: 50.2, rain_in_per_hr: 0.12, snow_in_per_hr: 0, forecast_time: '2026-03-11T14:00:00Z', note: '' }, ...over,
})

describe('CheckpointDetails', () => {
  it('shows weather values, individual risks and load-adjusted overall risk', () => {
    render(<CheckpointDetails checkpoint={cp()} onClose={() => {}} />)
    expect(screen.getByText('50.2 mph')).toBeInTheDocument()
    expect(screen.getByText('0.12 in/hr')).toBeInTheDocument()
    expect(screen.getByText('0.00 in/hr')).toBeInTheDocument()
    expect(screen.getByText('Severe')).toBeInTheDocument()
    expect(screen.getByText('No Travel')).toBeInTheDocument()
    expect(screen.getByText(/Load rule applied/)).toBeInTheDocument()
    expect(screen.getByText(/30.0 mi from origin/)).toBeInTheDocument()
  })

  it('explains missing forecast data instead of showing zeros', () => {
    render(<CheckpointDetails checkpoint={cp({ overall_risk: null, load_rule: '', weather: { available: false, note: 'Arrival time is outside the available forecast horizon.' } })} onClose={() => {}} />)
    expect(screen.getByText(/outside the available forecast horizon/)).toBeInTheDocument()
    expect(screen.queryByText(/mph/)).not.toBeInTheDocument()
  })

  it('renders nothing without a checkpoint', () => {
    const { container } = render(<CheckpointDetails checkpoint={null} onClose={() => {}} />)
    expect(container).toBeEmptyDOMElement()
  })
})
