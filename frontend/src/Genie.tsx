import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowUp,
  History,
  Plus,
  ShieldCheck,
  ShoppingBag,
  Sparkles,
  Square,
  X,
} from 'lucide-react'
import { apiRequest, API_BASE_URL } from './api'
import { useAuth } from './auth'
import './genie.css'
import { Suggestions, Timeline, Voice } from './Personal'

const root = '/api/chat/conversations'
const starters = [
  'Find something spicy under Rs.300',
  'Find a vegetarian meal within 30 minutes',
  'Suggest a Jain-friendly dinner',
  'Show me something affordable',
]
type Thread = { id: string; version: number; title: string }
type Turn = { id: string; message: string; events: any[]; finished: boolean }
type HistoryResponse = Thread & {
  turns: Turn[]
  constraints: Record<string, unknown>
}

export default function Genie() {
  const { token, logout } = useAuth()
  const [threads, setThreads] = useState<Thread[]>([])
  const [active, setActive] = useState<Thread>()
  const [turns, setTurns] = useState<Turn[]>([])
  const [profile, setProfile] = useState<any>()
  const [name, setName] = useState('')
  const [cart, setCart] = useState<any>()
  const [orders, setOrders] = useState<any[]>([])
  function updateOrder(id: string, status: string) {
    setOrders(prev => prev.map(order => order.id === id ? {...order, status} : order))
  }
  const [rules, setRules] = useState<Record<string, unknown>>({})
  const [input, setInput] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [drawer, setDrawer] = useState('')
  const stop = useRef<AbortController | null>(null)
  const feed = useRef<HTMLDivElement>(null)
  const nearBottom = useRef(true)
  const get = <T,>(url: string, options = {}) =>
    apiRequest<T>(url, options, token!)
  const fail = (e: unknown) =>
    setError(e instanceof Error ? e.message : 'Please reload the conversation.')
  async function refresh() {
    const [list, live, recent] = await Promise.all([
      get<Thread[]>(root),
      get('/api/cart'),
      get<any>('/api/orders'),
    ])
    setThreads(list)
    setCart(live)
    setOrders(recent.items)
  }
  useEffect(() => {
    refresh().catch(fail)
    get('/api/profile').then(setProfile).catch(fail)
    get<any>('/api/auth/me')
      .then((u) => setName(u.full_name.split(' ')[0]))
      .catch(fail)
    return () => stop.current?.abort()
  }, [])
  useEffect(() => {
    if (feed.current && nearBottom.current)
      feed.current.scrollTop = feed.current.scrollHeight
  }, [turns])
  async function open(thread?: Thread) {
    if (busy) return
    setDrawer('')
    setBusy(true)
    setError('')
    setInput('')
    try {
      const data =
        thread && (await get<HistoryResponse>(root + '/' + thread.id))
      setActive(data)
      setTurns(data?.turns || [])
      setRules(data?.constraints || {})
      await refresh()
    } catch (e) {
      fail(e)
    } finally {
      setBusy(false)
    }
  }
  async function send(message: string, nonce?: string) {
    if (busy || (!message.trim() && !nonce)) return
    setBusy(true)
    setDrawer('')
    setError('')
    setInput('')
    const controller = new AbortController()
    if (!nonce && !/confirm|place.*order/i.test(message))
      stop.current = controller
    const id = crypto.randomUUID()
    try {
      const current = active || (await get<Thread>(root, { method: 'POST' }))
      setActive(current)
      const response = await fetch(
        API_BASE_URL +
          root +
          '/' +
          current.id +
          (nonce ? '/confirm' : '/messages'),
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            Authorization: 'Bearer ' + token,
          },
          body: JSON.stringify({
            message,
            nonce,
            version: current.version,
            turn_id: id,
          }),
          signal: controller.signal,
        },
      )
      if (!response.ok || !response.body)
        throw Error(
          (await response.json()).detail || 'Reload history to continue.',
        )
      setTurns((prev) => [
        ...prev,
        {
          id,
          message: message || 'Confirm order',
          events: [],
          finished: false,
        },
      ])
      const reader = response.body
        .pipeThrough(new TextDecoderStream())
        .getReader()
      let buffer = '',
        done = false
      while (true) {
        const chunk = await reader.read()
        if (chunk.done) break
        const frames = (buffer + chunk.value).split('\n\n')
        buffer = frames.pop()!
        for (const frame of frames) {
          if (!frame.startsWith('data: ')) continue
          const event = JSON.parse(frame.slice(6))
          if (event.turn_id !== id) continue
          if (event.type === 'message_start')
            setActive({ ...current, version: event.version })
          if (event.cart) setCart(event.cart)
          if (event.constraints) setRules(event.constraints)
          if (event.type === 'message_done') done = true
          setTurns((prev) =>
            prev.map((t) =>
              t.id === id
                ? {
                    ...t,
                    events: [...t.events, event],
                    finished: event.type === 'message_done',
                  }
                : t,
            ),
          )
        }
      }
      if (!done)
        throw Error('Stream interrupted. Reload history to check the outcome.')
    } catch (e) {
      if (controller.signal.aborted)
        setError('Stopped. Reload history to check completed actions.')
      else fail(e)
    } finally {
      stop.current = null
      await refresh().catch(fail)
      setBusy(false)
    }
  }
  const budget = Number(rules.budget || profile?.default_budget || 0)
  return (
    <main
      className="genie"
      onKeyDown={(e) => {
        if (e.key === 'Escape') setDrawer('')
      }}
    >
      {drawer && (
        <button
          className="veil"
          aria-label="Close panel"
          onClick={() => setDrawer('')}
        />
      )}
      <aside className={'threads ' + (drawer === 'history' ? 'shown' : '')}>
        <div className="story-brand">
          <Sparkles /> Twiggy Genie
        </div>
        <button disabled={busy} className="new" onClick={() => open()}>
          <Plus size={18} /> New conversation
        </button>
        <Link to="/discover">Explore restaurants</Link>
        <Link to="/onboarding">Preferences</Link>
        <small>RECENT CHATS</small>
        <nav>
          {threads.map((t) => (
            <button
              disabled={busy}
              key={t.id}
              aria-current={active?.id === t.id}
              onClick={() => open(t)}
            >
              {t.title}
            </button>
          ))}
        </nav>
        <button onClick={logout}>Log out</button>
      </aside>
      <section className="dialogue">
        <header>
          <button
            className="mobile"
            aria-label="History"
            onClick={() => setDrawer('history')}
          >
            <History />
          </button>
          <strong>
            Genie <span>✦</span>
          </strong>
          <small>
            {profile?.city} · {profile?.diet}
          </small>
          <button className="mobile" onClick={() => setDrawer('cart')}>
            <ShoppingBag size={17} /> ₹{cart?.total || 0}
          </button>
        </header>
        <div
          className="feed"
          ref={feed}
          aria-live="polite"
          onScroll={(event) => {
            const node = event.currentTarget
            nearBottom.current =
              node.scrollHeight - node.scrollTop - node.clientHeight < 80
          }}
        >
          {!turns.length && (
            <div className="welcome">
              <Sparkles size={35} />
              <h1>
                Hi {name || 'there'},<br />
                what sounds good?
              </h1>
              <p>
                Tell me what you’re craving, how much to spend or when you’d
                like it delivered.
              </p>
              {!active && !cart?.items?.length && (
                <Suggestions token={token!} disabled={busy} choose={send} />
              )}
              <div>
                {[
                  ...starters,
                  ...(orders.length ? ['Track my latest order'] : []),
                ].map((s) => (
                  <button disabled={busy} key={s} onClick={() => send(s)}>
                    {s} ↗
                  </button>
                ))}
              </div>
            </div>
          )}
          {turns.map((t, index) => {
            const text = t.events
              .filter((e) => e.type === 'text_delta')
              .map((e) => e.delta)
              .join('')
            const actions = t.events.filter((e) => e.type === 'tool_result')
            const starts = t.events.filter((e) => e.type === 'tool_start')
            return (
              <article key={t.id}>
                <p className="mine">{t.message}</p>
                <b className="by">
                  <Sparkles size={15} /> Genie
                </b>
                {starts.map((a, i) => {
                  const r = actions[i]
                  return (
                    <details key={i}>
                      <summary>
                        {a.label} ·{' '}
                        {r
                          ? r.status + ' · ' + r.duration_ms + ' ms'
                          : t.finished
                            ? 'Interrupted'
                            : 'Running...'}
                      </summary>
                      <code>
                        {a.name} {JSON.stringify(a.arguments)} ·{' '}
                        {JSON.stringify(r?.summary)} {r?.error_code}
                      </code>
                    </details>
                  )
                })}
                {text && <p className="response">{text}</p>}
                {t.events.map((e, i) => {
                  if (e.type === 'cart_change')
                    return <p key={i}>Cart updated - Rs. {e.total}</p>
                  if (e.type === 'error')
                    return (
                      <p className="form-error" key={i}>
                        {e.message}
                      </p>
                    )
                  if (e.question && !text.includes(e.question))
                    return <p key={i}>{e.question}</p>
                  if (e.type === 'recommendations')
                    return (
                      <div key={i}>
                        {e.items.map((d: any) => (
                          <button
                            className="meal"
                            key={d.dish_id}
                            disabled={busy}
                            onClick={() =>
                              send('Add dish ' + d.dish_id + ' and preview')
                            }
                          >
                            <strong>
                              {d.name} · ₹{d.price}
                            </strong>
                            <small>
                              {d.restaurant} · {d.estimated_delivery_minutes}{' '}
                              min · Spice {d.spice_level}/5
                            </small>
                            <small>
                              Declared allergens ·{' '}
                              {d.declared_allergens.join(', ') || 'None listed'}{' '}
                              · Add +
                            </small>
                          </button>
                        ))}
                      </div>
                    )
                  if (e.preview) {
                    const p = e.preview
                    return (
                      <section className="review" key={i}>
                        <strong>
                          {e.stage === 'REVIEW'
                            ? 'Review order'
                            : e.stage === 'HIGH_VALUE'
                              ? 'Additional approval above ₹2,000'
                              : 'Approve budget overrun'}
                        </strong>
                        <p>
                          {p.restaurant.name} ·{' '}
                          {p.simulated_delivery_eta_minutes} min
                        </p>
                        {p.items.map((d: any) => (
                          <div key={d.dish_id}>
                            {d.quantity} × {d.name} · ₹
                            {d.unit_price * d.quantity}
                          </div>
                        ))}
                        <p>
                          Total ₹{p.total} · Default ₹{p.default_budget.amount}
                        </p>
                        <small>
                          {p.restaurant.city} · Expires{' '}
                          {new Date(p.expires_at).toLocaleTimeString()}
                        </small>
                        {index === turns.length - 1 && t.finished && (
                          <button
                            disabled={busy}
                            onClick={() => send('', e.nonce)}
                          >
                            {e.stage === 'REVIEW'
                              ? 'Confirm order'
                              : 'Approve and continue'}{' '}
                            · ₹{p.total}
                          </button>
                        )}
                      </section>
                    )
                  }
                  if (e.order)
                    return (
                      <section className="review" key={i}>
                        <strong>
                          Order · ₹
                          {e.order.total ?? '-'}
                        </strong>
                        <p>{e.order.order_id}</p>
                        <Timeline token={token!} id={e.order.order_id || e.order.id}
                          initial={e.order.status} update={updateOrder} />
                        <button
                          disabled={busy}
                          onClick={() =>
                            send('Track order ' + e.order.order_id)
                          }
                        >
                          Track order
                        </button>
                      </section>
                    )
                })}
                {!t.finished && (
                  <small>
                    {busy ? 'Working...' : 'Reload history to check this turn.'}
                  </small>
                )}
              </article>
            )
          })}
        </div>
        <footer>
          {error && (
            <div role="alert">
              {error}{' '}
              <button disabled={busy} onClick={() => open(active)}>
                Reload
              </button>
            </div>
          )}
          <div className="chips">
            {Object.entries(rules)
              .filter(([, v]) => String(v))
              .map(([k, v]) => (
                <small key={k}>
                  {k.replaceAll('_', ' ')} · {String(v)}
                </small>
              ))}
          </div>
          <Voice key={active?.id} edit={setInput} busy={busy}
            answer={turns.at(-1)?.events.filter(e=>e.type==='text_delta').map(e=>e.delta).join('') || ''} />
          <form
            onSubmit={(e) => {
              e.preventDefault()
              send(input)
            }}
          >
            <input
              aria-label="Message Genie"
              maxLength={1600}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask Genie for a meal..."
            />
            {busy && stop.current ? (
              <button
                type="button"
                aria-label="Stop generation"
                onClick={() => stop.current?.abort()}
              >
                <Square size={16} />
              </button>
            ) : (
              <button disabled={busy || !input.trim()} aria-label="Send">
                <ArrowUp />
              </button>
            )}
          </form>
          <small>
            AI suggestions · Check the verified preview before ordering.
          </small>
        </footer>
      </section>
      <aside className={'basket ' + (drawer === 'cart' ? 'shown' : '')}>
        <button
          className="mobile"
          aria-label="Close cart"
          onClick={() => setDrawer('')}
        >
          <X />
        </button>
        <h2>Live cart</h2>
        {cart?.items.length > 0 && (
          <button disabled={busy} onClick={() => send('Clear my cart')}>
            Clear cart
          </button>
        )}
        {!cart ? (
          <p>Loading...</p>
        ) : !cart.items.length ? (
          <p>Your selections will appear here.</p>
        ) : (
          cart.items.map((d: any) => (
            <div className="cart-line" key={d.dish_id}>
              <strong>{d.name}</strong>
              <div className="quantity">
                <button
                  disabled={busy}
                  aria-label={'Decrease ' + d.name}
                  onClick={() =>
                    send(
                      d.quantity === 1
                        ? 'Remove ' + d.dish_id
                        : 'Set quantity to ' +
                            (d.quantity - 1) +
                            ' for ' +
                            d.dish_id,
                    )
                  }
                >
                  −
                </button>
                {d.quantity}
                <button
                  disabled={busy}
                  aria-label={'Increase ' + d.name}
                  onClick={() =>
                    send(
                      'Set quantity to ' +
                        (d.quantity + 1) +
                        ' for ' +
                        d.dish_id,
                    )
                  }
                >
                  +
                </button>{' '}
                ₹{d.unit_price * d.quantity}
              </div>
            </div>
          ))
        )}
        <div className="cart-total">
          <strong>₹{cart?.total || 0}</strong> of ₹{budget}
        </div>
        <progress
          aria-label="Budget used"
          max={budget || 1}
          value={cart?.total || 0}
        />
        <button
          className="checkout"
          disabled={busy || !cart?.items.length}
          onClick={() => send('Review order')}
        >
          Review order
        </button>
        <div className="passport valid">
          <strong>
            <ShieldCheck size={17} /> Safety Passport
          </strong>
          <span>
            {profile?.diet} ·{' '}
            {profile?.allergens?.length
              ? 'Exclude ' + profile.allergens.join(', ')
              : 'No profile exclusions'}
          </span>
          <span>
            {cart?.safety_passport?.checks
              ?.map((c: any) => c.code)
              .join(', ') ||
              (cart?.items.length && cart?.safety_passport?.valid
                ? 'Cart checks passed'
                : '')}
          </span>
          <small>Checks cover declared dataset allergens only.</small>
        </div>
        <h3>Orders</h3>
        {orders.length === 0 && <small>No previous orders</small>}
        {orders.map((o) => (
          <button
            key={o.id}
            disabled={busy}
            onClick={() => send('Track order ' + o.id)}
          >
            {o.status} · ₹{o.total} ↗
          </button>
        ))}
      </aside>
    </main>
  )
}
