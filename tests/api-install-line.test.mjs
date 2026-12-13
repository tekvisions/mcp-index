import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const lib = require('../api/lib.js');

test('installLine adds registry package arguments (BrainOS serve) and keeps bare packages unchanged', () => {
  assert.equal(lib.installLine({ transport: 'Local', pkg: 'brain-os', npx_args: ['brain-os', 'serve'] }).command, 'npx -y brain-os serve');
  assert.equal(lib.installLine({ transport: 'Local', pkg: '@playwright/mcp', npx_args: null }).command, 'npx -y @playwright/mcp');
  assert.equal(lib.installLine({ transport: 'Local', pkg: '@playwright/mcp' }).command, 'npx -y @playwright/mcp');
});
