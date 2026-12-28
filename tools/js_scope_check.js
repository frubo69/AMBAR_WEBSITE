#!/usr/bin/env node
// Имена, которых нет: читает файл JS и перечисляет обращения к переменным и
// функциям, нигде не объявленным. Так ловится опечатка в имени или функция,
// которую вырезали, а вызов оставили, — на пути, до которого проверка в
// браузере может и не дойти.
//
//   node --expose-internals tools/js_scope_check.js файл.js [--allow=имя,имя]
//
// Разбор — acorn из самого node (отдельно ставить нечего). Область видимости
// считается по функциям: объявленное в блоке видно во всей функции. От этого
// проверка может пропустить ошибку, но не выдумать её. Код выхода: 0 — чисто,
// 1 — есть неизвестные имена, 3 — разбор недоступен в этой версии node.
'use strict'
const fs = require('fs')

let acorn
try { acorn = require('internal/deps/acorn/acorn/dist/acorn') } catch { acorn = null }
if (!acorn) {
  console.log('разбор недоступен: node без --expose-internals или без встроенного acorn')
  process.exit(3)
}

const args = process.argv.slice(2)
const file = args.find(a => !a.startsWith('--'))
const allow = new Set((args.find(a => a.startsWith('--allow=')) || '--allow=').slice(8).split(',').filter(Boolean))
if (!file) { console.log('нужен путь к файлу'); process.exit(2) }

// Имена среды: язык и браузер. Список закрытый: новое имя — повод посмотреть на него.
const ENV = new Set(`
undefined NaN Infinity globalThis window self document navigator location history screen console performance
crypto localStorage sessionStorage visualViewport innerHeight innerWidth devicePixelRatio
Object Array Number String Boolean Symbol BigInt Math Date JSON RegExp Map Set WeakMap WeakSet Promise Proxy Reflect
Error TypeError RangeError SyntaxError DOMException Intl
ArrayBuffer DataView Uint8Array Uint8ClampedArray Int8Array Int16Array Uint16Array Int32Array Uint32Array
Float32Array Float64Array
parseInt parseFloat isNaN isFinite encodeURIComponent decodeURIComponent encodeURI decodeURI escape unescape
setTimeout clearTimeout setInterval clearInterval requestAnimationFrame cancelAnimationFrame queueMicrotask
requestIdleCallback cancelIdleCallback structuredClone atob btoa fetch alert confirm prompt
getComputedStyle matchMedia getSelection scrollTo open close focus
URL URLSearchParams FormData Blob File FileReader Headers Request Response AbortController
TextEncoder TextDecoder Image Audio Option
MediaRecorder MediaStream AudioContext webkitAudioContext OfflineAudioContext
ResizeObserver MutationObserver IntersectionObserver PerformanceObserver
Event CustomEvent KeyboardEvent PointerEvent MouseEvent TouchEvent InputEvent ClipboardItem
Node Element HTMLElement HTMLCanvasElement HTMLImageElement HTMLInputElement HTMLTextAreaElement
HTMLButtonElement HTMLVideoElement HTMLAudioElement SVGElement DocumentFragment DOMParser XMLSerializer
CSS CSSStyleSheet Path2D OffscreenCanvas ImageData createImageBitmap DOMRect DOMMatrix Range
Notification Worker WebSocket BroadcastChannel
`.split(/\s+/).filter(Boolean))

const src = fs.readFileSync(file, 'utf8')
let ast
try { ast = acorn.parse(src, { ecmaVersion: 'latest', sourceType: 'script', locations: true }) }
catch (e) { console.log('файл не разбирается: ' + e.message); process.exit(2) }

