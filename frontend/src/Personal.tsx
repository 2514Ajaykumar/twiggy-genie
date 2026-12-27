import { useEffect, useRef, useState } from 'react'
import { Mic, Square, Volume2 } from 'lucide-react'
import { apiRequest, API_BASE_URL } from './api'

type Picks = {
  meal: string
  count: number
  typical: number
  favorite: string | null
  cuisine: string | null
  spice: number
  items: {
    id: string
    name: string
    restaurant: string
    price: number
    eta: number
    orders: number
    cuisine: string
    spice: number
  }[]
}

export function Suggestions({
  token,
  choose,
  disabled,
}: {
  token: string
  choose: (s: string) => void
  disabled: boolean
}) {
  const [data, setData] = useState<Picks>()
  const [error, setError] = useState('')
  const [revision, reload] = useState(0)
  const [hour, setHour] = useState(new Date().getHours())
  useEffect(() => {
    const interval = setInterval(() => setHour(new Date().getHours()), 60000)
    return () => clearInterval(interval)
  }, [])
  useEffect(() => {
    const controller = new AbortController()
    setError('')
    apiRequest<Picks>(
      '/api/suggestions?hour=' + hour,
      { signal: controller.signal },
      token,
    )
      .then(setData)
      .catch(() => {
        if (!controller.signal.aborted) setError('Suggestions unavailable.')
      })
    return () => controller.abort()
  }, [token, hour, revision])
  async function clear() {
    try {
      await apiRequest('/api/suggestions/memory', { method: 'DELETE' }, token)
      setData(undefined)
      reload((n) => n + 1)
    } catch {
      setError('Could not clear preferences.')
    }
  }
  if (error)
    return (
      <p role="alert">
        {error} <button onClick={() => reload((n) => n + 1)}>Retry</button>
      </p>
    )
  if (!data) return <small role="status">Checking menus…</small>
  return (
    <section className="picks">
      <strong>
        {data.items[0]?.orders > 1
          ? 'Would you like your usual?'
          : data.meal + ' ideas'}
      </strong>
      {data.count > 0 && (
        <details>
          <summary>
            Based on {data.count} delivered{' '}
            {data.count === 1 ? 'order' : 'orders'}
          </summary>
          Most ordered · {data.favorite} · {data.cuisine}
          <br />
          Typical spend ₹{data.typical} · Spice {data.spice ?? 'unknown'} ·
          Clearing preferences keeps receipts.
          <button onClick={clear}>Clear memory</button>
        </details>
      )}
      {!data.items.length && <small>No matching dishes in your budget.</small>}
      {data.items.map((d) => (
        <button
          disabled={disabled}
          key={d.id}
          onClick={() => choose('Add dish ' + d.id + ' and preview')}
        >
          <span>
            {d.name}
            <small>
              {d.restaurant} · {d.cuisine}
              {d.orders ? ' · Ordered ' + d.orders + '×' : ''}
            </small>
          </span>
          <span>
            ₹{d.price}
            <small>{d.eta} min · Add</small>
          </span>
        </button>
      ))}
      <small>
        Based on declared allergens. Check with the restaurant if needed.
      </small>
    </section>
  )
}

const stages = [
  'PLACED',
  'ACCEPTED',
  'PREPARING',
  'OUT_FOR_DELIVERY',
  'DELIVERED',
]
export function Timeline({
  token,
  id,
  initial,
  update,
}: {
  token: string
  id: string
  initial: string
  update: (id: string, status: string) => void
}) {
  const [status, setStatus] = useState(initial)
  const [note, setNote] = useState('')
  const [retry, setRetry] = useState(0)
  useEffect(() => {
    if (!id || ['CANCELLED', 'DELIVERED'].includes(initial)) return
    const controller = new AbortController()
    const { signal } = controller
    let timer: number
    async function connect() {
      try {
        const r = await fetch(
          API_BASE_URL + '/api/orders/' + encodeURIComponent(id) + '/events',
          {
            signal,
            headers: { Authorization: 'Bearer ' + token },
          },
        )
        if (r.status === 429) {
          setNote('Tracking busy. Retrying in one minute.')
          timer = window.setTimeout(connect, 60000)
          return
        }
        if ([401, 403, 404].includes(r.status)) {
          setNote('Tracking unavailable. Check your session.')
          return
        }
        if (!r.ok || !r.body) throw Error()
        const reader = r.body.pipeThrough(new TextDecoderStream()).getReader()
        let buffer = ''
        while (!signal.aborted) {
          const chunk = await reader.read()
          if (chunk.done) break
          const frames = (buffer + chunk.value).split('\n\n')
          buffer = frames.pop()!
          for (const frame of frames) {
            if (!frame.startsWith('data: ')) continue
            const next = JSON.parse(frame.slice(6)).status
            setStatus(next)
            update(id, next)
            setNote('')
            if (next === 'CANCELLED' || next === 'DELIVERED') {
              await reader.cancel().catch(() => {})
              return
            }
          }
        }
      } catch {
        /* reconnect on transport interruptions */
      }
      if (!signal.aborted) {
        setNote('Reconnecting…')
        timer = window.setTimeout(connect, 4000)
      }
    }
    connect()
    return () => {
      controller.abort()
      clearTimeout(timer)
    }
  }, [token, id, initial, retry])
  return (
    <div className="tracking">
      <strong role="status">
        {status?.replaceAll('_', ' ') || 'Checking order…'}
      </strong>
      {status !== 'CANCELLED' && (
        <details open>
          <summary>Delivery progress</summary>
          <ol>
            {stages.map((step, i) => (
              <li
                key={step}
                aria-current={step === status ? 'step' : undefined}
                className={i <= stages.indexOf(status) ? 'reached' : ''}
              >
                {step.toLowerCase().replaceAll('_', ' ')}
              </li>
            ))}
          </ol>
        </details>
      )}
      {note && (
        <button onClick={() => setRetry((n) => n + 1)}>{note} Retry</button>
      )}
    </div>
  )
}

