import { useState, useEffect, useCallback } from 'react'
import { Download, Search } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from '@/components/ui/table'
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from '@/components/ui/select'
import Pagination from '@/components/Pagination'
import { USE_MOCK } from '@/services/config'
import { apiSystemService } from '@/services/api/system'
import { mockSystemService } from '@/services/mock/system'

const PAGE_SIZE = 10

const MODULE_LABELS: Record<string, string> = {
  auth: '认证', user: '用户', role: '角色', permission: '权限',
  agent: 'Agent', model: '模型', prompt: 'Prompt', knowledge: '知识库',
  tool: '工具', conversation: '对话', system: '系统',
}

const ACTION_LABELS: Record<string, string> = {
  login_success: '登录成功', login_fail: '登录失败',
  create: '创建', update: '更新', delete: '删除',
  login: '登录', logout: '登出', publish: '发布', config: '配置', upload: '上传',
}

interface AuditRow {
  id: string | number
  username: string
  action: string
  module: string
  target: string
  detail: string
  ip: string
  createdAt: string
  success: boolean
}

export default function SystemAudit() {
  const [logs, setLogs] = useState<AuditRow[]>([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [page, setPage] = useState(1)
  const [search, setSearch] = useState('')
  const [module, setModule] = useState('all')
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')

  const loadLogs = useCallback(async () => {
    try {
      setLoading(true)
      if (USE_MOCK) {
        const res = await mockSystemService.getAuditLogs({ page: 1, pageSize: 500 })
        const raw = res as unknown as {
          data: Array<{
            id: string; userName: string; action: string; module: string
            resourceName?: string; detail: string; ipAddress: string
            timestamp: string; status?: string
          }>
        }
        let filtered = raw.data
        if (search) {
          const kw = search.toLowerCase()
          filtered = filtered.filter(
            (l) => l.userName.toLowerCase().includes(kw) || l.detail.toLowerCase().includes(kw),
          )
        }
        if (module !== 'all') filtered = filtered.filter((l) => l.module === module)
        const startIdx = (page - 1) * PAGE_SIZE
        setLogs(
          filtered.slice(startIdx, startIdx + PAGE_SIZE).map((l) => ({
            id: l.id,
            username: l.userName,
            action: l.action,
            module: l.module,
            target: l.resourceName || '-',
            detail: l.detail,
            ip: l.ipAddress,
            createdAt: l.timestamp,
            success: l.status === 'success',
          })),
        )
        setTotal(filtered.length)
      } else {
        const res = await apiSystemService.getAuditLogs({
          page,
          page_size: PAGE_SIZE,
          username: search || undefined,
          module: module !== 'all' ? module : undefined,
          start: start ? new Date(start).toISOString() : undefined,
          end: end ? new Date(end).toISOString() : undefined,
        })
        setLogs(
          res.items.map((l) => ({
            id: l.id,
            username: l.username ?? '-',
            action: l.action,
            module: l.module,
            target: l.target_id != null ? `#${l.target_id}` : '-',
            detail: l.detail ?? '-',
            ip: l.ip_address ?? '-',
            createdAt: l.created_at,
            success: l.action !== 'login_fail',
          })),
        )
        setTotal(res.total)
      }
    } catch (error) {
      console.error('加载审计日志失败:', error)
      setLogs([])
      setTotal(0)
    } finally {
      setLoading(false)
    }
  }, [page, search, module, start, end])

  useEffect(() => { loadLogs() }, [loadLogs])

  const resetPage = () => setPage(1)

  const getActionBadge = (action: string) => {
    const variants: Record<string, 'default' | 'secondary' | 'destructive' | 'outline'> = {
      create: 'default', update: 'secondary', delete: 'destructive',
      login_success: 'outline', login_fail: 'destructive',
      login: 'outline', logout: 'outline', publish: 'default', config: 'secondary', upload: 'default',
    }
    return <Badge variant={variants[action] || 'outline'}>{ACTION_LABELS[action] || action}</Badge>
  }

  const getModuleBadge = (mod: string) => (
    <Badge variant="outline">{MODULE_LABELS[mod] || mod}</Badge>
  )

  const handleExport = () => {
    const csv = [
      ['时间', '用户', '操作', '模块', '对象', '详情', 'IP地址'].join(','),
      ...logs.map((log) =>
        [log.createdAt, log.username, log.action, log.module, log.target, log.detail, log.ip].join(','),
      ),
    ].join('\n')

    const blob = new Blob([csv], { type: 'text/csv' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `audit-logs-${Date.now()}.csv`
    a.click()
  }

  const todayCount = logs.filter((log) => new Date(log.createdAt).toDateString() === new Date().toDateString()).length
  const activeUsers = new Set(logs.map((log) => log.username)).size
  const deleteCount = logs.filter((log) => log.action === 'delete').length

  return (
    <div className="p-6 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold">审计日志</h1>
          <p className="text-muted-foreground mt-1">查看系统操作记录（仅持有 system:audit:view 权限可见）</p>
        </div>
        <Button onClick={handleExport}>
          <Download className="h-4 w-4 mr-2" />
          导出日志
        </Button>
      </div>

      <div className="grid gap-4 md:grid-cols-4">
        <Card>
          <CardHeader className="pb-3"><CardTitle className="text-sm font-medium">今日操作</CardTitle></CardHeader>
          <CardContent><div className="text-2xl font-bold">{todayCount}</div></CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-3"><CardTitle className="text-sm font-medium">总记录数</CardTitle></CardHeader>
          <CardContent><div className="text-2xl font-bold">{total}</div></CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-3"><CardTitle className="text-sm font-medium">活跃用户</CardTitle></CardHeader>
          <CardContent><div className="text-2xl font-bold">{activeUsers}</div></CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-3"><CardTitle className="text-sm font-medium">删除操作</CardTitle></CardHeader>
          <CardContent><div className="text-2xl font-bold">{deleteCount}</div></CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center gap-3">
            <div className="relative flex-1 min-w-[180px]">
              <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
              <Input
                placeholder="按用户名筛选..."
                value={search}
                onChange={(e) => { setSearch(e.target.value); resetPage() }}
                className="pl-9"
              />
            </div>
            <Select value={module} onValueChange={(v) => { setModule(v); resetPage() }}>
              <SelectTrigger className="w-[150px]"><SelectValue placeholder="模块" /></SelectTrigger>
              <SelectContent>
                <SelectItem value="all">全部模块</SelectItem>
                {Object.entries(MODULE_LABELS).map(([key, label]) => (
                  <SelectItem key={key} value={key}>{label}</SelectItem>
                ))}
              </SelectContent>
            </Select>
            <Input
              type="datetime-local"
              value={start}
              onChange={(e) => { setStart(e.target.value); resetPage() }}
              className="w-[190px]"
              title="起始时间"
            />
            <span className="text-muted-foreground text-sm">至</span>
            <Input
              type="datetime-local"
              value={end}
              onChange={(e) => { setEnd(e.target.value); resetPage() }}
              className="w-[190px]"
              title="结束时间"
            />
          </div>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>时间</TableHead>
                <TableHead>用户</TableHead>
                <TableHead>操作</TableHead>
                <TableHead>模块</TableHead>
                <TableHead>对象</TableHead>
                <TableHead>详情</TableHead>
                <TableHead>IP地址</TableHead>
                <TableHead>状态</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {loading ? (
                <TableRow><TableCell colSpan={8} className="text-center">加载中...</TableCell></TableRow>
              ) : logs.length === 0 ? (
                <TableRow><TableCell colSpan={8} className="text-center">暂无数据</TableCell></TableRow>
              ) : logs.map((log) => (
                <TableRow key={log.id}>
                  <TableCell className="text-sm">{new Date(log.createdAt).toLocaleString('zh-CN')}</TableCell>
                  <TableCell className="font-medium">{log.username}</TableCell>
                  <TableCell>{getActionBadge(log.action)}</TableCell>
                  <TableCell>{getModuleBadge(log.module)}</TableCell>
                  <TableCell className="text-sm">{log.target}</TableCell>
                  <TableCell className="text-sm max-w-xs truncate" title={log.detail}>{log.detail}</TableCell>
                  <TableCell className="text-sm font-mono">{log.ip}</TableCell>
                  <TableCell>
                    <Badge variant={log.success ? 'default' : 'destructive'}>
                      {log.success ? '成功' : '失败'}
                    </Badge>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
          <Pagination page={page} total={total} pageSize={PAGE_SIZE} onChange={setPage} />
        </CardContent>
      </Card>
    </div>
  )
}
