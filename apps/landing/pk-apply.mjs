// Applies the PayKavach premium layer to apps/landing/static/index.html.
// Idempotent: safe to run more than once. Run from the repo root:
//   node apps/landing/pk-apply.mjs
import { readFileSync, writeFileSync } from 'node:fs'

const FILE = 'apps/landing/static/index.html'
const read = (p) => readFileSync(p, 'utf8')
let html = read(FILE)
const log = []

function must(cond, msg) { if (!cond) { console.error('ABORT:', msg); process.exit(1) } }

// 1) Stylesheet + script, once.
if (!html.includes('/pk/premium.css')) {
  html = html.replace('</head>', '<link rel="stylesheet" href="/pk/premium.css">\n</head>')
  log.push('linked premium.css')
}
if (!html.includes('/pk/premium.js')) {
  html = html.replace('</body>', '<script src="/pk/premium.js" defer></script>\n</body>')
  log.push('linked premium.js')
}

// 2) Replace the original site header with the new one.
if (!html.includes('id="pk-header"')) {
  const start = html.indexOf('<header class="_siteHeader_aukpd_1"')
  must(start >= 0, 'original header not found')
  const end = html.indexOf('</header>', start)
  must(end > start, 'original header end not found')
  html = html.slice(0, start) + read('apps/landing/static/pk/header.html').trim() + html.slice(end + '</header>'.length)
  log.push('replaced header')
}

// 3) Insert the new sections after the last 3D-bound section group, replace the old footer.
if (!html.includes('id="pk-platform"')) {
  const footStart = html.indexOf('<footer class="_siteFooter_cl0m3_1"')
  must(footStart >= 0, 'original footer not found')
  const footEnd = html.indexOf('</footer>', footStart)
  must(footEnd > footStart, 'original footer end not found')
  html = html.slice(0, footStart) + read('apps/landing/static/pk/sections.html').trim() + html.slice(footEnd + '</footer>'.length)
  log.push('inserted sections + footer')
}

// 4) Remove the old newsletter CTA block (it posted to Tempo's form) — keep its section wrapper.
const oldCta = html.match(/<section class="_imageTextOverlay_9kfdq_1">[\s\S]*?<\/section>/)
if (oldCta) { html = html.replace(oldCta[0], ''); log.push('removed old newsletter CTA') }

// 5) Gradient accent on the last words of the hero headline.
const H1_OLD = 'Autonomous defense built for real-time payment networks</h1>'
if (html.includes(H1_OLD)) {
  html = html.replace(H1_OLD, 'Autonomous defense built for <span class="pk-grad-text">real-time payment networks</span></h1>')
  log.push('hero headline accent')
}

// 6) Hero copy and secondary CTA: point to real features, drop leftover Tempo analytics labels.
html = html
  .replace('See what\'s new: Autonomous Multi-Agent Defense ↗', 'New: Voice Guardian with Deepgram ↗')
  .replace(/data-analytics-cta-text="See how companies are using Tempo"/g, 'data-analytics-cta-text="Explore the graph"')
  .replace(/data-analytics-cta-text="About Tempo"/g, 'data-analytics-cta-text="Explore architecture"')
  .replace('>Open SOC Analyst Console<', '>Explore the 3D graph<')
html = html.replace(/(<a href=")\/main\/(" class="type:button _linkArrow_h5j1w_1"[^>]*>Explore the 3D graph)/, '$1/universe/$2')
html = html.replace(/(<a href=")\/main\/(" class="type:button _heroBanner_148bq_1")/, '$1#pk-voice$2')

writeFileSync(FILE, html)
console.log(log.length ? log.join('\n') : 'nothing to do (already applied)')
