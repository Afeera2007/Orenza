// Block-level Markdown parser for tutor replies. It returns plain data; TutorAnswer renders it with React.
const FENCE = /^\s*(`{3,}|~{3,})\s*([\w+#.-]*)/
const LIST = /^(\s*)([-*+]|\d{1,3}[.)])\s+/
const HEADING = /^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$/
const RULE = /^\s{0,3}([-*_])(\s*\1){2,}\s*$/
const TABLE_DIVIDER = /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)+\|?\s*$|^\s*\|\s*:?-{2,}:?\s*\|\s*$/
const MATH_OPEN = /^\s*(\$\$|\\\[)/

const indentOf = line => line.match(/^\s*/)[0].replace(/\t/g, '  ').length
const ordered = marker => /\d/.test(marker)
const isTable = (lines, index) => lines[index].includes('|') && index + 1 < lines.length && TABLE_DIVIDER.test(lines[index + 1])
const startsBlock = (lines, index) => {
  const line = lines[index]
  return FENCE.test(line) || HEADING.test(line) || LIST.test(line) || RULE.test(line) || MATH_OPEN.test(line)
    || /^\s*>/.test(line) || isTable(lines, index)
}
function dedent(lines) {
  const depth = Math.min(...lines.filter(line => line.trim()).map(indentOf))
  return lines.map(line => line.replace(/\t/g, '  ').slice(Number.isFinite(depth) ? depth : 0))
}
function cells(line) {
  return line.trim().replace(/^\|/, '').replace(/\|$/, '').split(/(?<!\\)\|/).map(cell => cell.trim().replace(/\\\|/g, '|'))
}

function parseList(lines, start) {
  const first = lines[start].match(LIST)
  const indent = indentOf(first[1])
  const numbered = ordered(first[2])
  const items = []
  let index = start
  while (index < lines.length) {
    const line = lines[index]
    const marker = line.match(LIST)
    if (marker && indentOf(marker[1]) < indent + 2) {
      if (ordered(marker[2]) !== numbered) break
      items.push({ text: line.slice(marker[0].length), body: [] })
      index += 1
    } else if (!line.trim()) {
      let next = index + 1
      while (next < lines.length && !lines[next].trim()) next += 1
      const following = next < lines.length ? lines[next].match(LIST) : null
      const sameList = following && indentOf(following[1]) < indent + 2 && ordered(following[2]) === numbered
      if (next >= lines.length || (!sameList && indentOf(lines[next]) < indent + 2)) { index = next; break }
      items.at(-1).body.push('')
      index = next
    } else if (indentOf(line) >= indent + 2 || !startsBlock(lines, index)) {
      items.at(-1).body.push(line)   // an indented block inside the item, or a wrapped line of its text
      index += 1
    } else break
  }
  return {
    block: { type: 'list', numbered, start: numbered ? parseInt(first[2], 10) : 1,
      items: items.map(item => ({ text: item.text, children: item.body.some(line => line.trim()) ? parse(dedent(item.body).join('\n')) : [] })) },
    next: index,
  }
}

export function parse(text) {
  const lines = text.replace(/\r\n?/g, '\n').split('\n')
  const blocks = []
  let index = 0
  while (index < lines.length) {
    const line = lines[index]
    if (!line.trim()) { index += 1; continue }
    const fence = line.match(FENCE)
    if (fence) {
      const body = []
      index += 1
      while (index < lines.length && !lines[index].trim().startsWith(fence[1])) body.push(lines[index++])
      index += 1
      blocks.push({ type: 'code', language: fence[2], text: dedent(body).join('\n').replace(/\s+$/, '') })
      continue
    }
    const math = line.match(MATH_OPEN)
    if (math) {
      const close = math[1] === '$$' ? '$$' : '\\]'
      let body = line.trim().slice(2)
      while (!body.includes(close) && index + 1 < lines.length) body += '\n' + lines[++index]
      index += 1
      blocks.push({ type: 'math', tex: body.split(close)[0].trim() })
      continue
    }
    const heading = line.match(HEADING)
    if (heading) { blocks.push({ type: 'heading', level: heading[1].length, text: heading[2] }); index += 1; continue }
    if (RULE.test(line)) { blocks.push({ type: 'rule' }); index += 1; continue }
    if (isTable(lines, index)) {
      const align = cells(lines[index + 1]).map(cell => cell.endsWith(':') ? (cell.startsWith(':') ? 'center' : 'right') : 'left')
      const header = cells(line)
      const rows = []
      index += 2
      while (index < lines.length && lines[index].includes('|') && lines[index].trim()) rows.push(cells(lines[index++]))
      blocks.push({ type: 'table', header, rows, align })
      continue
    }
    if (LIST.test(line)) {
      const { block, next } = parseList(lines, index)
      blocks.push(block)
      index = next
      continue
    }
    if (/^\s*>/.test(line)) {
      const body = []
      while (index < lines.length && /^\s*>/.test(lines[index])) body.push(lines[index++].replace(/^\s*>\s?/, ''))
      blocks.push({ type: 'quote', children: parse(body.join('\n')) })
      continue
    }
    const paragraph = [line.trim()]
    index += 1
    while (index < lines.length && lines[index].trim() && !startsBlock(lines, index)) paragraph.push(lines[index++].trim())
    blocks.push({ type: 'paragraph', lines: paragraph })
  }
  return blocks
}

export const INLINE = /(`[^`\n]+`|\$\$[^$\n]+?\$\$|\\\(.+?\\\)|\$[^\s$\d][^$\n]*?\$|\$\d[^$\n]*?[^\s$]\$(?![\d\w])|\*\*[^*\n]+?\*\*|__[^_\n]+?__|\*[^*\s][^*\n]*?\*)/g
