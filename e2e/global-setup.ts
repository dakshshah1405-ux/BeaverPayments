import { execFileSync } from 'node:child_process'
import path from 'node:path'

// Reset the demo data so every run starts from the same state.
export default function globalSetup() {
  const backend = path.resolve(__dirname, '..', 'backend')
  const py = process.platform === 'win32' ? path.join(backend, '.venv', 'Scripts', 'python.exe') : path.join(backend, '.venv', 'bin', 'python')
  execFileSync(py, ['-m', 'app.seed'], { cwd: backend, stdio: 'inherit' })
}
