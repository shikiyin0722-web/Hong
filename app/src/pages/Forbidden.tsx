import { useNavigate } from 'react-router-dom'
import { Lock, Home } from 'lucide-react'
import { Button } from '@/components/ui/button'

export default function Forbidden() {
  const navigate = useNavigate()

  return (
    <div className="flex h-full min-h-[400px] items-center justify-center p-6">
      <div className="text-center space-y-4">
        <div className="inline-flex items-center justify-center w-16 h-16 rounded-full bg-red-50">
          <Lock className="h-8 w-8 text-red-500" />
        </div>
        <div>
          <h1 className="text-4xl font-bold text-gray-900">403</h1>
          <p className="text-gray-600 mt-2">您没有权限访问该页面或执行该操作</p>
          <p className="text-sm text-gray-400 mt-1">当前账号缺少所需权限码，请联系管理员开通</p>
        </div>
        <Button onClick={() => navigate('/')}>
          <Home className="h-4 w-4 mr-2" />
          返回工作台
        </Button>
      </div>
    </div>
  )
}
