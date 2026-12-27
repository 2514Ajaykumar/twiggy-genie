import { useEffect, useState, type FormEvent } from 'react'
import { Navigate, Route, Routes, useNavigate } from 'react-router-dom'
import { Check, Eye, EyeOff, MapPin, ShieldCheck, ShoppingBag, Sparkles, UserRound } from 'lucide-react'
import Genie from './Genie'
import { ApiError, apiRequest } from './api'
import { AuthProvider, useAuth } from './auth'

const allergens = ['dairy', 'egg', 'gluten', 'peanut', 'shellfish', 'soy', 'tree nut']
const diets = [
  { id: 'veg', label: 'Vegetarian', detail: 'Vegetarian dishes' },
  { id: 'jain', label: 'Jain', detail: 'Veg dishes marked Jain-friendly' },
  { id: 'eggetarian', label: 'Eggetarian', detail: 'Vegetarian and egg dishes' },
  { id: 'nonveg', label: 'Non-vegetarian', detail: 'All dish categories' },
]
const cities = ['Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Chennai', 'Pune']

type Profile = {
  city: string
  delivery_address: string
  latitude: number
  longitude: number
  diet: string
  allergens: string[]
  default_budget: number
  approximate_location: boolean
  profile_version: number
}

function LandingPage() {
  const navigate = useNavigate()
  return (
    <main className="landing">
      <nav className="landing-nav" aria-label="Primary">
        <button type="button" className="landing-brand" onClick={() => navigate('/')}>
          <span className="brand-icon"><Sparkles size={18} /></span>
          Twiggy Genie
        </button>
        <div>
          <button type="button" className="landing-signin" onClick={() => navigate('/login')}>Sign in</button>
          <button type="button" className="primary-button" onClick={() => navigate('/signup')}>Get started</button>
        </div>
      </nav>

      <section className="landing-hero">
        <div className="landing-copy">
          <p className="eyebrow">Intelligence in every order</p>
          <h1>Your cravings.<br /><em>Your rules.</em><br />Your Genie.</h1>
          <p className="landing-lede">Tell Genie what you want, your budget and dietary preferences. Discover matching meals, customize your cart and review every order.</p>
          <div className="landing-actions">
            <button type="button" className="primary-button" onClick={() => navigate('/signup')}>Start ordering <span aria-hidden="true">→</span></button>
            <button type="button" className="secondary-button" onClick={() => navigate('/login')}>Sign in</button>
          </div>
          <div className="landing-proof"><ShieldCheck size={18} /> Real safety checks · No simulated recommendations</div>
        </div>
        <div className="landing-visual" aria-label="Twitty Genie meal discovery preview">
          <div className="visual-card visual-main">
            <div className="visual-orb"><Sparkles size={23} /></div>
            <p>Genie found 4 matches</p>
            <strong>Vegetarian dinner under ₹500</strong>
            <div className="visual-meal"><span>Paneer bowl</span><b>₹248</b></div>
            <div className="visual-meal"><span>Vegetable biryani</span><b>₹290</b></div>
          </div>
          <div className="visual-card visual-passport">
            <ShieldCheck size={20} />
            <div><strong>Safety Passport</strong><small>Diet and declared allergens checked</small></div>
          </div>
        </div>
      </section>

      <section className="landing-features" aria-label="Product features">
        <article><span>01</span><h2>Ask naturally</h2><p>Use everyday language to describe cuisine, budget, timing and dietary preferences.</p></article>
        <article><span>02</span><h2>Stay in control</h2><p>Review every cart, preview, approval and order before simulated placement.</p></article>
        <article><span>03</span><h2>See the checks</h2><p>The Safety Passport shows actual backend diet, allergen and budget validation.</p></article>
      </section>
      <footer className="landing-footer">
        <strong><Sparkles size={16} /> Twiggy Genie</strong>
        <span>Simulated food commerce experience · Declared-allergen checks only</span>
      </footer>
    </main>
  )
}

