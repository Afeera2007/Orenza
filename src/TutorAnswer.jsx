import katex from 'katex'
import 'katex/dist/katex.min.css'

// Renders tutor replies from Markdown. Every piece of text is rendered by React, never as HTML;
// only KaTeX output (with trust disabled) is inserted as markup.
import { INLINE, parse } from './lib/markdown.js'

function Equation({ tex, display }) {
  const html = katex.renderToString(tex, { displayMode: display, throwOnError: false, trust: false, maxSize: 15, maxExpand: 300, output: 'htmlAndMathml' })
  return <span className={display ? 'tutor-equation display' : 'tutor-equation'} dangerouslySetInnerHTML={{ __html: html }}/>
}

function Inline({ text }) {
  return text.split(INLINE).map((chunk, index) => {
    if (!chunk) return null
    if (chunk.length > 2 && chunk.startsWith('`') && chunk.endsWith('`')) return <code key={index}>{chunk.slice(1, -1)}</code>
    if (chunk.length > 4 && ((chunk.startsWith('**') && chunk.endsWith('**')) || (chunk.startsWith('__') && chunk.endsWith('__'))))
      return <strong key={index}><Inline text={chunk.slice(2, -2)}/></strong>
    if (chunk.length > 4 && chunk.startsWith('$$') && chunk.endsWith('$$')) return <Equation key={index} tex={chunk.slice(2, -2)} display/>
    if (chunk.startsWith('\\(') && chunk.endsWith('\\)')) return <Equation key={index} tex={chunk.slice(2, -2)}/>
    if (chunk.length > 2 && chunk.startsWith('$') && chunk.endsWith('$')) return <Equation key={index} tex={chunk.slice(1, -1)}/>
    if (chunk.length > 2 && chunk.startsWith('*') && chunk.endsWith('*')) return <em key={index}>{chunk.slice(1, -1)}</em>
    return chunk
  })
}

function Blocks({ blocks }) {
  return blocks.map((block, index) => {
    switch (block.type) {
      case 'code':
        return <div className="tutor-code" key={index}>{block.language && <span className="tutor-code-language">{block.language}</span>}
          <pre><code>{block.text}</code></pre></div>
      case 'math': return <div className="tutor-math" key={index}><Equation tex={block.tex} display/></div>
      case 'heading': {
        const Tag = `h${Math.min(block.level + 2, 6)}`
        return <Tag key={index}><Inline text={block.text}/></Tag>
      }
      case 'rule': return <hr key={index}/>
      case 'table':
        return <div className="tutor-table" key={index} tabIndex={0} role="region" aria-label="Table">
          <table><thead><tr>{block.header.map((cell, column) => <th key={column} style={{ textAlign: block.align[column] }}><Inline text={cell}/></th>)}</tr></thead>
            <tbody>{block.rows.map((row, rowIndex) => <tr key={rowIndex}>{block.header.map((_, column) =>
              <td key={column} style={{ textAlign: block.align[column] }}><Inline text={row[column] ?? ''}/></td>)}</tr>)}</tbody></table></div>
      case 'list': {
        const Tag = block.numbered ? 'ol' : 'ul'
        return <Tag key={index} start={block.numbered && block.start !== 1 ? block.start : undefined}>{block.items.map((item, itemIndex) =>
          <li key={itemIndex}><Inline text={item.text}/>{item.children.length > 0 && <Blocks blocks={item.children}/>}</li>)}</Tag>
      }
      case 'quote': return <blockquote key={index}><Blocks blocks={block.children}/></blockquote>
      default:
        return <p key={index}>{block.lines.map((line, lineIndex) => <span key={lineIndex}>{lineIndex > 0 && <br/>}<Inline text={line}/></span>)}</p>
    }
  })
}

export default function TutorAnswer({ text }) {
  return <div className="tutor-answer"><Blocks blocks={parse(text)}/></div>
}
