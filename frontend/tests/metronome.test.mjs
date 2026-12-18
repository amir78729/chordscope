import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';
import ts from 'typescript';

// Reuse the installed TypeScript compiler; no test runtime dependency is needed.
const source = await readFile(new URL('../src/lib/metronome.ts', import.meta.url), 'utf8');
const js = ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ES2022 } }).outputText;
const { nextBeat, Metronome } = await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);

test('beat grid supports decimal BPM, signed offsets, and seeks', () => {
  const grid = { bpm: 120, anchor: 0.25, offsetMs: 0 };
  assert.equal(nextBeat(0, grid), 0.25);
  assert.equal(nextBeat(1.3, grid), 1.75);
  assert.equal(nextBeat(0.75, grid), 0.75);
  assert.equal(nextBeat(0, { ...grid, offsetMs: 100 }), 0.35);
  assert.ok(Math.abs(nextBeat(0, { ...grid, offsetMs: -100 }) - 0.15) < 1e-9);
  assert.equal(nextBeat(0, { ...grid, offsetMs: -500 }), 0.25);
  const decimal = nextBeat(100, { bpm: 98.25, anchor: 0.123, offsetMs: -125.5 });
  assert.ok(decimal >= 100 && decimal < 100 + 60 / 98.25);
  assert.equal(nextBeat(0, { ...grid, bpm: 0 }), null);
  assert.equal(nextBeat(0, { ...grid, offsetMs: Infinity }), null);
});

function audioContext() {
  const oscillators = [];
  const gains = [];
  const param = () => ({ value: 0, setValueAtTime() {}, exponentialRampToValueAtTime() {} });
  const context = {
    currentTime: 0, state: 'running', baseLatency: 0, outputLatency: 0, destination: {},
    createGain() {
      const gain = { gain: param(), connect() {}, disconnect() { this.disconnected = true; } };
      gains.push(gain);
      return gain;
    },
    createOscillator() {
      const oscillator = { frequency: param(), connect() {}, disconnect() {},
        start(at) { this.at = at; }, stop() { this.stops = (this.stops ?? 0) + 1; } };
      oscillators.push(oscillator);
      return oscillator;
    },
  };
  return { context, oscillators, gains };
}

test('scheduler avoids duplicate clicks, cancels on pause, and resumes on grid', () => {
  const { context, oscillators, gains } = audioContext();
  const scheduler = new Metronome(context);
  const grid = { bpm: 120, anchor: 0.1, offsetMs: 0 };
  scheduler.setVolume(0.3);
  assert.equal(gains[0].gain.value, 0.3);
  scheduler.tick(0, 10, grid);
  assert.equal(oscillators.length, 1);
  context.currentTime = 0.025;
  scheduler.tick(0.025, 10, grid);
  assert.equal(oscillators.length, 1);
  scheduler.stop();
  assert.equal(oscillators[0].stops, 2);
  assert.equal(gains[1].disconnected, true);
  scheduler.tick(0.025, 10, grid);
  assert.equal(oscillators.length, 2);
  scheduler.dispose();
  assert.equal(gains[0].disconnected, true);
});

test('seek cancels old clicks and schedules against the new media position', () => {
  const { context, oscillators } = audioContext();
  const scheduler = new Metronome(context);
  const grid = { bpm: 120, anchor: 0.1, offsetMs: 0 };
  scheduler.tick(0, 10, grid);
  context.currentTime = 0.025;
  scheduler.tick(5.025, 10, grid);
  assert.equal(oscillators[0].stops, 2);
  assert.equal(oscillators.length, 2);
  assert.ok(Math.abs(oscillators[1].at - 0.1) < 1e-9);
  scheduler.stop();
  scheduler.tick(10, 10, grid);
  assert.equal(oscillators.length, 2);
});

test('audio latency is compensated and suspended contexts produce no clicks', () => {
  const { context, oscillators } = audioContext();
  context.baseLatency = 0.02;
  context.outputLatency = 0.03;
  const scheduler = new Metronome(context);
  scheduler.tick(0, 10, { bpm: 120, anchor: 0.1, offsetMs: 0 });
  assert.ok(Math.abs(oscillators[0].at - 0.05) < 1e-9);
  scheduler.stop();
  context.state = 'suspended';
  scheduler.tick(0, 10, { bpm: 120, anchor: 0.1, offsetMs: 0 });
  assert.equal(oscillators.length, 1);
});