function AuthLayout({ children, mode }: { children: React.ReactNode; mode: 'login' | 'signup' }) {
  const navigate = useNavigate()
  return (
    <main className="auth-shell">
      <section className="auth-story" aria-label="Twiggy Genie introduction">
        <div className="story-brand"><Sparkles size={20} /> Twiggy Genie</div>
        <div>
          <p className="story-kicker">Intelligent food ordering</p>
          <h1>Good taste,<br />thoughtfully chosen.</h1>
          <p className="story-copy">Your dietary preferences and order constraints stay clear from discovery through checkout.</p>
        </div>
        <div className="story-safety"><Check size={16} /> Preference-aware ordering</div>
      </section>
      <section className="auth-panel">
        <div className="auth-card">
          <div className="mobile-brand"><Sparkles size={18} /> Twiggy Genie</div>
          <p className="eyebrow">{mode === 'login' ? 'Welcome back' : 'Create your account'}</p>
          <h2>{mode === 'login' ? 'Sign in to Genie' : 'Join Twiggy Genie'}</h2>
          {children}
          <p className="auth-switch">
            {mode === 'login' ? 'New to Twiggy?' : 'Already have an account?'}
            <button type="button" onClick={() => navigate(mode === 'login' ? '/signup' : '/login')}>
              {mode === 'login' ? 'Create account' : 'Sign in'}
            </button>
          </p>
        </div>
      </section>
    </main>
  )
}

function PasswordField({ value, onChange, label = 'Password' }: { value: string; onChange: (value: string) => void; label?: string }) {
  const [visible, setVisible] = useState(false)
  return (
    <label className="field">
      <span>{label}</span>
      <div className="password-wrap">
        <input type={visible ? 'text' : 'password'} value={value} onChange={(event) => onChange(event.target.value)} autoComplete={label === 'Password' ? 'current-password' : 'new-password'} minLength={8} required />
        <button type="button" aria-label={visible ? 'Hide password' : 'Show password'} onClick={() => setVisible(!visible)}>
          {visible ? <EyeOff size={18} /> : <Eye size={18} />}
        </button>
      </div>
    </label>
  )
}

function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setLoading(true)
    setError('')
    try {
      await login(email, password)
      navigate('/app')
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Unable to sign in.')
    } finally {
      setLoading(false)
    }
  }
  return (
    <AuthLayout mode="login">
      <form className="auth-form" onSubmit={submit}>
        <label className="field"><span>Email address</span><input type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" required /></label>
        <PasswordField value={password} onChange={setPassword} />
        {error && <p className="form-error" role="alert">{error}</p>}
        <button className="primary-button" disabled={loading} type="submit">{loading ? 'Signing in...' : 'Sign in'}</button>
      </form>
    </AuthLayout>
  )
}

function SignupPage() {
  const { signup } = useAuth()
  const navigate = useNavigate()
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setLoading(true)
    setError('')
    try {
      await signup(fullName, email, password)
      navigate('/onboarding')
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Unable to create account.')
    } finally {
      setLoading(false)
    }
  }
  return (
    <AuthLayout mode="signup">
      <form className="auth-form" onSubmit={submit}>
        <label className="field"><span>Full name</span><input value={fullName} onChange={(e) => setFullName(e.target.value)} autoComplete="name" minLength={2} required /></label>
        <label className="field"><span>Email address</span><input type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" required /></label>
        <PasswordField value={password} onChange={setPassword} label="Create password" />
        {error && <p className="form-error" role="alert">{error}</p>}
        <button className="primary-button" disabled={loading} type="submit">{loading ? 'Creating account...' : 'Create account'}</button>
      </form>
    </AuthLayout>
  )
}

function Protected({ children }: { children: React.ReactNode }) {
  const { token } = useAuth()
  return token ? <>{children}</> : <Navigate to="/login" replace />
}

