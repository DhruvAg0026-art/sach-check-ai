import { execFileSync } from 'node:child_process'
import { writeFileSync } from 'node:fs'
import openapiTS, { astToString } from 'openapi-typescript'
const python = process.platform === 'win32' ? 'venv/Scripts/python.exe' : 'venv/bin/python'
const source = execFileSync(
  python,
  ['-X', 'utf8', '-c', 'import json,main;print(json.dumps(main.app.openapi()))'],
  { cwd: '../backend', encoding: 'utf8', maxBuffer: 4000000 },
)
const api = JSON.parse(source)
const tree = await openapiTS(api, { defaultNonNullable: false })
writeFileSync(
  'src/contracts.d.ts',
  '// Generated from main.app.openapi() by npm run contracts.\n' + astToString(tree),
)
