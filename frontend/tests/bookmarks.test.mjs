import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';
import ts from 'typescript';

const source = await readFile(new URL('../src/lib/bookmarks.ts', import.meta.url), 'utf8');
const js = ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ES2022 } }).outputText;
const { bookmarkTime, parseBookmarkTime } = await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);

test('bookmark times accept seconds and minute timestamps with millisecond precision', () => {
  assert.equal(parseBookmarkTime('1:23.5'), 83.5);
  assert.equal(parseBookmarkTime('83.125'), 83.125);
  assert.equal(parseBookmarkTime(' 0:00 '), 0);
  assert.equal(parseBookmarkTime('30:00'), 1800);
  for (const value of ['', '-1', 'Infinity', 'NaN', '1:60', '1:20:30', '12abc', '1.0001']) {
    assert.equal(parseBookmarkTime(value), null, value);
  }
});

test('displayed bookmark times round-trip and carry across minute boundaries', () => {
  assert.equal(bookmarkTime(83.125), '1:23.125');
  assert.equal(bookmarkTime(59.9998), '1:00');
  assert.equal(bookmarkTime(0), '0:00');
  for (const value of [0, 0.001, 83.125, 120.5, 1800]) {
    assert.equal(parseBookmarkTime(bookmarkTime(value)), value);
  }
});
