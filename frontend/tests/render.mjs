// Exercise the actual TSX components without a browser or a development server.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {registerHooks} from 'node:module'
import {test} from 'node:test'
import ts from 'typescript'
import {createElement as h} from 'react'
import {renderToStaticMarkup as render} from 'react-dom/server'
import {MemoryRouter} from 'react-router-dom'

registerHooks({
  resolve(specifier, context, next) {
    if (context.parentURL?.endsWith('/src/login.tsx') && specifier === './ui') return next('./ui.tsx', context)
    return next(specifier === './api' && /\/src\/(ui|login)\.tsx$/.test(context.parentURL)
      ? './api.ts' : specifier, context)
  },
  load(url, context, next) {
    if (!/\/src\/(ui\.tsx|login\.tsx|api\.ts)$/.test(url)) return next(url, context)
    const source = ts.transpileModule(readFileSync(new URL(url), 'utf8'), {
      fileName: url,
      compilerOptions: {target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext, jsx: ts.JsxEmit.ReactJSX}
    }).outputText
    return {format: 'module', source, shortCircuit: true}
  }
})
const {Chip, Table, Input, List} = await import('../src/ui.tsx')
test('status includes readable text', () => {
  assert.match(render(h(Chip,{value:'in_progress'})), />In progress</)
})
test('empty ticket list has a message', () => {
  assert.match(render(h(Table,{items:[]})), /No tickets yet/)
})
test('ticket rows escape subjects and link to the ticket', () => {
  const item={id:9,ticket_number:'OPS-000009',subject:'<img>',priority:'high',status:'open'}
  const html=render(h(MemoryRouter,null,h(Table,{items:[item]})))
  for (const text of ['&lt;img&gt;', 'href="/tickets/9"', 'Unassigned', 'High', 'Open']) assert.ok(html.includes(text),text)
})
test('subject input exposes label, required and length limits', () => {
  const html=render(h(Input,{name:'subject',min:5,max:150}))
  for (const text of ['<label>Subject','required','minLength="5"','maxLength="150"']) assert.ok(html.includes(text),text)
})
test('pending list is labelled', () => {
  assert.match(render(h(List,{path:'/tickets',rev:0,render:()=>null})), /Loading/)
})

test('login renders the email and password controls and submit button', async () => {
  const {Login} = await import('../src/login.tsx')
  const html = render(h(Login, {onSuccess: () => {}}))
  for (const text of ['IT Support Portal','name="email"','type="email"','name="password"','type="password"','>Sign in<']) {
    assert.ok(html.includes(text), text)
  }
})
