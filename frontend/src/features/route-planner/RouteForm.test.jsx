import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import RouteForm from './RouteForm'

vi.mock('../../lib/api', () => ({
  searchLocations: vi.fn(async (q) => [{ label: `${q} Result, USA`, latitude: 40, longitude: -100 }]),
}))

const setup = (props = {}) => {
  const onSubmit = vi.fn()
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(<QueryClientProvider client={client}><RouteForm onSubmit={onSubmit} isLoading={false} {...props} /></QueryClientProvider>)
  return { onSubmit, user: userEvent.setup() }
}

describe('RouteForm', () => {
  beforeEach(() => vi.clearAllMocks())

  it('shows validation errors and does not submit an empty form', async () => {
    const { onSubmit, user } = setup()
    await user.click(screen.getByRole('button', { name: /analyze routes/i }))
    expect(await screen.findByText(/enter an origin/i)).toBeInTheDocument()
    expect(screen.getByText(/enter a destination/i)).toBeInTheDocument()
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('rejects a non-positive load weight', async () => {
    const { onSubmit, user } = setup()
    await user.type(screen.getByLabelText('Origin'), 'Dallas')
    await user.type(screen.getByLabelText('Destination'), 'Denver')
    const weight = screen.getByLabelText(/load weight/i)
    await user.clear(weight)
    await user.type(weight, '0')
    await user.click(screen.getByRole('button', { name: /analyze routes/i }))
    expect(await screen.findByText(/positive number/i)).toBeInTheDocument()
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('rejects identical origin and destination', async () => {
    const { onSubmit, user } = setup()
    await user.type(screen.getByLabelText('Origin'), 'Dallas')
    await user.type(screen.getByLabelText('Destination'), 'dallas')
    await user.click(screen.getByRole('button', { name: /analyze routes/i }))
    expect(await screen.findByText(/must be different/i)).toBeInTheDocument()
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('submits a valid payload, defaulting to the 10-mile interval', async () => {
    const { onSubmit, user } = setup()
    await user.type(screen.getByLabelText('Origin'), 'Dallas')
    await user.type(screen.getByLabelText('Destination'), 'Denver')
    expect(screen.getByLabelText('10 mi')).toBeChecked()
    await user.click(screen.getByLabelText('25 mi'))
    await user.click(screen.getByRole('button', { name: /analyze routes/i }))
    await waitFor(() => expect(onSubmit).toHaveBeenCalledTimes(1))
    const payload = onSubmit.mock.calls[0][0]
    expect(payload).toMatchObject({ origin: { label: 'Dallas' }, destination: { label: 'Denver' }, load_weight_lbs: 42000, checkpoint_interval_miles: 25, vehicle_mode: 'truck' })
    expect(new Date(payload.departure_time).toString()).not.toBe('Invalid Date')
  })

  it('selecting an autocomplete suggestion sends its coordinates', async () => {
    const { onSubmit, user } = setup()
    await user.type(screen.getByLabelText('Origin'), 'Dal')
    await user.click(await screen.findByRole('option', { name: /Dal Result/ }, { timeout: 3000 }))
    await user.type(screen.getByLabelText('Destination'), 'Denver')
    await user.click(screen.getByRole('button', { name: /analyze routes/i }))
    await waitFor(() => expect(onSubmit).toHaveBeenCalled())
    expect(onSubmit.mock.calls[0][0].origin).toEqual({ label: 'Dal Result, USA', latitude: 40, longitude: -100 })
  })

  it('prevents duplicate submissions while loading', async () => {
    const { onSubmit, user } = setup({ isLoading: true })
    const button = screen.getByRole('button', { name: /analyzing routes/i })
    expect(button).toBeDisabled()
    await user.click(button)
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('sends the chosen vehicle type', async () => {
    const { onSubmit, user } = setup()
    await user.type(screen.getByLabelText('Origin'), 'Dallas')
    await user.type(screen.getByLabelText('Destination'), 'Denver')
    await user.selectOptions(screen.getByLabelText(/vehicle type/i), 'heavy_truck')
    await user.click(screen.getByRole('button', { name: /analyze routes/i }))
    await waitFor(() => expect(onSubmit.mock.calls[0][0].vehicle_mode).toBe('heavy_truck'))
  })

  it('swaps origin and destination', async () => {
    const { user } = setup()
    await user.type(screen.getByLabelText('Origin'), 'Dallas')
    await user.type(screen.getByLabelText('Destination'), 'Denver')
    await user.click(screen.getByRole('button', { name: /swap origin/i }))
    expect(screen.getByLabelText('Origin')).toHaveValue('Denver')
    expect(screen.getByLabelText('Destination')).toHaveValue('Dallas')
  })
})