function OnboardingPage() {
  const { token } = useAuth()
  const navigate = useNavigate()
  const [step, setStep] = useState(1)
  const [city, setCity] = useState('Bengaluru')
  const [address, setAddress] = useState('')
  const [diet, setDiet] = useState('veg')
  const [selectedAllergens, setSelectedAllergens] = useState<string[]>([])
  const [budget, setBudget] = useState(500)
  const [error, setError] = useState('')
  const [complete, setComplete] = useState(false)
  const [loading, setLoading] = useState(false)

  const save = async () => {
    if (!token) return
    setLoading(true)
    setError('')
    try {
      await apiRequest('/api/profile', {
        method: 'PATCH',
        body: JSON.stringify({
          city,
          delivery_address: address,
          diet,
          allergens: selectedAllergens,
          default_budget: budget,
        }),
      }, token)
      setComplete(true)
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Unable to save preferences.')
    } finally {
      setLoading(false)
    }
  }

  if (complete) {
    return (
      <main className="onboarding-shell">
        <section className="completion-card">
          <div className="completion-icon"><Check size={28} /></div>
          <p className="eyebrow">Profile complete</p>
          <h1>Your Genie is ready.</h1>
          <p>Your city, dietary preferences, allergens, and budget are saved.</p>
          <button className="primary-button" onClick={() => navigate('/app')}>Open Genie</button>
        </section>
      </main>
    )
  }

  return (
    <main className="onboarding-shell">
      <section className="onboarding-card">
        <header className="onboarding-header">
          <div className="mobile-brand"><Sparkles size={18} /> Twiggy Genie</div>
          <div className="step-count">Step {step} of 3</div>
        </header>
        <div className="progress-track"><span style={{ width: `${step * 33.333}%` }} /></div>
        {step === 1 && (
          <div className="step-content">
            <p className="eyebrow">Location</p>
            <h1>Where should Genie deliver?</h1>
            <label className="field"><span>City</span><select value={city} onChange={(e) => setCity(e.target.value)}>{cities.map((item) => <option key={item}>{item}</option>)}</select></label>
            <label className="field"><span><MapPin size={15} /> Delivery address</span><textarea value={address} onChange={(e) => setAddress(e.target.value)} placeholder="Apartment, street, landmark" minLength={3} maxLength={500} required /></label>
          </div>
        )}
        {step === 2 && (
          <div className="step-content">
            <p className="eyebrow">Preferences</p>
            <h1>Choose how you like to eat.</h1>
            <div className="diet-grid">
              {diets.map((item) => (
                <button type="button" key={item.id} className={diet === item.id ? 'diet-card active' : 'diet-card'} onClick={() => setDiet(item.id)}>
                  <span>{item.label}</span><small>{item.detail}</small>
                </button>
              ))}
            </div>
            <fieldset className="allergen-list">
              <legend>Declared allergens to avoid</legend>
              {allergens.map((item) => (
                <label key={item}>
                  <input type="checkbox" checked={selectedAllergens.includes(item)} onChange={(event) => setSelectedAllergens((current) => event.target.checked ? [...current, item] : current.filter((value) => value !== item))} />
                  <span>{item}</span>
                </label>
              ))}
            </fieldset>
          </div>
        )}
        {step === 3 && (
          <div className="step-content">
            <p className="eyebrow">Budget</p>
            <h1>Set a comfortable default.</h1>
            <label className="budget-value"><span>Rs.</span><input type="number" min={1} max={100000} value={budget} onChange={(e) => setBudget(Number(e.target.value))} /></label>
            <input className="budget-slider" type="range" min={100} max={5000} step={50} value={budget} onChange={(e) => setBudget(Number(e.target.value))} />
            <div className="review-grid">
              <div><small>City</small><strong>{city}</strong></div>
              <div><small>Diet</small><strong>{diets.find((item) => item.id === diet)?.label}</strong></div>
              <div><small>Allergens</small><strong>{selectedAllergens.length ? selectedAllergens.join(', ') : 'None selected'}</strong></div>
            </div>
          </div>
        )}
        {error && <p className="form-error" role="alert">{error}</p>}
        <footer className="onboarding-actions">
          {step > 1 && <button type="button" className="secondary-button" onClick={() => setStep(step - 1)}>Back</button>}
          {step < 3
            ? <button type="button" className="primary-button" disabled={step === 1 && address.trim().length < 3} onClick={() => setStep(step + 1)}>Continue</button>
            : <button type="button" className="primary-button" disabled={loading} onClick={save}>{loading ? 'Saving...' : 'Save preferences'}</button>}
        </footer>
      </section>
    </main>
  )
}

