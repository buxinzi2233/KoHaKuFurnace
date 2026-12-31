// Keep the full path for tooltips and file operations. Only shorten displayed paths in the workspace.
export function workspacePath(path?: string, root?: string) {
  if (!path) return '—'
  const relative = path.replaceAll('\\', '/')
  const prefix = root?.replaceAll('\\', '/').replace(/\/+$/, '')
  return prefix && relative.startsWith(prefix + '/') ? relative.slice(prefix.length + 1) : path
}
