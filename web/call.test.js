const {test} = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const {readFileSync} = require('node:fs');

const source = readFileSync(`${__dirname}/call.js`, 'utf8');
const tick = () => new Promise(resolve => setImmediate(resolve));

function harness(getMedia, ready = true) {
  const history = {fetch: [], micRequests: 0, stops: 0, recorders: [], notes: []};
  const stream = {getTracks: () => [{stop: () => {history.stops++}}]};
  let now = 0;
  let level = 255;
  let latestFrame;
  class Recorder {
    constructor() { this.state = 'inactive'; this.mimeType = 'audio/webm'; history.recorders.push(this); }
    start() { this.state = 'recording'; }
    stop() {
      this.state = 'inactive';
      const handler = this.onstop;
      if (this.ondataavailable) this.ondataavailable({data: new Blob(['x'.repeat(800)])});
      queueMicrotask(() => handler?.());
    }
  }
  class AudioContext {
    createAnalyser() { return {fftSize: 4, getByteTimeDomainData: values => values.fill(level)}; }
    createMediaStreamSource() { return {connect() {}}; }
    close() { return Promise.resolve(); }
  }
  const window = {MediaRecorder: Recorder, AudioContext};
  vm.runInNewContext(source, {
    window,
    navigator: {mediaDevices: {getUserMedia: () => { history.micRequests++; return getMedia ? getMedia(stream) : Promise.resolve(stream); }}},
    requestAnimationFrame: cb => { latestFrame = cb; return 1; }, cancelAnimationFrame() {},
    Date: {now: () => now}, Blob, FormData, AbortController,
    MediaRecorder: Recorder,
    fetch: async (url, opts) => {
      if (url === "/api/voice/status") return {ok:true,json:async()=>({available:ready,note:'المحرك المحلي مش متاح'})};
      history.fetch.push(opts); return {ok:true,json:async()=>({status:'refused',note:'المحرك المحلي مش متاح'})};
    },
  });
  const call = window.KemetCall.create({onStatus: note => history.notes.push(note)});
  return {call, history, runFrame: (time, value) => { now=time; level=value; latestFrame?.(); }};
}

test('ending a call discards the unsent recording', async () => {
  const {call,history,runFrame}=harness();
  call.start(); await tick(); runFrame(1000,255);
  call.stop(); await tick();
  assert.equal(history.fetch.length,0);
  assert.equal(history.stops,1);
});

test('ending a call before mic permission resolves releases the late mic', async () => {
  let allow;
  const {call,history}=harness(stream => new Promise(resolve => {allow=()=>resolve(stream)}));
  call.start(); await tick(); call.stop(); allow(); await tick();
  assert.equal(history.stops,1);
  assert.equal(history.recorders.length,0);
});

test('an explicit local transcription refusal ends the call instead of reopening the mic', async () => {
  const {call,history,runFrame}=harness();
  call.start(); await tick(); runFrame(500,255); runFrame(1500,128); await tick();
  assert.equal(history.fetch.length,1);
  assert.equal(history.recorders.length,1);
  assert.equal(history.stops,1);
  assert.equal(call.isRunning(),false);
});


test('known unavailability is explained before mic permission or upload', async () => {
  const {call,history}=harness(undefined,false);
  call.start(); await tick();
  assert.equal(history.micRequests,0);
  assert.equal(history.fetch.length,0);
  assert.equal(call.isRunning(),false);
  assert.match(history.notes.join(' '),/مش متاح/);
});
