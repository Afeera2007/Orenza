const TEXT_LIMIT = 10000
const MAX_FILE_SIZE = 10 * 1024 * 1024
const WORD_NAMESPACE = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'

async function readWord(file) {
  const { default: JSZip } = await import('jszip')
  const zip = await JSZip.loadAsync(await file.arrayBuffer())
  const document = zip.file('word/document.xml')
  if (!document) throw new Error('Choose a valid Word (.docx) document.')
  const xml = await new Promise((resolve, reject) => {
    const chunks = []
    let size = 0
    const stream = document.internalStream('string')
    stream.on('data', chunk => {
      size += chunk.length
      if (size > 2_000_000) {
        stream.pause()
        reject(new Error('This Word document is too complex to import. Paste the notes you want to use.'))
        return
      }
      chunks.push(chunk)
    })
    stream.on('error', reject).on('end', () => resolve(chunks.join(''))).resume()
  })
  if (/<!DOCTYPE/i.test(xml)) throw new Error('Choose a valid Word (.docx) document.')
  const parsed = new DOMParser().parseFromString(xml, 'application/xml')
  if (parsed.querySelector('parsererror')) throw new Error('Choose a valid Word (.docx) document.')
  return Array.from(parsed.getElementsByTagNameNS(WORD_NAMESPACE, 'p'), paragraph =>
    Array.from(paragraph.getElementsByTagNameNS(WORD_NAMESPACE, 't'), part => part.textContent).join('')
  ).join('\n')
}

async function readPdf(file) {
  const [{ getDocument, GlobalWorkerOptions }, { default: workerUrl }] = await Promise.all([
    import('pdfjs-dist'),
    import('pdfjs-dist/build/pdf.worker.min.mjs?url'),
  ])
  GlobalWorkerOptions.workerSrc = workerUrl
  const task = getDocument({ data: await file.arrayBuffer(), isEvalSupported: false, stopAtErrors: true })
  try {
    const document = await task.promise
    const pages = []
    let length = 0
    for (let index = 1; index <= Math.min(document.numPages, 40); index += 1) {
      const page = await document.getPage(index)
      const { items } = await page.getTextContent()
      const text = items.map(item => 'str' in item ? item.str + (item.hasEOL ? '\n' : ' ') : '').join('').trim()
      pages.push(text)
      length += text.length + 2
      page.cleanup()
      if (length > TEXT_LIMIT) return { text: pages.join('\n\n'), partial: index < document.numPages }
    }
    return { text: pages.join('\n\n'), partial: document.numPages > 40 }
  } finally {
    await task.destroy()
  }
}

export async function importStudyMaterial(file) {
  const extension = file.name.split('.').pop()?.toLowerCase()
  if (!['txt', 'md', 'pdf', 'docx'].includes(extension)) {
    throw new Error('Choose a TXT, Markdown, PDF, or Word (.docx) file.')
  }
  if (!file.size || file.size > MAX_FILE_SIZE) throw new Error('Choose a file between 1 byte and 10 MB.')
  let result
  try {
    if (extension === 'pdf') result = await readPdf(file)
    else result = { text: await (extension === 'docx' ? readWord(file) : file.text()) }
  } catch (error) {
    if (error.name === 'PasswordException') throw new Error('Choose a PDF that does not require a password.')
    throw new Error('Could not read this file. Try a different copy or paste your notes.')
  }
  const text = result.text.trim()
  if (!text || text.includes('\0')) {
    throw new Error('No readable text found. For a scanned PDF, paste the notes or upload a text version.')
  }
  return { text: text.slice(0, TEXT_LIMIT).trimEnd(), partial: result.partial || text.length > TEXT_LIMIT }
}
