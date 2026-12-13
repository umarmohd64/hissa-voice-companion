// Voice: listening (browser recognition or recorded audio sent to AI transcription) and speaking
// (natural neural voice from the server, falling back to the device voice).
import { api } from './api.js';

const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
export const browserRecognition = Boolean(SR);

export class Listener {
  constructor(hooks) {
    this.h = hooks;
    this.active = false;
    this.rec = null;
    this.stream = null;
    this.raf = 0;
  }

  get supported() { return browserRecognition || this.aiUsable(); }

  aiUsable() {
    return this.h.aiAvailable() && Boolean(window.MediaRecorder && navigator.mediaDevices && navigator.mediaDevices.getUserMedia) && Date.now() > (this.aiDownUntil || 0);
  }

  // AI transcription (Whisper) is the primary path because it understands Indian languages far better than the
  // browser's recogniser; the browser recogniser is the automatic backup when AI is off, busy or unsupported.
  pickPath() {
    const mode = this.h.mode();
    const ai = this.aiUsable();
    if (mode === 'browser' && browserRecognition) return 'browser';
    if (ai && mode !== 'browser') return 'ai';
    if (browserRecognition) return 'browser';
    return null;
  }

  async start() {
    if (this.active) return;
    const path = this.pickPath();
    if (!path) { this.h.onError(window.isSecureContext ? 'err_no_recog' : 'err_insecure'); return; }
    this.active = true;
    this.finalText = '';
    this.delivered = false;
    this.manualStop = false;
    if (path === 'browser') this.startBrowser();
    else await this.startAi();
  }

  stop() {
    if (!this.active) return;
    this.manualStop = true;
    try { this.rec && this.rec.stop(); } catch (e) { /* already stopped */ }
    if (this.recorder && this.recorder.state !== 'inactive') this.recorder.stop();
    else this.cleanup();
  }

  deliver(text) {
    if (this.delivered) return;
    this.delivered = true;
    this.active = false;
    this.h.onState('idle');
    if (text && text.trim()) this.h.onFinal(text.trim());
  }

  fail(key) {
    this.cleanup();
    this.active = false;
    this.delivered = true;
    this.h.onState('idle');
    this.h.onError(key);
  }

  startBrowser() {
    const rec = new SR();
    this.rec = rec;
    rec.lang = this.h.locale();
    rec.interimResults = true;
    rec.continuous = false;
    rec.maxAlternatives = 1;
    rec.onstart = () => this.h.onState('listening');
    rec.onresult = (event) => {
      let interim = '';
      for (let i = event.resultIndex; i < event.results.length; i += 1) {
        const text = event.results[i][0].transcript;
        if (event.results[i].isFinal) this.finalText += text;
        else interim += text;
      }
      this.h.onInterim(this.finalText + interim);
      if (this.finalText.trim() && event.results[event.results.length - 1].isFinal) { try { rec.stop(); } catch (e) { /* ignore */ } }
    };
    rec.onerror = (event) => {
      if (event.error === 'aborted') return;
      const canFallBack = this.h.aiAvailable() && ['network', 'service-not-allowed', 'language-not-supported'].includes(event.error);
      if (canFallBack) { this.active = false; this.delivered = true; this.startAiFallback(); return; }
      const map = { 'no-speech': 'err_no_speech', 'not-allowed': 'err_mic_blocked', 'service-not-allowed': 'err_mic_blocked', 'audio-capture': 'err_no_mic', network: 'err_stt_down' };
      this.fail(map[event.error] || 'err_stt_down');
    };
    rec.onend = () => { if (!this.delivered) this.deliver(this.finalText); };
    try { rec.start(); } catch (e) { this.fail('err_stt_down'); }
  }

  async startAiFallback() {
    this.active = true;
    this.finalText = '';
    this.delivered = false;
    await this.startAi();
  }

