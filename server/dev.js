import { spawn } from 'node:child_process'
import { startBackend } from './python.js'
const children = []
let stopping = false
function stop(code = 0) {
  if (stopping) return
  stopping = true
  process.exitCode = code
  children.forEach(child => child.kill())
}
function launch(args, options = {}) {
  const child = spawn(process.execPath, args, { stdio: 'inherit', ...options })
  children.push(child)
  child.on('error', error => { console.error(error.message); stop(1) })
  child.on('exit', code => stop(code || 0))
  return child
}
// Start the frontend only when the API has connected to the database and is listening.
const backend = startBackend({ stdio: ['inherit', 'pipe', 'inherit'] })
children.push(backend)
backend.on('error', error => { console.error(error.message); stop(1) })
backend.on('exit', code => stop(code || 0))
let output = ''
let frontendStarted = false
backend.stdout.on('data', chunk => {
  process.stdout.write(chunk)
  output = (output + chunk).slice(-4096)
  if (!frontendStarted && output.includes('Orenza API running on')) {
    frontendStarted = true
    launch(['node_modules/vite/bin/vite.js'])
  }
})
process.on('SIGINT', () => stop())
process.on('SIGTERM', () => stop())