function PreferencesPage() {
  const { token } = useAuth()
  const navigate = useNavigate()
  const [profile, setProfile] = useState<Profile | null>(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [saved, setSaved] = useState(false)

  useEffect(() => {
    if (!token) return
    apiRequest<Profile>('/api/profile', {}, token)
      .then(setProfile)
      .catch((caught) => setError(caught instanceof ApiError ? caught.message : 'Unable to load preferences.'))
      .finally(() => setLoading(false))
  }, [token])

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    if (!token || !profile) return
    setSaving(true)
    setSaved(false)
    setError('')
    try {
      const next = await apiRequest<Profile>('/api/profile', {
        method: 'PATCH',
        body: JSON.stringify(profile),
      }, token)
      setProfile(next)
      setSaved(true)
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Unable to save preferences.')
    } finally {
      setSaving(false)
    }
  }

  if (!profile) {
    return <main className="preferences-page"><p role="status">{loading ? 'Loading preferences...' : error}</p></main>
  }

  return (
    <main className="preferences-page">
      <header className="preferences-header">
        <button type="button" className="secondary-button" onClick={() => navigate('/app')}>Back to Genie</button>
        <div><p className="eyebrow">Preferences</p><h1>Your ordering profile</h1></div>
      </header>
      <form className="preferences-card" onSubmit={submit}>
        {error && <p className="form-error" role="alert">{error}</p>}
        {saved && <p className="save-success" role="status"><Check size={16} /> Preferences saved</p>}
        <label className="field"><span>City</span><select value={profile.city} onChange={(event) => setProfile({ ...profile, city: event.target.value })}>{cities.map((city) => <option key={city}>{city}</option>)}</select></label>
        <label className="field"><span>Delivery address</span><input value={profile.delivery_address} onChange={(event) => setProfile({ ...profile, delivery_address: event.target.value })} minLength={3} maxLength={500} /></label>
        <fieldset className="preference-diets">
          <legend>Diet</legend>
          {diets.map((diet) => (
            <label key={diet.id} className={profile.diet === diet.id ? 'active' : ''}>
              <input type="radio" name="diet" checked={profile.diet === diet.id} onChange={() => setProfile({ ...profile, diet: diet.id })} />
              <span>{diet.label}</span>
            </label>
          ))}
        </fieldset>
        <fieldset className="allergen-list">
          <legend>Declared allergens to avoid</legend>
          {allergens.map((allergen) => (
            <label key={allergen}>
              <input type="checkbox" checked={profile.allergens.includes(allergen)} onChange={(event) => setProfile({ ...profile, allergens: event.target.checked ? [...profile.allergens, allergen] : profile.allergens.filter((value) => value !== allergen) })} />
              <span>{allergen}</span>
            </label>
          ))}
        </fieldset>
        <label className="field"><span>Default budget (Rs.)</span><input type="number" min={1} max={100000} value={profile.default_budget} onChange={(event) => setProfile({ ...profile, default_budget: Number(event.target.value) })} /></label>
        <button type="submit" className="primary-button" disabled={saving}>{saving ? 'Saving...' : 'Save preferences'}</button>
      </form>
    </main>
  )
}

