import { createContext, useContext, useState, type ReactNode } from 'react'
import { apiRequest } from './api'

type AuthContextValue = {
  token: string | null
  login: (email: string, password: string) => Promise<void>
  signup: (fullName: string, email: string, password: string) => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() => sessionStorage.getItem('twiggy_token'))

  const saveToken = (nextToken: string) => {
    sessionStorage.setItem('twiggy_token', nextToken)
    setToken(nextToken)
  }

  const login = async (email: string, password: string) => {
    const result = await apiRequest<{ token: string }>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    })
    saveToken(result.token)
  }

  const signup = async (fullName: string, email: string, password: string) => {
    const result = await apiRequest<{ token: string }>('/api/auth/signup', {
      method: 'POST',
      body: JSON.stringify({ full_name: fullName, email, password }),
    })
    saveToken(result.token)
  }

  const logout = () => {
    sessionStorage.removeItem('twiggy_token')
    setToken(null)
  }

  return (
    <AuthContext.Provider value={{ token, login, signup, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used inside AuthProvider')
  return context
}
