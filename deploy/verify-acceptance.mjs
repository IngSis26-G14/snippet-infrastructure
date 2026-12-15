// Run from the checked-out UI. The baseline stays in the release repository.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {createRequire} from 'node:module'
import {resolve} from 'node:path'

const fromUI = createRequire(resolve('package.json'))
const ts = fromUI('typescript')
const {scenarios} = JSON.parse(readFileSync(new URL('./acceptance-baseline.json', import.meta.url)))
const count = Object.values(scenarios).flat().length
assert.equal(count, 13)

for (const [file, expected] of Object.entries(scenarios)) {
  const source = ts.createSourceFile(file, readFileSync(file, 'utf8'), ts.ScriptTarget.Latest)
  const found = []
  function visit(node) {
    if (ts.isCallExpression(node)) {
      const call = node.expression.getText(source)
      assert.doesNotMatch(call, /(?:^|\.)(?:skip|only|xit|xdescribe|xcontext|xspecify)$/, file)
      if (call === 'it') {
        const [title, body] = node.arguments
        assert.ok(ts.isStringLiteral(title) && body, 'Expected a named test with a body in ' + file)
        found.push(title.text.trim())
      }
    }
    ts.forEachChild(node, visit)
  }
  visit(source)
  assert.deepEqual(found.sort(), [...expected].sort(), file)
}
console.log('Acceptance inventory verified: ' + count + ' scenarios')

if (process.argv.includes('--run')) {
  // No spec filter. Do not print runner config, error objects or credentials.
  const result = await fromUI('cypress').run({browser: 'electron', quiet: true}).catch(() => null)
  if (!Array.isArray(result?.runs)) {
    console.error('Acceptance gate failed: Cypress did not complete')
    process.exit(1)
  }
  for (const [file, expected] of Object.entries(scenarios)) {
    const run = result.runs.find(item => item.spec.relative === file)
    const passed = (run?.tests ?? []).filter(test => test.state === 'passed')
      .map(test => test.title.at(-1).trim())
    console.log('Acceptance result ' + file + ' ' + passed.length + '/' + expected.length)
    if (run?.error) process.exitCode = 1
    for (const title of expected) {
      if (passed.includes(title)) continue
      const test = run?.tests?.find(item => item.title.at(-1).trim() === title)
      const state = ['skipped', 'pending', 'failed'].includes(test?.state) ? test.state : 'missing'
      console.error('Acceptance gate failed: ' + file + ' / ' + title + ' (' + state + ')')
      process.exitCode = 1
    }
  }
  if (result.totalFailed || result.totalSkipped || result.totalPending || result.totalPassed < count) {
    process.exitCode = 1
  }
  if (process.exitCode) console.error('Acceptance gate failed')
}