const FUNCS = new Set(['FunctionDeclaration', 'FunctionExpression', 'ArrowFunctionExpression'])
const kids = n => {
  const out = []
  for (const k of Object.keys(n)) {
    if (k === 'type' || k === 'loc' || k === 'start' || k === 'end') continue
    const v = n[k]
    if (Array.isArray(v)) { for (const x of v) if (x && typeof x.type === 'string') out.push(x) }
    else if (v && typeof v.type === 'string') out.push(v)
  }
  return out
}
// Имена, которые вводит образец: параметр, левая часть объявления, разбор объекта.
function names(p, into) {
  if (!p) return
  switch (p.type) {
    case 'Identifier': into.add(p.name); break
    case 'ObjectPattern': for (const q of p.properties) names(q.type === 'RestElement' ? q.argument : q.value, into); break
    case 'ArrayPattern': for (const q of p.elements) names(q, into); break
    case 'AssignmentPattern': names(p.left, into); break
    case 'RestElement': names(p.argument, into); break
  }
}
// Всё объявленное в теле функции, не заходя во вложенные функции.
function declared(node, into) {
  if (!node) return
  if (node.type === 'VariableDeclaration') for (const d of node.declarations) names(d.id, into)
  else if (node.type === 'FunctionDeclaration') { if (node.id) into.add(node.id.name); return }
  else if (node.type === 'ClassDeclaration') { if (node.id) into.add(node.id.name) }
  else if (node.type === 'CatchClause') names(node.param, into)
  else if (FUNCS.has(node.type)) return
  for (const c of kids(node)) declared(c, into)
}

const unknown = new Map()
const seen = (scopes, name) => {
  for (let i = scopes.length - 1; i >= 0; i--) if (scopes[i].has(name)) return true
  return ENV.has(name) || allow.has(name)
}
function ref(id, scopes) {
  if (seen(scopes, id.name)) return
  const at = unknown.get(id.name) || []
  at.push(id.loc.start.line)
  unknown.set(id.name, at)
}
// Образец: имена в нём — объявления, а значения по умолчанию и вычисляемые ключи — выражения.
function pattern(p, scopes) {
  if (!p) return
  switch (p.type) {
    case 'Identifier': break
    case 'ObjectPattern':
      for (const q of p.properties) {
        if (q.type === 'RestElement') pattern(q.argument, scopes)
        else { if (q.computed) walk(q.key, scopes); pattern(q.value, scopes) }
      }
      break
    case 'ArrayPattern': for (const q of p.elements) pattern(q, scopes); break
    case 'AssignmentPattern': pattern(p.left, scopes); walk(p.right, scopes); break
    case 'RestElement': pattern(p.argument, scopes); break
    default: walk(p, scopes)
  }
}
function walk(n, scopes) {
  if (!n) return
  switch (n.type) {
    case 'Identifier': ref(n, scopes); return
    case 'MemberExpression':
      walk(n.object, scopes)
      if (n.computed) walk(n.property, scopes)
      return
    case 'Property':
      if (n.computed) walk(n.key, scopes)
      walk(n.value, scopes)
      return
    case 'MethodDefinition': case 'PropertyDefinition':
      if (n.computed) walk(n.key, scopes)
      walk(n.value, scopes)
      return
    case 'LabeledStatement': walk(n.body, scopes); return
    case 'BreakStatement': case 'ContinueStatement': case 'MetaProperty': return
    case 'VariableDeclarator': pattern(n.id, scopes); walk(n.init, scopes); return
    case 'CatchClause': pattern(n.param, scopes); walk(n.body, scopes); return
    case 'ClassDeclaration': case 'ClassExpression': {
      const own = new Set()
      if (n.id) own.add(n.id.name)
      walk(n.superClass, [...scopes, own]); walk(n.body, [...scopes, own])
      return
    }
    case 'FunctionDeclaration': case 'FunctionExpression': case 'ArrowFunctionExpression': {
      const own = new Set()
      if (n.type !== 'ArrowFunctionExpression') own.add('arguments')
      if (n.type === 'FunctionExpression' && n.id) own.add(n.id.name)
      for (const p of n.params) names(p, own)
      declared(n.body, own)
      const inner = [...scopes, own]
      for (const p of n.params) pattern(p, inner)
      walk(n.body, inner)
      return
    }
  }
  for (const c of kids(n)) walk(c, scopes)
}

const top = new Set()
declared(ast, top)
walk(ast, [top])

if (!unknown.size) { console.log('неизвестных имён нет'); process.exit(0) }
for (const [name, lines] of [...unknown].sort((a, b) => a[0].localeCompare(b[0]))) {
  console.log(`${name}: строки ${[...new Set(lines)].slice(0, 8).join(', ')}${lines.length > 8 ? ' …' : ''}`)
}
console.log(`неизвестных имён: ${unknown.size}`)
process.exit(1)
