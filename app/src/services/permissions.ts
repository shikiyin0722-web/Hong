// 系统管理权限码（system:* 不做超管短路，但仍由 /users/me 下发）
export const SYSTEM_PERMISSIONS = [
  'system:user:manage',
  'system:role:manage',
  'system:permission:manage',
  'system:audit:view',
] as const

interface RouteRule {
  pattern: RegExp
  anyOf: string[]
}

// 路由所需权限码（anyOf 任一满足即可）；未命中规则的路由登录即可访问
const ROUTE_RULES: RouteRule[] = [
  { pattern: /^\/agents\/create$/, anyOf: ['agent:create'] },
  { pattern: /^\/agents\/[^/]+\/edit$/, anyOf: ['agent:edit'] },
  { pattern: /^\/agents\/[^/]+\/test$/, anyOf: ['agent:test'] },
  { pattern: /^\/agents/, anyOf: ['agent:list'] },

  { pattern: /^\/models\/create$/, anyOf: ['model:create'] },
  { pattern: /^\/models\/[^/]+\/edit$/, anyOf: ['model:edit'] },
  { pattern: /^\/models/, anyOf: ['model:list'] },

  { pattern: /^\/prompts\/create$/, anyOf: ['prompt:create'] },
  { pattern: /^\/prompts\/[^/]+\/edit$/, anyOf: ['prompt:edit'] },
  { pattern: /^\/prompts/, anyOf: ['prompt:list'] },

  { pattern: /^\/knowledge\/create$/, anyOf: ['knowledge:create'] },
  { pattern: /^\/knowledge\/[^/]+\/test$/, anyOf: ['knowledge:test'] },
  { pattern: /^\/knowledge/, anyOf: ['knowledge:list'] },

  { pattern: /^\/tools\/create$/, anyOf: ['tool:create'] },
  { pattern: /^\/tools/, anyOf: ['tool:list'] },

  { pattern: /^\/conversations/, anyOf: ['conversation:list'] },
  { pattern: /^\/analytics/, anyOf: ['analytics:view'] },

  { pattern: /^\/system\/users$/, anyOf: ['system:user:manage'] },
  { pattern: /^\/system\/roles$/, anyOf: ['system:role:manage'] },
  { pattern: /^\/system\/permissions$/, anyOf: ['system:permission:manage'] },
  { pattern: /^\/system\/audit$/, anyOf: ['system:audit:view'] },
  { pattern: /^\/system\/(api-keys|alerts|settings)$/, anyOf: [...SYSTEM_PERMISSIONS] },
]

export function getRequiredPermissions(pathname: string): string[] | null {
  const rule = ROUTE_RULES.find((r) => r.pattern.test(pathname))
  return rule ? rule.anyOf : null
}
