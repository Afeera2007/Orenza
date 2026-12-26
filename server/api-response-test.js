import assert from 'node:assert/strict'
import { api } from '../src/lib/api.js'
const original = globalThis.fetch
try {
  globalThis.fetch = async () => new Response('', { status: 500 })
  await assert.rejects(api('auth/login', {}), /backend is unavailable/)
  globalThis.fetch = async () => new Response('<html>Error</html>', { status: 502 })
  await assert.rejects(api('auth/login', {}), /backend is unavailable/)
  globalThis.fetch = async () => { throw new Error('Network error') }
  await assert.rejects(api('auth/login', {}), /Cannot reach the backend/)
  globalThis.fetch = async () => Response.json({error:'Email or password is incorrect.'},{status:401})
  await assert.rejects(api('auth/login', {}), /Email or password is incorrect/)
  globalThis.fetch = async () => Response.json({user:{name:'Learner'}})
  assert.equal((await api('auth/login', {})).user.name,'Learner')
  console.log('API response checks passed: empty, HTML, network, auth error, success.')
} finally { globalThis.fetch = original }
