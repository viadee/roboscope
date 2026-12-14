import { describe, expect, it } from 'vitest'
import { renderMarkdown } from '@/utils/renderMarkdown'

describe('renderMarkdown', () => {
  it('renders headings, marks and paragraphs', () => {
    expect(renderMarkdown('## Plan\n\nRun **all** tests, *then* `robot`.')).toBe(
      '<h2>Plan</h2><p>Run <strong>all</strong> tests, <em>then</em> <code>robot</code>.</p>',
    )
  })

  it('renders unordered and ordered lists as their own lists', () => {
    expect(renderMarkdown('- a\n- b\n\n1. one\n2. two')).toBe(
      '<ul><li>a</li><li>b</li></ul><ol><li>one</li><li>two</li></ol>',
    )
  })

  it('renders a table', () => {
    expect(renderMarkdown('| Test | Result |\n|---|---|\n| Login | **pass** |')).toBe(
      '<table><thead><tr><th>Test</th><th>Result</th></tr></thead>' +
        '<tbody><tr><td>Login</td><td><strong>pass</strong></td></tr></tbody></table>',
    )
  })

  it('keeps code verbatim, also in a fence that is still streaming', () => {
    expect(renderMarkdown('```robot\nLog    **x**\n```')).toBe('<pre><code>Log    **x**</code></pre>')
    expect(renderMarkdown('```\n*** Test Cases ***')).toBe('<pre><code>*** Test Cases ***</code></pre>')
    expect(renderMarkdown('use `a * b * c`')).toBe('<p>use <code>a * b * c</code></p>')
  })

  it('never emits markup from the text: no HTML, no links', () => {
    const html = renderMarkdown('<img src=x onerror=alert(1)> [x](javascript:alert(1)) <b>')
    expect(html).not.toContain('<img')
    expect(html).not.toContain('<a')
    expect(html).not.toContain('<b>')
    expect(html).toContain('&lt;img')
  })
})
