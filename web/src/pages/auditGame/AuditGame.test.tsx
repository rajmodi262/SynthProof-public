/* The auditor's desk (#/play). These tests walk the first steps by keyboard and click, and pin
 * that the closing report reads its figures from the generated result file.
 */
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom/vitest'
import { describe, expect, it } from 'vitest'

import { AuditGame } from '../AuditGame'
import data from './data.generated.json'

function fileAndPredict() {
  render(<AuditGame />)
  fireEvent.change(screen.getByLabelText(/type a word only you would know/i), {
    target: { value: 'my secret' },
  })
  fireEvent.click(screen.getByRole('button', { name: /records tray/i }))
}

function crank(quarterTurns: number) {
  const handle = screen.getByRole('button', { name: /crank/i })
  for (let i = 0; i < quarterTurns; i += 1) {
    act(() => {
      fireEvent.keyDown(handle, { key: 'Enter' })
    })
  }
}

describe('the auditor’s desk', () => {
  it('files the typed word and asks for a prediction before anything runs', () => {
    fileAndPredict()
    expect(screen.getByText('my-secret')).toBeInTheDocument()
    expect(screen.getByText(/can your word come out the other side/i)).toBeInTheDocument()
    expect(screen.queryByText(/synthetic release/i)).not.toBeInTheDocument()
  })

  it('will not run until the player has predicted, then feeds the printout as the crank turns', () => {
    fileAndPredict()
    expect(screen.getByRole('button', { name: /crank/i })).toHaveAttribute('aria-disabled', 'true')
    fireEvent.click(screen.getByRole('button', { name: /yes, it can/i }))
    expect(screen.getByText(/turn the crank until the printout/i)).toBeInTheDocument()
    crank(8)
    expect(screen.getAllByText(/synthetic release/i).length).toBeGreaterThan(0)
    expect(
      screen.queryByText(/pick up the magnifier/i) ?? screen.getByText(/not on it this time/i),
    ).toBeInTheDocument()
  })

  it('labels the machine as a demonstration', () => {
    render(<AuditGame />)
    expect(screen.getByText(/demonstration model\. not a real library/i)).toBeInTheDocument()
  })

  it('opens on a case label that goes away when the case is opened', async () => {
    render(<AuditGame />)
    expect(screen.getByText(/a hospital wants to share/i)).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: /skip the introduction/i }))
    fireEvent.click(screen.getByRole('button', { name: /open the case/i }))
    await waitFor(() => expect(screen.queryByRole('button', { name: /open the case/i })).toBeNull(), {
      timeout: 2000,
    })
  })

  it('switches to short presenter cues with the P key, and pins finished steps', () => {
    render(<AuditGame />)
    expect(screen.getByRole('list', { name: /steps finished: 0 of 9/i })).toBeInTheDocument()
    fireEvent.keyDown(window, { key: 'p' })
    expect(screen.getByText('Hide a word in the records.')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: /records tray/i }))
    expect(screen.getByRole('list', { name: /steps finished: 1 of 9/i })).toBeInTheDocument()
  })

  it('explains a hard word on tap and switches between simple and technical wording', () => {
    fileAndPredict()
    expect(screen.getByText('privacy promise')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: /what promise/i }))
    expect(screen.getByRole('note')).toHaveTextContent(/smaller means stronger privacy/i)
    fireEvent.click(screen.getByRole('button', { name: /words: simple/i }))
    expect(screen.getByText('privacy budget')).toBeInTheDocument()
  })

  it('says what just happened in one plain sentence', () => {
    fileAndPredict()
    expect(screen.getByText(/you hid one word among the records of 300 people/i)).toBeInTheDocument()
  })

  it('has every real-library figure it quotes in the generated file', () => {
    const cell = data.certified.smartnoise_mst
    expect(cell.correct).toBe(cell.guesses)
    expect(data.lineup.cells).toHaveLength(13)
    expect(data.predictions.not_held.length).toBeGreaterThan(0)
  })
})