function OrdersPage() {
  const { token } = useAuth()
  const navigate = useNavigate()
  const [orders, setOrders] = useState<Array<{ id: string; status: string; total: number; restaurant_id: string; estimated_delivery_minutes: number }>>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!token) return
    apiRequest<{ items: typeof orders }>('/api/orders', {}, token)
      .then((result) => setOrders(result.items))
      .catch((caught) => setError(caught instanceof ApiError ? caught.message : 'Unable to load orders.'))
      .finally(() => setLoading(false))
  }, [token])

  return (
    <main className="orders-page">
      <header className="preferences-header">
        <button type="button" className="secondary-button" onClick={() => navigate('/app')}>Back to Genie</button>
        <div><p className="eyebrow">Orders</p><h1>Order history</h1></div>
      </header>
      {loading ? <p role="status">Loading orders...</p> : error ? <p className="form-error" role="alert">{error}</p> : orders.length === 0 ? (
        <div className="empty-state"><ShoppingBag size={28} /><h2>No orders yet</h2><p>Placed simulated orders will appear here.</p></div>
      ) : (
        <div className="order-list">
          {orders.map((order) => (
            <article key={order.id}>
              <div><small>{order.status}</small><h2>Rs. {order.total}</h2></div>
              <p>{order.restaurant_id} · {order.estimated_delivery_minutes} min simulated ETA</p>
              <code>{order.id}</code>
              <button type="button" className="secondary-button" onClick={() => { sessionStorage.setItem('twiggy_track_order', order.id); navigate('/app') }}>Track in Genie</button>
            </article>
          ))}
        </div>
      )}
    </main>
  )
}

