import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { USE_MOCK } from '@/services/config'
import { tokenStorage } from '@/services/api/client'
import { apiSystemService } from '@/services/api/system'
import type { BackendMe, BackendRole, BackendUser } from '@/services/api/system'

interface AuthContextValue {
  user: BackendUser | null
  roles: BackendRole[]
  permissionCodes: string[]
  isSuperuser: boolean
  loading: boolean
  error: string | null
  hasPermission: (code: string) => boolean
  hasAnyPermission: (codes: string[]) => boolean
  /** 写操作归属判断：超管 / 公共资源（created_by 为空）/ 本人创建返回 true */
  isOwner: (createdBy: number | string | null | undefined) => boolean
  refresh: () => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

function readMockMe(): BackendMe {
  let stored: Partial<BackendUser> | null = null
  try {
    const raw = localStorage.getItem('user')
    stored = raw ? (JSON.parse(raw) as Partial<BackendUser>) : null
  } catch {
    stored = null
  }
  return {
    user: {
      id: stored?.id ?? 1,
      username: stored?.username ?? 'admin',
      email: stored?.email ?? 'admin@example.com',
      is_active: true,
    },
    roles: [{ id: 1, code: 'super_admin', name: '超级管理员', description: null, is_system: true, permissions: [] }],
    permission_codes: ['*'],
  }
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [me, setMe] = useState<BackendMe | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const refresh = useCallback(async () => {
    if (!tokenStorage.get()) {
      setMe(null)
      setLoading(false)
      return
    }
    setLoading(true)
    setError(null)
    try {
      // Mock 模式权限全放行
      const data = USE_MOCK ? readMockMe() : await apiSystemService.getCurrentUser()
      setMe(data)
    } catch (err: unknown) {
      setMe(null)
      setError(err instanceof Error ? err.message : '获取用户权限失败')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void refresh()
  }, [refresh])

  const logout = useCallback(() => {
    tokenStorage.remove()
    localStorage.removeItem('user')
    setMe(null)
  }, [])

  const permissionCodes = useMemo(() => me?.permission_codes ?? [], [me])
  const isSuperuser = permissionCodes.includes('*')

  const hasPermission = useCallback(
    (code: string) => {
      if (USE_MOCK) return true
      if (permissionCodes.includes('*')) return true
      return permissionCodes.includes(code)
    },
    [permissionCodes],
  )

  const hasAnyPermission = useCallback(
    (codes: string[]) => {
      if (codes.length === 0) return true
      return codes.some((c) => hasPermission(c))
    },
    [hasPermission],
  )

  const isOwner = useCallback(
    (createdBy: number | string | null | undefined) => {
      if (USE_MOCK) return true
      if (!me) return false
      if (isSuperuser) return true
      // 公共资源（created_by IS NULL）有写权限码即可操作
      if (createdBy === null || createdBy === undefined) return true
      return Number(createdBy) === me.user.id
    },
    [me, isSuperuser],
  )

  const value = useMemo<AuthContextValue>(
    () => ({
      user: me?.user ?? null,
      roles: me?.roles ?? [],
      permissionCodes,
      isSuperuser,
      loading,
      error,
      hasPermission,
      hasAnyPermission,
      isOwner,
      refresh,
      logout,
    }),
    [me, permissionCodes, isSuperuser, loading, error, hasPermission, hasAnyPermission, isOwner, refresh, logout],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth 必须在 AuthProvider 内使用')
  return ctx
}
