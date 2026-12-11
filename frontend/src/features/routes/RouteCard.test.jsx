import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import RouteCard from './RouteCard'
import { formatAverageRisk } from '../../lib/risk'

const route = (over = {}) => ({
  id: 'r1', index: 1, name: 'Route 1', is_recommended: false, distance_miles: 812.4, duration_minutes: 725,
  arrival_time: '2026-03-11T20:05:00Z', average_risk: 1.42, has_no_travel: false,
  risk_miles: { low: 700, moderate: 60, high: 40.5, severe: 12, no_travel: 0, unknown: 0 }, ...over,
})

describe('RouteCard', () => {
  it('shows distance, duration, severe/high miles and average risk', () => {
    render(<RouteCard route={route()} selected={false} onSelect={() => {}} />)
    expect(screen.getByText('Route 1')).toBeInTheDocument()
    expect(screen.getByText('812 mi')).toBeInTheDocument()
    expect(screen.getByText('12 h 05 min')).toBeInTheDocument()
    expect(screen.getByText('12.0 mi')).toBeInTheDocument()
    expect(screen.getByText('40.5 mi')).toBeInTheDocument()
    expect(screen.getByText('1.42 · Low')).toBeInTheDocument()
    expect(screen.queryByText(/recommended/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/no travel conditions/i)).not.toBeInTheDocument()
  })

  it('flags the recommended route and No Travel conditions', () => {
    render(<RouteCard route={route({ is_recommended: true, has_no_travel: true, risk_miles: { ...route().risk_miles, no_travel: 30 } })} selected onSelect={() => {}} />)
    expect(screen.getByText('Recommended')).toBeInTheDocument()
    expect(screen.getByText(/No Travel conditions on 30.0 mi/)).toBeInTheDocument()
    expect(screen.getByRole('button')).toHaveAttribute('aria-pressed', 'true')
  })

  it('shows driving vs stopped time only when stops were planned', () => {
    const stops = [{ kind: 'break' }, { kind: 'rest' }]
    render(<RouteCard route={route({ duration_minutes: 1500, stop_minutes: 630, stops })} selected={false} onSelect={() => {}} />)
    expect(screen.getByText('Total time (with stops)')).toBeInTheDocument()
    expect(screen.getByText(/Driving 14 h 30 min · 2 stops/)).toBeInTheDocument()
    expect(screen.getByText('10 h 30 min stopped')).toBeInTheDocument()
  })

  it('selects on click', async () => {
    const onSelect = vi.fn()
    render(<RouteCard route={route()} selected={false} onSelect={onSelect} />)
    await userEvent.click(screen.getByRole('button'))
    expect(onSelect).toHaveBeenCalledWith('r1')
  })
})

describe('formatAverageRisk', () => {
  it('labels by nearest level and handles missing data', () => {
    expect(formatAverageRisk(3.6)).toBe('3.60 · Severe')
    expect(formatAverageRisk(null)).toBe('n/a')
  })
})
