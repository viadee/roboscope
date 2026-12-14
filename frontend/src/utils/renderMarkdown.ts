/**
 * Small markdown-to-HTML renderer for text a model wrote (analysis, assistant).
 * Supports: headings, bold, italic, inline code, fenced code, unordered and
 * ordered lists, tables, paragraphs. No links and no raw HTML: the input is
 * escaped first and only the tags below are ever emitted, so the result is safe
 * for v-html.
 */
const escape = (s: string) =>
  s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')

/** Inline marks of already-escaped text; code spans are left alone. */
function inline(text: string): string {
  return text
    .split(/(`[^`]+`)/)
    .map((part) =>
      part.startsWith('`') && part.endsWith('`') && part.length > 2
        ? `<code>${part.slice(1, -1)}</code>`
        : part
            .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
            .replace(/(^|[^*])\*([^*\s][^*]*?)\*/g, '$1<em>$2</em>'),
    )
    .join('')
}

const cells = (row: string) =>
  row.trim().replace(/^\||\|$/g, '').split('|').map((c) => c.trim())
const isRow = (line: string) => /^\s*\|.*\|\s*$/.test(line)
const isDivider = (line: string) => /^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*$/.test(line)

export function renderMarkdown(md: string): string {
  const lines = escape(md).split('\n')
  const out: string[] = []
  let para: string[] = []
  const flush = () => {
    if (para.length) out.push(`<p>${inline(para.join('\n'))}</p>`)
    para = []
  }

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i]

    if (/^\s*```/.test(line)) {
      flush()
      const code: string[] = []
      // An unclosed fence (an answer still streaming) runs to the end.
      for (i++; i < lines.length && !/^\s*```/.test(lines[i]); i++) code.push(lines[i])
      out.push(`<pre><code>${code.join('\n')}</code></pre>`)
      continue
    }

    const heading = /^(#{1,4}) (.+)$/.exec(line)
    if (heading) {
      flush()
      out.push(`<h${heading[1].length}>${inline(heading[2])}</h${heading[1].length}>`)
      continue
    }

    if (isRow(line) && i + 1 < lines.length && isDivider(lines[i + 1])) {
      flush()
      const head = cells(line).map((c) => `<th>${inline(c)}</th>`).join('')
      const body: string[] = []
      for (i += 2; i < lines.length && isRow(lines[i]); i++) {
        body.push(`<tr>${cells(lines[i]).map((c) => `<td>${inline(c)}</td>`).join('')}</tr>`)
      }
      i--
      out.push(`<table><thead><tr>${head}</tr></thead><tbody>${body.join('')}</tbody></table>`)
      continue
    }

    const item = /^\s*(?:([-*])|\d+\.) (.+)$/.exec(line)
    if (item) {
      flush()
      const tag = item[1] ? 'ul' : 'ol'
      const pattern = item[1] ? /^\s*[-*] (.+)$/ : /^\s*\d+\. (.+)$/
      const items: string[] = []
      for (let m; i < lines.length && (m = pattern.exec(lines[i])); i++) {
        items.push(`<li>${inline(m[1])}</li>`)
      }
      i--
      out.push(`<${tag}>${items.join('')}</${tag}>`)
      continue
    }

    if (line.trim() === '') flush()
    else para.push(line)
  }
  flush()
  return out.join('')
}