  async startAi() {
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, channelCount: 1 } });
    } catch (e) {
      this.fail(e && e.name === 'NotFoundError' ? 'err_no_mic' : 'err_mic_blocked');
      return;
    }
    this.stream = stream;
    const Ctx = window.AudioContext || window.webkitAudioContext;
    const ctx = new Ctx();
    this.ctx = ctx;
    // iOS Safari starts audio contexts suspended; without resuming, the level meter reads silence.
    try { await ctx.resume(); } catch (e) { /* handled by the timed fallback below */ }
    const meterOk = ctx.state === 'running';
    const analyser = ctx.createAnalyser();
    analyser.fftSize = 1024;
    ctx.createMediaStreamSource(stream).connect(analyser);
    const mime = ['audio/webm;codecs=opus', 'audio/webm', 'audio/ogg;codecs=opus', 'audio/mp4'].find((m) => window.MediaRecorder && MediaRecorder.isTypeSupported(m)) || '';
    const chunks = [];
    let recorder;
    try { recorder = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined); } catch (e) { this.fail('err_no_recog'); return; }
    this.recorder = recorder;
    recorder.ondataavailable = (e) => { if (e.data && e.data.size) chunks.push(e.data); };
    recorder.onstop = async () => {
      cancelAnimationFrame(this.raf);
      const type = recorder.mimeType || mime || 'audio/webm';
      const heldFor = performance.now() - this.t0;
      this.cleanup();
      if (this.cancelled) return;
      // A manual stop is trusted even when the silence detector was too strict for a quiet microphone.
      if (!this.heardSpeech && !(this.manualStop && heldFor > 700)) { this.fail('err_no_speech'); return; }
      this.h.onState('thinking');
      try {
        const out = await api.audio(`/api/stt?language=${encodeURIComponent(this.h.aiLang())}`, new Blob(chunks, { type }), type, { timeout: 25000 });
        this.h.onInterim(out.text);
        out.text ? this.deliver(out.text) : this.fail('err_no_speech');
      } catch (err) {
        if (err.offline) { this.fail('err_offline'); return; }
        // Server-side transcription is down or rate-limited: use the browser recogniser for the next tries.
        this.aiDownUntil = Date.now() + 25000;
        this.fail(browserRecognition ? 'err_stt_slow' : 'err_stt_down');
      }
    };
    this.heardSpeech = false;
    this.cancelled = false;
    recorder.start(250);
    this.h.onState('listening');
    const buf = new Float32Array(analyser.fftSize);
    const t0 = performance.now();
    this.t0 = t0;
    let lastVoice = t0;
    let floor = 0.004;
    let loud = 0;
    const tick = () => {
      analyser.getFloatTimeDomainData(buf);
      let sum = 0;
      for (let i = 0; i < buf.length; i += 1) sum += buf[i] * buf[i];
      const rms = Math.sqrt(sum / buf.length);
      this.h.onLevel(Math.min(1, rms * 9));
      const now = performance.now();
      // Learn the room's noise level during the first 400 ms, then treat clearly louder sound as speech.
      if (now - t0 < 400) floor = Math.max(floor, Math.min(rms, 0.03));
      const threshold = Math.max(0.011, floor * 2.4 + 0.004);
      loud = rms > threshold ? loud + 1 : 0;
      if (loud >= 3) { this.heardSpeech = true; lastVoice = now; }
      else if (this.heardSpeech && rms > threshold) lastVoice = now;
      const silentFor = now - lastVoice;
      // If the level meter cannot run on this device, record for a fixed 7 s (or until the user taps stop).
      if (!meterOk) { this.heardSpeech = true; if (now - t0 > 7000) { if (recorder.state !== 'inactive') recorder.stop(); return; } this.raf = requestAnimationFrame(tick); return; }
      if ((this.heardSpeech && silentFor > 1500) || (!this.heardSpeech && now - t0 > 8000) || now - t0 > 20000) {
        if (recorder.state !== 'inactive') recorder.stop();
        return;
      }
      this.raf = requestAnimationFrame(tick);
    };
    this.raf = requestAnimationFrame(tick);
  }

  cleanup() {
    cancelAnimationFrame(this.raf);
    if (this.stream) this.stream.getTracks().forEach((t) => t.stop());
    if (this.ctx && this.ctx.state !== 'closed') this.ctx.close().catch(() => {});
    this.stream = null;
    this.ctx = null;
    this.h.onLevel(0);
  }

  cancel() {
    this.cancelled = true;
    this.delivered = true;
    try { this.rec && this.rec.abort(); } catch (e) { /* ignore */ }
    if (this.recorder && this.recorder.state !== 'inactive') this.recorder.stop();
    this.cleanup();
    this.active = false;
  }
}

const MARATHI_WORDS = ('शून्य एक दोन तीन चार पाच सहा सात आठ नऊ दहा अकरा बारा तेरा चौदा पंधरा सोळा सतरा अठरा एकोणीस वीस '
  + 'एकवीस बावीस तेवीस चोवीस पंचवीस सव्वीस सत्तावीस अठ्ठावीस एकोणतीस तीस एकतीस बत्तीस तेहतीस चौतीस पस्तीस छत्तीस सदतीस अडतीस एकोणचाळीस चाळीस '
  + 'एक्केचाळीस बेचाळीस त्रेचाळीस चव्वेचाळीस पंचेचाळीस सेहेचाळीस सत्तेचाळीस अठ्ठेचाळीस एकोणपन्नास पन्नास '
  + 'एकावन्न बावन्न त्रेपन्न चोपन्न पंचावन्न छप्पन्न सत्तावन्न अठ्ठावन्न एकोणसाठ साठ '
  + 'एकसष्ट बासष्ट त्रेसष्ट चौसष्ट पासष्ट सहासष्ट सदुसष्ट अडुसष्ट एकोणसत्तर सत्तर '
  + 'एक्काहत्तर बाहत्तर त्र्याहत्तर चौऱ्याहत्तर पंच्याहत्तर शहात्तर सत्त्याहत्तर अठ्ठ्याहत्तर एकोणऐंशी ऐंशी '
  + 'एक्क्याऐंशी ब्याऐंशी त्र्याऐंशी चौऱ्याऐंशी पंच्याऐंशी शहाऐंशी सत्त्याऐंशी अठ्ठ्याऐंशी एकोणनव्वद नव्वद '
  + 'एक्क्याण्णव ब्याण्णव त्र्याण्णव चौऱ्याण्णव पंच्याण्णव शहाण्णव सत्त्याण्णव अठ्ठ्याण्णव नव्व्याण्णव शंभर').split(' ');

