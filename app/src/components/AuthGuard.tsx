import { Navigate, useLocation } from 'react-router-dom'
import { Loader2 } from 'lucide-react'
import { authService } from '@/services/auth'
import { useAuth } from '@/contexts/AuthContext'
import { getRequiredPermissions } from '@/services/permissions'
import Forbidden from '@/pages/Forbidden'

interface AuthGuardProps {
  children: React.ReactNode
}

export default function AuthGuard({ children }: AuthGuardProps) {
  const location = useLocation()
  const { loading, hasAnyPermission } = useAuth()

  if (!authService.isLoggedIn()) {
    return <Navigate to="/login" state={{ from: location }} replace />
  }

  if (loading) {
    return (
      <div className="flex h-screen items-center justify-center">
        <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
      </div>
    )
  }

  // 路由级权限校验：无权限时渲染 403 提示页（不跳转、不白屏）
  const required = getRequiredPermissions(location.pathname)
  if (required && !hasAnyPermission(required)) {
    return <Forbidden />
  }

  return <>{children}</>
}
