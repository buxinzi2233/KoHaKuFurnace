import type { ModelMode } from '@/stores/app'

// Symmetric workflow matrix: switching lines preserves the exact stage across Anima / MOSS / Qwen.
const stageRoutes: Record<'preprocess' | 'train' | 'test', Record<ModelMode, string>> = {
  preprocess: { anima: '/preprocess', moss: '/moss/preprocess', qwen: '/qwen/preprocess' },
  train: { anima: '/train', moss: '/moss/train', qwen: '/qwen/train' },
  test: { anima: '/test', moss: '/moss/test', qwen: '/qwen/test' },
}

export const counterparts: Record<string, string> = {
  '/train': '/moss/train',
  '/preprocess': '/moss/preprocess',
  '/test': '/moss/test',
  '/easycontrol': '/moss/i2i',
  '/merge': '/moss/train',
  '/experimental': '/moss/train',
  '/moss/train': '/train',
  '/moss/preprocess': '/preprocess',
  '/moss/test': '/test',
  '/moss/i2i': '/easycontrol',
  '/qwen/train': '/train',
  '/qwen/preprocess': '/preprocess',
  '/qwen/test': '/test',
}

export function routeStage(path: string): 'preprocess' | 'train' | 'test' | 'paired' | 'other' | null {
  if (['/preprocess', '/moss/preprocess', '/qwen/preprocess'].includes(path)) return 'preprocess'
  if (['/train', '/moss/train', '/qwen/train'].includes(path)) return 'train'
  if (['/test', '/moss/test', '/qwen/test'].includes(path)) return 'test'
  if (path === '/easycontrol' || path === '/moss/i2i') return 'paired'
  if (path === '/merge' || path === '/experimental') return 'other'
  return null
}

export function switchLinePath(currentPath: string, targetLine: ModelMode): string | null {
  const stage = routeStage(currentPath)
  if (!stage) return null
  if (stage === 'preprocess' || stage === 'train' || stage === 'test') {
    return stageRoutes[stage][targetLine]
  }
  if (stage === 'paired') {
    if (targetLine === 'anima') return '/easycontrol'
    if (targetLine === 'moss') return '/moss/i2i'
    return '/qwen/train'
  }
  return stageRoutes.train[targetLine]
}

export function routeMode(path: string): ModelMode | undefined {
  if (path.startsWith('/moss/')) return 'moss'
  if (path.startsWith('/qwen/')) return 'qwen'
  if (['/train', '/preprocess', '/test', '/easycontrol', '/merge', '/experimental'].includes(path)) return 'anima'
}
