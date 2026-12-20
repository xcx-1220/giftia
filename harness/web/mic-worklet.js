'use strict';

// Capture mono blocks without routing the microphone to the speakers.
class PrivateUtterance extends AudioWorkletProcessor {
  constructor() {
    super();
    this.samples = new Float32Array(Math.max(128, Math.round(sampleRate * .02)));
    this.used = 0;
  }
  process(inputs) {
    const data = inputs[0]?.[0];
    if (!data) return true;
    for (const value of data) {
      this.samples[this.used++] = value;
      if (this.used === this.samples.length) {
        this.port.postMessage(this.samples);
        this.used = 0;
      }
    }
    return true;
  }
}
registerProcessor('xiyin-private-utterance', PrivateUtterance);