// A Hindi voice reading Marathi would say digits the Hindi way, so spell them in Marathi.
function marathiNumbers(text) {
  return text.replace(/\d+(?:\.\d+)?/g, (match) => {
    const [whole, fraction] = match.split('.');
    if (Number(whole) > 100) return match;
    const spoken = MARATHI_WORDS[Number(whole)];
    return fraction ? `${spoken} पूर्णांक ${[...fraction].map((d) => MARATHI_WORDS[Number(d)]).join(' ')}` : spoken;
  });
}

const norm = (l) => String(l || '').toLowerCase().replace('_', '-');

export class Speaker {
  constructor(hooks) {
    this.h = hooks;
    this.token = 0;
    this.audio = null;
    this.voices = [];
    this.neuralDownUntil = 0;
    if ('speechSynthesis' in window) {
      this.refresh();
      window.speechSynthesis.addEventListener('voiceschanged', () => this.refresh());
    }
  }

  refresh() { if ('speechSynthesis' in window) this.voices = window.speechSynthesis.getVoices(); }

  voicesReady() {
    return new Promise((resolve) => {
      this.refresh();
      if (this.voices.length || !('speechSynthesis' in window)) { resolve(); return; }
      const done = () => { this.refresh(); resolve(); };
      window.speechSynthesis.addEventListener('voiceschanged', done, { once: true });
      setTimeout(done, 1500);
    });
  }

  findVoice(locale) {
    const want = norm(locale);
    const same = this.voices.filter((v) => norm(v.lang).split('-')[0] === want.split('-')[0]);
    return same.find((v) => norm(v.lang) === want) || same[0] || null;
  }

  stop() {
    this.token += 1;
    if (this.audio) { this.audio.pause(); this.audio = null; }
    if ('speechSynthesis' in window) window.speechSynthesis.cancel();
    this.h.onState(false);
  }

  async say(text, lang) {
    if (!text || this.h.pref() === 'off') return;
    this.stop();
    const token = this.token;
    this.h.onNotice('');
    const useNeural = this.h.pref() === 'natural' && this.h.neuralOk() && Date.now() > this.neuralDownUntil;
    if (useNeural) {
      try {
        const blob = await api.post('/api/tts', { text, language: lang }, { timeout: 15000 });
        if (token !== this.token) return;
        await this.playBlob(blob, token);
        return;
      } catch (err) {
        if (token !== this.token) return;
        this.neuralDownUntil = Date.now() + 60000;
      }
    }
    await this.deviceSpeak(text, lang, token);
  }

  // iOS/Safari only allow audio that was unlocked inside a user gesture, so the first tap primes one reusable player.
  unlock() {
    if (this.unlocked) return;
    this.unlocked = true;
    try {
      this.el = new Audio('data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQAAAAA=');
      this.el.play().catch(() => {});
      if ('speechSynthesis' in window) window.speechSynthesis.speak(new SpeechSynthesisUtterance(''));
    } catch (e) { /* best effort */ }
  }

  playBlob(blob, token) {
    return new Promise((resolve, reject) => {
      const url = URL.createObjectURL(blob);
      const audio = this.el || new Audio();
      this.audio = audio;
      audio.src = url;
      const done = () => { URL.revokeObjectURL(url); if (this.audio === audio) this.audio = null; if (token === this.token) this.h.onState(false); resolve(); };
      audio.onended = done;
      audio.onerror = () => { URL.revokeObjectURL(url); reject(new Error('audio')); };
      this.h.onState(true);
      audio.play().catch((e) => { this.h.onState(false); reject(e); });
    });
  }

  async deviceSpeak(text, lang, token) {
    if (!('speechSynthesis' in window)) return;
    await this.voicesReady();
    if (token !== this.token) return;
    const locale = this.h.recogLocale(lang);
    let voice = this.findVoice(locale);
    let spoken = text;
    if (!voice && (lang === 'mr' || lang === 'bho')) {
      voice = this.findVoice('hi-IN');
      if (voice) { this.h.onNotice('voice_hi_fallback'); if (lang === 'mr') spoken = marathiNumbers(spoken); }
    }
    if (!voice && lang !== 'en') { this.h.onNotice('voice_no_device'); return; }
    const sentences = spoken.split(/(?<=[।?!])\s+|(?<=\.)\s+/).filter(Boolean);
    await new Promise((resolve) => {
      let left = sentences.length;
      if (!left) { resolve(); return; }
      this.h.onState(true);
      sentences.forEach((sentence) => {
        const u = new SpeechSynthesisUtterance(sentence);
        u.lang = voice ? voice.lang : locale;
        if (voice) u.voice = voice;
        u.rate = 0.94;
        const end = () => { left -= 1; if (left <= 0) { if (token === this.token) this.h.onState(false); resolve(); } };
        u.onend = end;
        u.onerror = end;
        window.speechSynthesis.speak(u);
      });
    });
  }
}
