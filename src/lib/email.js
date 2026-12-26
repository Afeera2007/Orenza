// Catches mistyped email addresses (e.g. "name@gmail.cim") and suggests a fix.
const PROVIDERS = [
  'gmail.com', 'yahoo.com', 'yahoo.in', 'outlook.com', 'hotmail.com', 'live.com',
  'icloud.com', 'rediffmail.com', 'protonmail.com', 'ymail.com',
]
const TLD_TYPOS = new Set(['cim', 'con', 'cm', 'vom', 'xom', 'coom', 'ocm', 'comm', 'cpm', 'clm', 'c0m', 'om', 'ne', 'nte', 'ogr'])

function distance(a, b) {
  const row = Array.from({ length: b.length + 1 }, (_, i) => i)
  for (let i = 1; i <= a.length; i++) {
    let prev = row[0]
    row[0] = i
    for (let j = 1; j <= b.length; j++) {
      const keep = row[j]
      row[j] = Math.min(row[j] + 1, row[j - 1] + 1, prev + (a[i - 1] === b[j - 1] ? 0 : 1))
      prev = keep
    }
  }
  return row[b.length]
}

// Returns '' when the email looks fine, otherwise { message, suggestion }.
export function checkEmail(value) {
  const email = String(value || '').trim().toLowerCase()
  const match = email.match(/^([^\s@]+)@([^\s@]+)$/)
  if (!match) return { message: "Sorry, this doesn't look like a valid email.", suggestion: '' }
  const [, local, domain] = match
  const parts = domain.split('.')
  const tld = parts[parts.length - 1]
  if (parts.length < 2 || parts.some(part => !part) || !/^[a-z0-9.-]+$/.test(domain)) {
    return { message: "Sorry, this doesn't look like a valid email.", suggestion: '' }
  }
  if (PROVIDERS.includes(domain)) return ''
  const near = PROVIDERS.find(provider => distance(domain, provider) <= 2)
  if (near) return { message: "Sorry, this doesn't look like a valid email.", suggestion: `${local}@${near}` }
  if (TLD_TYPOS.has(tld) || tld.length < 2 || !/^[a-z]+$/.test(tld)) {
    const fixed = TLD_TYPOS.has(tld) && tld !== 'ne' && tld !== 'ogr' ? 'com' : ''
    return {
      message: "Sorry, this doesn't look like a valid email.",
      suggestion: fixed ? `${local}@${parts.slice(0, -1).join('.')}.${fixed}` : '',
    }
  }
  return ''
}
