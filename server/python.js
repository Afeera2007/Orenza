import { existsSync } from 'node:fs'
import { spawn, spawnSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
const root = new URL('../', import.meta.url)
const candidates = [
  [fileURLToPath(new URL('.venv/Scripts/python.exe', root)), []],
  [fileURLToPath(new URL('.venv/bin/python', root)), []],
  [fileURLToPath(new URL('.runtime/python/python.exe', root)), []],
  ['python', []], ['py', ['-3']], ['python3', []],
]
const selected = candidates.find(([command, args]) => {
  if (command.includes('/') || command.includes('\\')) { if (!existsSync(command)) return false }
  return spawnSync(command, [...args, '-c', 'import sys; assert sys.version_info >= (3, 10)'], { stdio: 'ignore' }).status === 0
})
if (!selected) {
  console.error('Python 3.10+ is required. Install Python, then run: python -m pip install -r backend/requirements.txt')
  process.exit(1)
}
export function startBackend(options = {}) {
  return spawn(selected[0], [...selected[1], '-u', 'backend/app.py'], { stdio: 'inherit', ...options })
}
if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const child = startBackend()
  child.on('error', error => { console.error(error.message); process.exitCode = 1 })
  child.on('exit', code => { process.exitCode = code || 0 })
  process.on('SIGINT', () => child.kill())
  process.on('SIGTERM', () => child.kill())
}