function AppShell() {
  const { token, logout } = useAuth()
  const navigate = useNavigate()
  const [profile, setProfile] = useState<Profile | null>(null)
  const [userName, setUserName] = useState('Your profile')
  const [search, setSearch] = useState('')
  const [cuisine, setCuisine] = useState('')
  const [maxPrice, setMaxPrice] = useState(500)
  const [minRating, setMinRating] = useState(0)
  const [dishes, setDishes] = useState<Array<{ id: string; name: string; restaurant_name: string; price: number; allergens: string[]; veg_type: string; spice_level: number }>>([])
  const [cart, setCart] = useState<any>(null)
  const [orders, setOrders] = useState<Array<{ id: string; status: string; total: number }>>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [preview, setPreview] = useState<any>(null)
  const [approvalChallenge, setApprovalChallenge] = useState<any>(null)
  const [placing, setPlacing] = useState(false)
  const [placedOrder, setPlacedOrder] = useState<any>(null)
  const [secondsLeft, setSecondsLeft] = useState(0)

  useEffect(() => {
    if (!token) return
    Promise.all([
      apiRequest<Profile>('/api/profile', {}, token),
      apiRequest<{ full_name: string }>('/api/auth/me', {}, token),
      apiRequest<{ items: typeof dishes }>(`/api/dishes/search?page_size=12${search ? `&name=${encodeURIComponent(search)}` : ''}${cuisine ? `&cuisine=${encodeURIComponent(cuisine)}` : ''}&max_price=${maxPrice}&min_rating=${minRating}`, {}, token),
      apiRequest<any>('/api/cart', {}, token),
      apiRequest<{ items: typeof orders }>('/api/orders', {}, token),
    ]).then(([profileResult, userResult, dishResult, cartResult, orderResult]) => {
      setProfile(profileResult)
      setUserName(userResult.full_name)
      setDishes(dishResult.items)
      setCart(cartResult)
      setOrders(orderResult.items)
    }).catch((caught) => setError(caught instanceof ApiError ? caught.message : 'Unable to load commerce data.'))
      .finally(() => setLoading(false))
  }, [token, search, cuisine, maxPrice, minRating])

  const addDish = async (dishId: string) => {
    if (!token) return
    try {
      const nextCart = await apiRequest<any>('/api/cart/items', { method: 'POST', body: JSON.stringify({ dish_id: dishId, quantity: 1 }) }, token)
      setCart(nextCart)
      setError('')
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Unable to add dish.')
    }
  }

  const changeQuantity = async (dishId: string, quantity: number) => {
    if (!token) return
    try {
      const nextCart = await apiRequest<any>(`/api/cart/items/${dishId}`, { method: 'PATCH', body: JSON.stringify({ quantity }) }, token)
      setCart(nextCart)
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Unable to update cart.')
    }
  }

  const removeDish = async (dishId: string) => {
    if (!token) return
    const nextCart = await apiRequest<any>(`/api/cart/items/${dishId}`, { method: 'DELETE' }, token)
    setCart(nextCart)
  }

  const clearCart = async () => {
    if (!token) return
    const nextCart = await apiRequest<any>('/api/cart', { method: 'DELETE' }, token)
    setCart(nextCart)
  }

  useEffect(() => {
    if (!preview) return
    const expires = new Date(preview.expires_at).getTime()
    const update = () => setSecondsLeft(Math.max(0, Math.ceil((expires - Date.now()) / 1000)))
    update()
    const timer = window.setInterval(update, 1000)
    return () => window.clearInterval(timer)
  }, [preview])

  const reviewOrder = async () => {
    if (!token) return
    setError('')
    try {
      const nextPreview = await apiRequest<any>('/api/cart/preview', { method: 'POST' }, token)
      setPreview(nextPreview)
      setApprovalChallenge(null)
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Unable to preview checkout.')
    }
  }

  const placeOrder = async () => {
    if (!token || !preview || placing) return
    setPlacing(true)
    setError('')
    try {
      const body: { confirmation_id: string; approval_challenge_id?: string } = {
        confirmation_id: preview.confirmation_id,
      }
      if (approvalChallenge) body.approval_challenge_id = approvalChallenge.approval_challenge_id
      const order = await apiRequest<any>('/api/orders/place', {
        method: 'POST',
        body: JSON.stringify(body),
      }, token)
      setPlacedOrder(order)
      setPreview(null)
      setApprovalChallenge(null)
      setCart({ ...cart, items: [], total: 0, subtotal: 0, cart_version: cart.cart_version + 1 })
    } catch (caught) {
      if (caught instanceof ApiError) {
        try {
          const data = JSON.parse(caught.message)
          setError(data.message || caught.message)
          if (data.approval_challenge_id) setApprovalChallenge(data)
        } catch {
          setError(caught.message)
        }
        if (caught.status === 409) {
          try {
            setError(caught.message)
          } catch {
            setError(caught.message)
          }
        }
      } else {
        setError('Unable to place order.')
      }
    } finally {
      setPlacing(false)
    }
  }

  const approveChallenge = async () => {
    if (!token || !preview || !approvalChallenge) return
    setPlacing(true)
    setError('')
    try {
      await apiRequest('/api/orders/approve', {
        method: 'POST',
        body: JSON.stringify({
          confirmation_id: preview.confirmation_id,
          approval_challenge_id: approvalChallenge.approval_challenge_id,
        }),
      }, token)
      setError('')
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Unable to approve checkout.')
    } finally {
      setPlacing(false)
    }
  }

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  return (
    <main className="app-shell">
      <aside className="sidebar">
        <div className="story-brand"><Sparkles size={20} /> Twiggy Genie</div>
        <nav aria-label="Primary navigation">
          <button className="nav-item" onClick={() => navigate('/app')} type="button"><Sparkles size={18} /> Genie</button>
          <button className="nav-item active" onClick={() => navigate('/discover')} type="button"><ShoppingBag size={18} /> Discover</button>
          <button className="nav-item" type="button" onClick={() => navigate('/orders')}><Check size={18} /> Orders</button>
          <button className="nav-item" type="button" onClick={() => navigate('/preferences')}><UserRound size={18} /> Preferences</button>
        </nav>
        <button type="button" className="logout-button" onClick={handleLogout}>Log out</button>
      </aside>
      <section className="workspace">
        <header className="workspace-header">
          <div><small>Good to see you</small><strong>{userName}</strong></div>
          <div className="location-chip"><MapPin size={16} /> {profile?.city || 'Set location'}</div>
        </header>
        {error && <p className="form-error commerce-error" role="alert">{error}</p>}
        <div className="commerce-grid">
          <section className="discovery">
            <div className="discovery-hero">
              <p className="eyebrow">Find your next meal</p>
              <h1>What does Genie find?</h1>
              <label className="search-box"><span className="sr-only">Search dishes</span><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search dishes in your city" /></label>
              <div className="discovery-filters">
                <label><span>Cuisine</span><select value={cuisine} onChange={(event) => setCuisine(event.target.value)}><option value="">All cuisines</option><option>Indian</option><option>Chinese</option><option>Italian</option><option>South Indian</option><option>Desserts</option></select></label>
                <label><span>Max Rs.</span><input type="number" min={1} max={10000} value={maxPrice} onChange={(event) => setMaxPrice(Number(event.target.value))} /></label>
                <label><span>Minimum rating</span><input type="number" min={0} max={5} step={0.1} value={minRating} onChange={(event) => setMinRating(Number(event.target.value))} /></label>
              </div>
              {profile && <div className="profile-summary"><span>{profile.diet}</span><span>{profile.default_budget} Rs. budget</span><span>{profile.allergens.length} allergies</span></div>}
            </div>
            {loading ? <div className="dish-grid"><div className="dish-skeleton" /><div className="dish-skeleton" /><div className="dish-skeleton" /></div> : dishes.length === 0 ? (
              <div className="empty-state"><ShoppingBag size={28} /><h2>No safe matches found</h2><p>The current diet and allergen constraints did not produce a match.</p></div>
            ) : (
              <div className="dish-grid">
                {dishes.map((dish) => (
                  <article className="dish-card" key={dish.id}>
                    <div className="dish-category">{dish.veg_type === 'veg' ? 'Vegetarian' : dish.veg_type === 'egg' ? 'Egg' : 'Non-vegetarian'}</div>
                    <h2>{dish.name}</h2>
                    <p>{dish.restaurant_name}</p>
                    <div className="dish-meta"><strong>Rs. {dish.price}</strong><span>Spice {dish.spice_level}</span></div>
                    <small>Declared allergens: {dish.allergens.length ? dish.allergens.join(', ') : 'none listed'}</small>
                    <button type="button" className="secondary-button" onClick={() => addDish(dish.id)}>Add to cart</button>
                  </article>
                ))}
              </div>
            )}
          </section>
          <aside className="cart-panel" aria-label="Live cart">
            <div className="cart-heading"><div><small>Live cart</small><strong>{cart?.cart_version ? `Version ${cart.cart_version}` : 'Version 1'}</strong></div>{cart?.items?.length ? <button type="button" onClick={clearCart}>Clear</button> : null}</div>
            {cart?.items?.length ? (
              <>
                {cart.items.map((item: any) => (
                  <div className="cart-line" key={item.dish_id}>
                    <div><strong>{item.name}</strong><small>Rs. {item.unit_price}</small></div>
                    <div className="quantity">
                      <button type="button" aria-label={`Decrease ${item.name}`} onClick={() => changeQuantity(item.dish_id, Math.max(1, item.quantity - 1))}>-</button>
                      <span>{item.quantity}</span>
                      <button type="button" aria-label={`Increase ${item.name}`} onClick={() => changeQuantity(item.dish_id, item.quantity + 1)}>+</button>
                      <button type="button" aria-label={`Remove ${item.name}`} onClick={() => removeDish(item.dish_id)}>Remove</button>
                    </div>
                  </div>
                ))}
                <div className="cart-total"><span>Total</span><strong>Rs. {cart.total}</strong></div>
                <p className="eta">Simulated ETA: {cart.estimated_delivery_minutes} min</p>
                <div className={cart.safety_passport.valid ? 'passport valid' : 'passport'}>
                  <strong>Safety Passport</strong>
                  <span>{cart.safety_passport.valid ? 'Backend checks passed' : cart.safety_passport.checks.map((check: any) => check.code).join(', ')}</span>
                </div>
                <button type="button" className="primary-button" onClick={reviewOrder}>Review order</button>
              </>
            ) : <div className="empty-cart"><ShoppingBag size={24} /><p>Your cart is empty.</p></div>}
          </aside>
        </div>
        {orders.length > 0 && <section className="order-strip"><strong>Recent orders</strong>{orders.slice(0, 3).map((order) => <span key={order.id}>{order.status} - Rs. {order.total}</span>)}</section>}
        {preview && (
          <div className="checkout-overlay" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setPreview(null) }}>
            <section className="checkout-modal" role="dialog" aria-modal="true" aria-labelledby="checkout-title">
              <header className="checkout-header">
                <div><p className="eyebrow">Secure checkout</p><h2 id="checkout-title">Review your order</h2></div>
                <button type="button" aria-label="Close checkout" onClick={() => setPreview(null)}>Close</button>
              </header>
              <div className="checkout-content">
                <div className="checkout-summary">
                  <strong>{preview.restaurant.name}</strong>
                  {preview.items.map((item: any) => <div className="checkout-line" key={item.dish_id}><span>{item.quantity} x {item.name}</span><strong>Rs. {item.unit_price * item.quantity}</strong></div>)}
                  <div className="checkout-total"><span>Total</span><strong>Rs. {preview.total}</strong></div>
                  <p>Delivery: {preview.delivery_address}</p>
                  <p>Simulated ETA: {preview.simulated_delivery_eta_minutes} minutes</p>
                </div>
                <aside className="checkout-passport">
                  <div className="passport valid"><strong>Safety Passport</strong><span>Backend checks passed</span></div>
                  {preview.default_budget.status === 'APPROVAL_REQUIRED' && <p className="approval-note">This exceeds the default budget by Rs. {preview.default_budget.overrun_amount}. Approval is required.</p>}
                  {preview.additional_confirmation.required && <p className="approval-note">This order is above Rs.2000 and requires separate confirmation.</p>}
                  <p className="countdown">Expires in {secondsLeft}s</p>
                </aside>
              </div>
              {approvalChallenge && (
                <div className="approval-screen">
                  <strong>{approvalChallenge.approval_type === 'HIGH_VALUE' ? 'Additional confirmation required' : 'Default budget approval required'}</strong>
                  <p>Confirm this snapshot explicitly before placement.</p>
                  <button type="button" className="secondary-button" disabled={placing} onClick={approveChallenge}>Approve this checkout</button>
                </div>
              )}
              <footer className="checkout-actions">
                <button type="button" className="secondary-button" onClick={reviewOrder} disabled={placing}>Refresh preview</button>
                <button type="button" className="primary-button" onClick={placeOrder} disabled={placing || secondsLeft === 0}>{placing ? 'Placing...' : 'Confirm and place order'}</button>
              </footer>
            </section>
          </div>
        )}
        {placedOrder && (
          <div className="checkout-overlay" role="presentation">
            <section className="checkout-modal success-modal" role="dialog" aria-modal="true" aria-labelledby="success-title">
              <div className="completion-icon"><Check size={28} /></div>
              <p className="eyebrow">Simulated order confirmed</p>
              <h2 id="success-title">Order {placedOrder.order_id}</h2>
              <p>Status: {placedOrder.status} - Rs. {placedOrder.total}</p>
              <button type="button" className="primary-button" onClick={() => { setPlacedOrder(null); navigate('/app') }}>Track order</button>
              <button type="button" className="secondary-button" onClick={() => setPlacedOrder(null)}>Close</button>
            </section>
          </div>
        )}
      </section>
    </main>
  )
}

function AppRoutes() {
  const { token } = useAuth()
  return (
    <Routes>
      <Route path="/" element={token ? <Navigate to="/app" replace /> : <LandingPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/signup" element={<SignupPage />} />
      <Route path="/onboarding" element={<Protected><OnboardingPage /></Protected>} />
      <Route path="/app" element={<Protected><Genie /></Protected>} />
      <Route path="/discover" element={<Protected><AppShell /></Protected>} />
      <Route path="/preferences" element={<Protected><PreferencesPage /></Protected>} />
      <Route path="/orders" element={<Protected><OrdersPage /></Protected>} />
    </Routes>
  )
}

export default function App() {
  return <AuthProvider><AppRoutes /></AuthProvider>
}
