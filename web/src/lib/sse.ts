/**
 * Reads server-sent-event frames off a fetch body.
 *
 * The browser's EventSource cannot issue a POST or send a custom header (the job token travels
 * in `X-Job-Token`, never in the URL), so the frames are parsed by hand. Frames are separated by
 * a blank line and a partial frame may straddle two chunks -- hence the buffer. A frame whose
 * data is not JSON is skipped rather than aborting the stream, and comment lines (the server's
 * `: keep-alive`) carry no data and are ignored.
 *
 * Extracted unchanged from `runRelease` (lib/api.ts) so the job stream shares it.
 */
export type SseHandler = (event: string, payload: unknown, id: number | null) => void

export async function readSse(body: ReadableStream<Uint8Array>, onFrame: SseHandler): Promise<void> {
  const reader = body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  for (;;) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })

    let split: number
    while ((split = buffer.indexOf('\n\n')) !== -1) {
      const frame = buffer.slice(0, split)
      buffer = buffer.slice(split + 2)

      let event = 'message'
      let id: number | null = null
      const dataLines: string[] = []
      for (const line of frame.split('\n')) {
        if (line.startsWith('event: ')) event = line.slice(7).trim()
        else if (line.startsWith('id: ')) {
          const n = Number(line.slice(4).trim())
          id = Number.isInteger(n) ? n : null
        } else if (line.startsWith('data: ')) dataLines.push(line.slice(6))
      }
      if (!dataLines.length) continue

      let payload: unknown
      try {
        payload = JSON.parse(dataLines.join('\n'))
      } catch {
        continue
      }
      onFrame(event, payload, id)
    }
  }
}
