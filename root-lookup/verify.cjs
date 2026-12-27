// Offline check of the reviewed lookup excerpts. No upstream build or imports.
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { stripTypeScriptTypes } = require('node:module');
const path = require('node:path');
const vm = require('node:vm');

const read = file => readFileSync(path.join(__dirname, file), 'utf8');
const main = read('main.excerpt.ts');
const release = read('release.excerpt.ts');
// Apply just the production hunk to the saved excerpt, checking all context.
const hunk = read('146-root.patch').split('\n@@')[1].split('\n--- a/tests/')[0]
  .split('\n').slice(1);
function side(omit) {
  return hunk.filter(line => !line.startsWith(omit)).map(line => line.slice(1)).join('\n');
}
const before = side('+').trimStart();
assert.ok(main.startsWith(before));
const fixed = side('-').trimStart() + main.slice(before.length);

function compile(source) {
  const js = stripTypeScriptTypes(source.replace('export async function', 'async function'));
  return new vm.Script(js + '\nfindProjectRoot');
}

async function check(label, source) {
  const lookup = compile(source);
  const failures = [];
  let total = 0;
  for (const [platform, api, root] of [
    ['posix', path.posix, '/'],
    ['drive', path.win32, 'X:\\'],
    ['share', path.win32, '\\\\host\\share\\'],
  ]) {
    const dir = api.join(root, 'work');
    const sub = api.join(dir, 'nested');
    const config = api.join(root, '.dev-env.yml');
    const marker = api.join(root, 'package.json');
    const inner = api.join(dir, 'go.mod');
    const cases = [
      ['config', sub, [config], root],
      ['marker', sub, [marker], root],
      ['priority', sub, [inner, config], root],
      ['at-root', root, [config], root],
      ['nearer-config', sub, [api.join(dir, '.dev-env.yml'), config], dir],
      ['nearer-marker', sub, [inner, marker], dir],
      ['no-match', sub, [], sub],
    ];
    for (const [name, start, files, expected] of cases) {
      const seen = new Set();
      const fileExists = async file => {
        assert.ok(!seen.has(file), 'repeated filesystem probe: ' + file);
        seen.add(file);
        return files.includes(file);
      };
      const fn = lookup.runInNewContext({
        path: api, resolvePath: api.resolve, fileExists, process: {cwd: () => sub},
      });
      const actual = await fn(start);
      total++;
      if (actual !== expected) failures.push(platform + '/' + name);
      if (label === 'patched' && name === 'no-match') {
        assert.ok(seen.has(config) && seen.has(marker));
      }
    }
  }
  console.log(label, total - failures.length + '/' + total, failures.join(' '));
  const expectedFailures = label === 'patched' ? [] : ['posix', 'drive', 'share'].flatMap(
    p => ['config', 'marker', 'priority', 'at-root'].map(c => p + '/' + c)
  );
  assert.deepEqual(failures, expectedFailures);
}

(async () => {
  await check('v1.3.0', release);
  await check('main', main);
  await check('patched', fixed);
})().catch(err => { console.error(err); process.exitCode = 1; });
