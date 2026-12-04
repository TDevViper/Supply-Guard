import fs from 'node:fs'
import path from 'node:path'

const MAX_ENTRY_BYTES = 250 * 1024 // 250 KB raw budget (down from 779 KB monolithic bundle)
const distDir = path.resolve(import.meta.dirname, '..', 'dist')
const htmlPath = path.join(distDir, 'index.html')

if (!fs.existsSync(htmlPath)) {
  console.error('dist/index.html not found — run npm run build first.')
  process.exit(1)
}

const html = fs.readFileSync(htmlPath, 'utf8')
const match = html.match(/src="\/(assets\/index-[^"]+\.js)"/)
if (!match) {
  console.error('Could not locate entry JS asset in dist/index.html')
  process.exit(1)
}

const entryRel = match[1]
const entryPath = path.join(distDir, entryRel)
const sizeBytes = fs.statSync(entryPath).size
const sizeKb = (sizeBytes / 1024).toFixed(2)
const maxKb = (MAX_ENTRY_BYTES / 1024).toFixed(0)

console.log(`Entry bundle ${entryRel}: ${sizeKb} KB (budget: <= ${maxKb} KB)`)
if (sizeBytes > MAX_ENTRY_BYTES) {
  console.error(`Bundle budget exceeded: ${sizeKb} KB > ${maxKb} KB`)
  process.exit(1)
}
