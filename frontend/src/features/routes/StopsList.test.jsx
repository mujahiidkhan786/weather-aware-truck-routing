import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import StopsList from './StopsList'

const stop = (over) => ({
  kind: 'break', reason: 'Required break after 8 hours of driving', latitude: 40, longitude: -100, distance_miles: 480,
  arrive: '2026-03-11T16:00:00Z', depart: '2026-03-11T16:30:00Z', duration_minutes: 30, ...over,
})

describe('StopsList', () => {
  it('renders nothing without stops', () => {
    const { container } = render(<StopsList route={{ stops: [] }} />)
    expect(container).toBeEmptyDOMElement()
  })

  it('lists each stop with its kind, duration, position and reason', () => {
    render(<StopsList route={{ stops: [stop(), stop({ kind: 'rest', duration_minutes: 600, distance_miles: 660, reason: '11-hour driving limit reached' })] }} />)
    expect(screen.getByText(/Break · 30 min/)).toBeInTheDocument()
    expect(screen.getByText(/Rest · 10 h 00 min/)).toBeInTheDocument()
    expect(screen.getByText(/11-hour driving limit reached/)).toBeInTheDocument()
    expect(screen.getAllByRole('listitem')).toHaveLength(2)
  })
})