type Recognition = {
  lang: string
  start: () => void
  abort: () => void
  onresult: (e: {
    results: ArrayLike<ArrayLike<{ transcript: string }>>
  }) => void
  onerror: (e: { error: string }) => void
  onend: () => void
}
type SpeechWindow = Window & {
  SpeechRecognition?: new () => Recognition
  webkitSpeechRecognition?: new () => Recognition
}

export function Voice({
  edit,
  answer,
  busy,
}: {
  edit: (value: string) => void
  answer: string
  busy: boolean
}) {
  const w = window as SpeechWindow
  const Recognizer = w.SpeechRecognition || w.webkitSpeechRecognition
  const active = useRef<Recognition | null>(null)
  const [listening, listen] = useState(false)
  const [lang, language] = useState('en-IN')
  const [notice, notify] = useState('')
  const [speaking, speak] = useState(false)
  function stop() {
    const recognition = active.current
    active.current = null
    recognition?.abort()
    listen(false)
    window.speechSynthesis?.cancel()
    speak(false)
  }
  useEffect(
    () => () => {
      const r = active.current
      active.current = null
      r?.abort()
      window.speechSynthesis?.cancel()
    },
    [],
  )
  useEffect(() => {
    if (busy) stop()
  }, [busy])
  function record() {
    stop()
    notify('')
    if (listening || !Recognizer) return
    try {
      const r = new Recognizer()
      active.current = r
      r.lang = lang
      r.onresult = (e) => {
        if (active.current !== r) return
        edit(e.results[0][0].transcript.slice(0, 1600))
        notify('Review your transcript before sending.')
      }
      r.onerror = (e) => {
        if (active.current === r)
          notify(
            e.error === 'not-allowed'
              ? 'Microphone denied. Type instead.'
              : 'Voice unavailable. Type instead.',
          )
      }
      r.onend = () => {
        if (active.current === r) {
          active.current = null
          listen(false)
        }
      }
      r.start()
      listen(true)
    } catch {
      stop()
      notify('Voice unavailable. Type instead.')
    }
  }
  function read() {
    stop()
    if (speaking) return
    const utterance = new SpeechSynthesisUtterance(answer)
    utterance.lang = lang
    utterance.onend = () => speak(false)
    utterance.onerror = () => {
      speak(false)
      notify('Speech unavailable.')
    }
    speak(true)
    window.speechSynthesis.speak(utterance)
  }
  return (
    <div className="voice">
      {Recognizer ? (
        <button
          disabled={busy}
          type="button"
          onClick={record}
          aria-pressed={listening}
        >
          {listening ? <Square size={16} /> : <Mic size={16} />}
          {listening ? 'Listening · Stop' : 'Dictate'}
        </button>
      ) : (
        <small>Dictation unavailable · Type below</small>
      )}
      {(Recognizer || window.speechSynthesis) && (
        <select
          aria-label="Speech language"
          disabled={listening}
          value={lang}
          onChange={(e) => language(e.target.value)}
        >
          <option value="en-IN">English</option>
          <option value="hi-IN">हिन्दी</option>
        </select>
      )}
      {answer && window.speechSynthesis && (
        <button type="button" disabled={busy} onClick={read}>
          <Volume2 size={16} />
          {speaking ? 'Stop speaking' : 'Read aloud'}
        </button>
      )}
      <small role="status">{notice}</small>
    </div>
  )
}
