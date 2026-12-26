import { startBackend } from './python.js'
import assert from 'node:assert/strict'
import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
const dir = mkdtempSync(join(tmpdir(), 'orenza-test-'))
const child = startBackend( { env: { ...process.env, PORT: '3099', DB_DRIVER: 'sqlite', ORENZA_SQLITE_PATH: join(dir, 'orenza.sqlite') }, stdio: ['ignore', 'pipe', 'pipe'] })
try {
 await new Promise((resolve, reject) => { child.stdout.once('data', resolve); child.once('error', reject); child.once('exit', () => reject(new Error('Server exited'))) })
 const request = async (path, data, cookie) => {
 const response = await fetch(`http://127.0.0.1:3099/api/${path}`, { method: data ? 'POST' : 'GET', headers: { ...(data ? {'Content-Type':'application/json'} : {}), ...(cookie ? {cookie} : {}) }, body: data ? JSON.stringify(data) : undefined })
 return { status: response.status, data: await response.json(), cookie: response.headers.get('set-cookie')?.split(';')[0] }
 }
 assert.equal((await request('health')).status,200)
 for (const origin of ['http://localhost:5173', 'http://127.0.0.1:5174', 'http://localhost:4173']) {
   const response = await fetch('http://127.0.0.1:3099/api/auth/login', { method: 'POST', headers: { Origin: origin, 'Content-Type': 'application/json' }, body: JSON.stringify({ email: 'nobody@example.com', password: 'test-password' }) })
   assert.equal(response.status,401, 'Local frontend must reach login: ' + origin)
 }
 const rejected = await fetch('http://127.0.0.1:3099/api/auth/login', { method: 'POST', headers: { Origin: 'https://untrusted.example', 'Content-Type': 'application/json' }, body: '{}' })
 assert.equal(rejected.status,403, 'Untrusted origin must remain blocked')
 const account = {name:'Test Learner',email:'learner@example.com',password:'test-password-123'}
 const register = await request('auth/register', account)
 assert.equal(register.status,200)
 assert.equal((await request('auth/me',null,register.cookie)).data.user.name,account.name)
 assert.equal((await request('auth/register',account)).status,409)
 assert.equal((await request('auth/login',{...account,password:'incorrect'})).status,401)
 const login = await request('auth/login',account)
 assert.equal(login.status,200)
 assert.equal((await request('auth/logout',{},login.cookie)).status,200)
 assert.equal((await request('auth/me',null,login.cookie)).data.user,null)
 assert.equal((await request('auth/register',{...account,email:'invalid'})).status,400)
 const recovery = await request('auth/forgot-password',{email:account.email})
 assert.equal(recovery.status,200)
 assert.ok(recovery.data.resetToken)
 const newPassword = 'updated-password-456'
 const reset = await request('auth/reset-password',{token:recovery.data.resetToken,password:newPassword})
 assert.equal(reset.status,200)
 assert.equal((await request('auth/me',null,register.cookie)).data.user,null)
 assert.equal((await request('auth/login',account)).status,401)
 assert.equal((await request('auth/login',{...account,password:newPassword})).status,200)
 assert.equal((await request('auth/reset-password',{token:recovery.data.resetToken,password:newPassword})).status,400)
 console.log('Password reset passed: new password accepted, old password rejected, sessions revoked, token single-use.')
 console.log('Passed: health, registration, session, duplicate account, invalid password, login, logout, input validation.')
} finally {
 const exited = child.exitCode !== null || child.signalCode !== null ? Promise.resolve() : new Promise(resolve => child.once('exit',resolve))
 child.kill()
 await exited
 rmSync(dir,{recursive:true,force:true})
}
