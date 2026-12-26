export async function api(path, body, options = {}) {
  const multipart = body instanceof FormData
  let response
  try {
    response = await fetch(`/api/${path}`, {
      method: body ? 'POST' : 'GET',
      // The timezone lets the server count study-streak days in the learner's local time.
      headers: { 'X-Timezone-Offset': String(new Date().getTimezoneOffset()),
        ...(body && !multipart ? { 'Content-Type': 'application/json' } : {}), ...options.headers },
      body: multipart ? body : body ? JSON.stringify(body) : undefined,
    })
  } catch {
    throw new Error('Cannot reach the backend. Check the terminal and restart npm run dev.')
  }
  const text = await response.text()
  let data
  try { data = JSON.parse(text) } catch {
    throw new Error('The backend is unavailable or returned an invalid response. Check the terminal for a MySQL connection error, then restart npm run dev.')
  }
  if (!data || typeof data !== 'object' || Array.isArray(data)) throw new Error('The backend returned an invalid response. Please restart npm run dev.')
  if (!response.ok) throw new Error(data.error || 'Something went wrong. Please try again.')
  return data
}
