// One-off helper: restores the original landing page and every asset it
// references from git history (branch "Prasad", folder UI/) into ./static.
// Run from the repo root:  node apps/landing/restore.mjs
import { execFileSync } from 'node:child_process'
import { mkdirSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'

const REF = 'Prasad'
const OUT = 'apps/landing/static'
const show = (p) => execFileSync('git', ['show', `${REF}:UI/${p}`], { maxBuffer: 64 * 1024 * 1024 })

const html = show('index.html').toString('utf8')
const refs = new Set()
const add = (u) => {
  if (!u || !u.startsWith('/') || u.startsWith('//')) return
  const clean = u.replace(/[?#].*$/, '').replace(/^\//, '')
  if (clean && !['AGENTS.md', 'llms.txt'].includes(clean)) refs.add(clean)
}
for (const m of html.matchAll(/(?:src|href|component-url|renderer-url|poster|content)="(\/[^"#]+)/g)) add(m[1])
for (const m of html.matchAll(/url\((?:&quot;|["'])?(\/[^)"'&]+)/g)) add(m[1])
for (const m of html.matchAll(/srcset="([^"]+)"/g))
  for (const part of m[1].split(',')) add(part.trim().split(/\s+/)[0])

// JS chunks import siblings ("./x.js") and load models/fonts/videos by path at runtime.
const queue = [...refs].filter((r) => r.endsWith('.js'))
while (queue.length) {
  const js = queue.pop()
  let src
  try { src = show(js).toString('utf8') } catch { continue }
  const dir = dirname(js)
  for (const m of src.matchAll(/["'`]\.\/([\w.\-]+\.(?:js|css))(?:\?[^"'`]*)?["'`]/g)) {
    const p = `${dir}/${m[1]}`
    if (!refs.has(p)) { refs.add(p); queue.push(p) }
  }
  for (const m of src.matchAll(/["'`]\/((?:models|textures|fonts|videos|images|content)\/[^"'`?]+)/g)) refs.add(m[1])
}

let ok = 0
const missing = []
writeFileSync(join(OUT, 'index.html'), html)
for (const r of [...refs].sort()) {
  try {
    const buf = show(r)
    mkdirSync(dirname(join(OUT, r)), { recursive: true })
    writeFileSync(join(OUT, r), buf)
    ok++
  } catch { missing.push(r) }
}
console.log(`restored ${ok + 1} files, missing from history: ${missing.length}`)
for (const m of missing) console.log('  missing:', m)
