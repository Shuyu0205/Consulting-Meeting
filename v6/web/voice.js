/* CONTRA local Mandarin dictation. Load once as an ordinary <script>.
   new ContraVoice({onState, onText, onLevel}) -> start(), stop(), cancel(), dispose().
   onText(cumulativeText, {delta, final}) never submits a meeting response.
   Same-origin /voice.js doubles as an AudioWorklet module under a strict CSP. */
(() => {
  'use strict';
  if (typeof registerProcessor === 'function' && typeof AudioWorkletProcessor !== 'undefined') {
    class ContraCapture extends AudioWorkletProcessor {
      constructor() {
        super();
        this.chunk = Math.round(sampleRate * 0.02);
        this.frame = new Float32Array(this.chunk);
        this.length = 0;
        this.stopped = false;
        this.port.onmessage = () => {
          this.stopped = true;
          if (this.length) this.port.postMessage(this.frame.slice(0, this.length));
          this.port.postMessage(null);
        };
      }
      process(inputs) {
        if (this.stopped) return false;
        const input = inputs[0]?.[0];
        if (input) {
          for (let i = 0; i < input.length; i++) {
            this.frame[this.length++] = input[i];
            if (this.length === this.chunk) {
              this.port.postMessage(this.frame, [this.frame.buffer]);
              this.frame = new Float32Array(this.chunk);
              this.length = 0;
            }
          }
        }
        // No output samples: microphone audio must never play through the speakers.
        return true;
      }
    }
    registerProcessor('contra-capture', ContraCapture);
    return;
  }

  const RATE = 16000;
  const FRAME = RATE / 50;
  const URL = '/v6-api/speech';
  const MODULE = document.currentScript?.src || '/voice.js';
  const DEFAULTS = {
    checking: '正在检查工作区语音服务…',
    requesting: '请允许本页使用麦克风，或取消并用键盘输入。',
    recording: '正在听写普通话 · 停顿后显示文字，停止后可修改。',
    transcribing: '收音已停止，正在整理最后一句…',
    ready: '听写已放入草稿。请核对数字、日期和专有名词后再发言。',
    cancelled: '听写已取消，麦克风已关闭。'
  };
  const failure = (message) => Object.assign(new Error(message), {publicMessage: message});
  function reviewClips(run) {
    const numbers = run.text.match(/(?:百分之|第)?[0-9零〇一二两三四五六七八九十百千万亿]+(?:[点.][0-9零〇一二三四五六七八九]+)?(?:[万亿]?(?:港元|美元|元|个月|年|月|日|季度|周|天|页|人|%|成|家|项|个?百分点)|[万亿])|百分之[零〇一二三四五六七八九十百]+/g) || [];
    const terms = [...new Set([...numbers, ...run.review])].filter(s => s && s.length <= 12);
    const result = [];
    for (const item of terms) {
      if (terms.some(t => t !== item && t.includes(item))) continue;
      if (result.length < 4 && result.join('').length + item.length <= 24) result.push(item);
    }
    return result;
  }
  function unlikelyDate(text) {
    // Flag questionable calendar units, never silently replace a number.
    // Relative periods such as “第18月” and “18个月” are valid.
    const month = text.match(/(?:^|[^\d第.])((?:0{1,2}|1[3-9]|[2-9]\d)月)(?!薪|奖金|结)/);
    const day = text.match(/(\d{1,2}月(?:0{1,2}|3[2-9]|[4-9]\d)[日号])/);
    return month?.[1] || day?.[1] || '';
  }
  function explain(error) {
    if (error?.publicMessage) return error.publicMessage;
    switch (error?.name) {
      case 'NotAllowedError':
      case 'SecurityError':
        return '未获麦克风权限。请在浏览器设置中允许本页使用麦克风，或用键盘输入。';
      case 'NotFoundError':
      case 'DevicesNotFoundError':
        return '未找到麦克风，请连接设备或用键盘输入。';
      case 'NotReadableError':
      case 'AbortError':
      case 'TrackStartError':
        return '麦克风被占用或中断，请重试或用键盘输入。';
      default:
        return '无法启动本次听写，请重试或用键盘输入。';
    }
  }

  // A run owns all temporary buffers and fetches. Stale permissions, late recordings
  // and aborted server results must not modify a later draft or restart a microphone.
  class ContraVoice {
    constructor({onState, onText, onLevel} = {}) {
      this.onState = onState || (() => {});
      this.onText = onText || (() => {});
      this.onLevel = onLevel || (() => {});
      this.state = 'idle';
      this.run = null;
      this.disposed = false;
      this._hidden = () => { if (document.hidden) this._leave(); };
      this._blur = () => {
        // A browser permission sheet can briefly take focus before access is granted.
        if (this.recording || this.state === 'checking') this._leave();
      };
      this._leave = () => this.cancel('已离开当前会谈，听写取消，麦克风已关闭。');
      document.addEventListener('visibilitychange', this._hidden);
      document.addEventListener('freeze', this._leave);
      window.addEventListener('pagehide', this._leave);
      window.addEventListener('blur', this._blur);
    }
    get supported() {
      return !!(window.isSecureContext && navigator.mediaDevices?.getUserMedia &&
        (window.AudioContext || window.webkitAudioContext));
    }
    get busy() { return !!this.run; }
    get recording() { return this.state === 'recording'; }

    _state(state, message) {
      this.state = state;
      this.onState({state, message: message || DEFAULTS[state] || '',
                    busy: this.busy, recording: this.recording});
    }
    _active(run) { return run === this.run && !this.disposed; }

    async _request(run, pcm) {
      const headers = {'X-Contra': '4'};
      if (pcm) headers['Content-Type'] = 'application/octet-stream';
      else headers['X-Contra-Prepare'] = '1';
      const timeout = setTimeout(() => this._fail(run, '本工作区转写超时，请重试或用键盘输入。'), pcm ? 30000 : 8000);
      try {
        const response = await fetch(URL, {
          method: pcm ? 'POST' : 'GET', cache: 'no-store', mode: 'same-origin',
          redirect: 'error', credentials: 'same-origin', headers, body: pcm,
          signal: run.abort.signal
        });
        if (!response.ok) {
          throw failure(response.status === 429 ? '工作区正在转写，请稍后重试或用键盘输入。'
            : '工作区语音服务暂不可用，请用键盘输入。');
        }
        return await response.json();
      } catch (error) {
        throw error.publicMessage ? error : failure('无法连接本工作区语音服务，请用键盘输入。');
      } finally {
        clearTimeout(timeout);
      }
    }

    async start() {
      if (this.busy || this.disposed) return false;
      if (!this.supported) {
        this._state('error', window.isSecureContext
          ? '该浏览器不支持麦克风听写，请用键盘输入。'
          : '麦克风需要 HTTPS 或本机页面，请用键盘输入。');
        return false;
      }
      if (document.hidden || !document.hasFocus()) {
        this._state('error', '请在前台打开会谈后启用麦克风，或用键盘输入。');
        return false;
      }
      const run = {
        abort: new AbortController(), text: '', review: [], pending: Promise.resolve(),
        frames: [], levels: [], spoken: 0, silent: 0, quiet: 0,
        tail: new Float32Array(0), stopped: false, ticks: 0
      };
      this.run = run;
      this._state('checking');
      if (!this._active(run)) return false;
      try {
        // Create/resume within the original user gesture, before the async permission step.
        const Context = window.AudioContext || window.webkitAudioContext;
        try { run.ctx = new Context({sampleRate: RATE, latencyHint: 'interactive'}); }
        catch (_) { run.ctx = new Context(); }
        if (run.ctx.state === 'suspended') run.ctx.resume().catch(() => {});
        const info = await this._request(run);
        if (!this._active(run)) return false;
        if (!info.available || info.sampleRate !== RATE) {
          throw failure('本工作区尚未安装普通话模型，请用键盘输入。');
        }
        this._state('requesting');
        if (!this._active(run)) return false;
        const stream = await navigator.mediaDevices.getUserMedia({
          video: false, audio: {channelCount: 1, sampleRate: RATE, echoCancellation: true,
            noiseSuppression: true, autoGainControl: true}
        });
        if (!this._active(run)) {
          stream.getTracks().forEach(track => track.stop());
          return false;
        }
        run.stream = stream;
        if (document.hidden || !document.hasFocus()) {
          this._leave();
          return false;
        }
        const track = stream.getAudioTracks()[0];
        if (!track || track.readyState !== 'live') throw failure('没有可用的麦克风，请用键盘输入。');
        track.onended = () => this._fail(run, '麦克风已断开，请检查设备或用键盘输入。');
        track.onmute = () => {
          clearTimeout(run.mute);
          run.mute = setTimeout(() => this._fail(run, '麦克风已静音，请检查设备或用键盘输入。'), 2000);
        };
        track.onunmute = () => clearTimeout(run.mute);
        run.watchdog = setTimeout(() => this._fail(run, '未收到麦克风信号，请检查权限或用键盘输入。'), 8000);
        if (run.ctx.state === 'suspended') await run.ctx.resume();
        if (!this._active(run)) return false;
        try {
          run.source = run.ctx.createMediaStreamSource(stream);
        } catch (error) {
          // Some browsers accept a 16 kHz context, then reject a microphone
          // whose device rate differs. Reuse the same track at the native rate.
          if (error.name !== 'NotSupportedError' || run.ctx.sampleRate !== RATE) throw error;
          await run.ctx.close();
          if (!this._active(run)) return false;
          run.ctx = new Context();
          if (run.ctx.state === 'suspended') await run.ctx.resume();
          if (!this._active(run)) return false;
          run.source = run.ctx.createMediaStreamSource(stream);
        }
        await this._capture(run);
        if (!this._active(run)) return false;
        if (document.hidden || !document.hasFocus()) { this._leave(); return false; }
        run.sink = run.ctx.createGain();
        run.sink.gain.value = 0;
        run.source.connect(run.node).connect(run.sink).connect(run.ctx.destination);
        run.limit = setTimeout(() => this._stop('本段听写已停止，可核对草稿后继续补充。'), 120000);
        this._state('recording');
        return true;
      } catch (error) {
        this._fail(run, explain(error));
        return false;
      }
    }

    async _capture(run) {
      if (run.ctx.audioWorklet && window.AudioWorkletNode) {
        try {
          await run.ctx.audioWorklet.addModule(MODULE);
          if (!this._active(run)) return;
          run.node = new AudioWorkletNode(run.ctx, 'contra-capture', {
            numberOfInputs: 1, numberOfOutputs: 1, outputChannelCount: [1],
            channelCount: 1, channelCountMode: 'explicit'
          });
          run.node.port.onmessage = (event) => {
            if (event.data === null) run.drain?.();
            else this._audio(run, event.data);
          };
          run.node.onprocessorerror = () => this._fail(run, '麦克风处理已中断，请重试或用键盘输入。');
          return;
        } catch (_) {
          if (!this._active(run)) return;
        }
      }
      // Older WebKit and managed browsers sometimes disable AudioWorklet.
      if (!run.ctx.createScriptProcessor) throw failure('该浏览器无法读取音频，请用键盘输入。');
      run.node = run.ctx.createScriptProcessor(1024, 1, 1);
      run.node.onaudioprocess = event => {
        if (!run.stopped) this._audio(run, event.inputBuffer.getChannelData(0));
      };
    }

    _audio(run, samples) {
      if (!this._active(run) || run.closed) return;
      clearTimeout(run.watchdog);
      if (!run.stopped) {
        run.watchdog = setTimeout(() => this._fail(run, '麦克风信号已中断，请检查设备或用键盘输入。'), 5000);
      }
      let audio = samples;
      // The preferred AudioContext does browser-native resampling to 16 kHz.
      // On a fixed-rate device, integrate each output interval before decimation.
      if (run.ctx.sampleRate !== RATE) {
        const ratio = run.ctx.sampleRate / RATE;
        const values = [];
        let sum = run.sum || 0, width = run.width || 0;
        for (const sample of samples) {
          let remaining = 1;
          while (remaining > 1e-8) {
            const portion = Math.min(ratio - width, remaining);
            width += portion;
            sum += portion * sample;
            remaining -= portion;
            if (width >= ratio - 1e-8) {
              values.push(sum / ratio);
              sum = 0;
              width = 0;
            }
          }
        }
        run.sum = sum;
        run.width = width;
        audio = Float32Array.from(values);
      }
      if (run.tail.length) {
        const joined = new Float32Array(run.tail.length + audio.length);
        joined.set(run.tail);
        joined.set(audio, run.tail.length);
        audio = joined;
      }
      let i = 0;
      for (; i + FRAME <= audio.length; i += FRAME) this._frame(run, audio.slice(i, i + FRAME));
      run.tail = audio.slice(i);
    }

    _frame(run, frame) {
      let energy = 0;
      for (const sample of frame) energy += sample * sample;
      const rms = Math.sqrt(energy / frame.length);
      if (++run.ticks % 4 === 0 && !run.stopped) this.onLevel(Math.min(1, rms * 9));
      const voiced = rms >= 0.0035;
      run.frames.push(frame);
      run.levels.push(rms);
      if (voiced) {
        run.spoken++;
        run.silent = run.quiet = 0;
      } else {
        run.silent++;
        run.quiet++;
      }
      if (!run.spoken && run.frames.length > 12) {
        run.frames.shift();
        run.levels.shift();
      }
      // Give short sentence starts and spoken self-corrections extra context.
      // A manual stop still flushes the buffered audio immediately.
      const boundary = run.silent >= 38 && (run.frames.length >= 165 || run.silent >= 70);
      if (run.spoken && (boundary || (run.frames.length >= 400 && run.silent >= 14))) {
        this._flush(run, Math.max(1, run.frames.length - run.silent + 10), true);
      } else if (run.frames.length >= 750) {
        // Long, uninterrupted speech: split at the quietest 100 ms in the final 3 s.
        let best = Infinity, cut = 700;
        for (let i = 600; i < run.levels.length - 4; i++) {
          const sum = run.levels.slice(i, i + 5).reduce((a, b) => a + b, 0);
          if (sum < best) { best = sum; cut = i + 2; }
        }
        this._flush(run, cut, false);
      }
      if (run.quiet > 750 && !run.stopped) this._stop('长时间未听到发言，麦克风已关闭。请核对已有草稿。');
    }

    _flush(run, count, pause) {
      const frames = run.frames.splice(0, count);
      const levels = run.levels.splice(0, count);
      if (pause) {
        run.frames = run.frames.slice(-12);
        run.levels = run.levels.slice(-12);
      }
      run.spoken = run.levels.filter(x => x >= 0.0035).length;
      run.silent = 0;
      if (levels.filter(x => x >= 0.0035).length < 6) return;
      const pcm = new DataView(new ArrayBuffer(frames.length * FRAME * 2));
      let offset = 0;
      for (const frame of frames) {
        for (const sample of frame) {
          pcm.setInt16(offset, Math.max(-32768, Math.min(32767, Math.round(sample * 32768))), true);
          offset += 2;
        }
      }
      run.pending = run.pending.then(async () => {
        try {
          if (!this._active(run)) return;
          const result = await this._request(run, pcm.buffer);
          if (!this._active(run)) return;
          if (typeof result.text !== 'string') throw failure('语音片段未能转写，请用键盘输入。');
          const piece = result.text.trim();
          if (!piece) { run.missed = true; return; }
          const delimiter = run.pause && run.text && !/[。，、；？！：,.!?;:]$/.test(run.text) ? '，' : '';
          const delta = delimiter + piece;
          run.text += delta;
          run.pause = pause;
          if (Array.isArray(result.review)) {
            run.review.push(...result.review.filter(s => typeof s === 'string' && piece.includes(s)));
          }
          this.onText(run.text, {delta, final: false, review: reviewClips(run)});
        } catch (error) {
          this._fail(run, explain(error));
        } finally {
          new Uint8Array(pcm.buffer).fill(0);
        }
      });
    }

    _releaseTrack(run) {
      clearTimeout(run.watchdog);
      clearTimeout(run.limit);
      clearTimeout(run.mute);
      run.stream?.getTracks().forEach(track => {
        track.onended = track.onmute = track.onunmute = null;
        track.stop();
      });
      run.stream = null;
      this.onLevel(0);
    }
    _close(run) {
      if (run.closed) return;
      run.closed = true;
      this._releaseTrack(run);
      run.drain?.();
      if (run.node?.port) {
        run.node.port.onmessage = null;
        run.node.port.close();
      } else if (run.node) {
        run.node.onaudioprocess = null;
      }
      run.source?.disconnect();
      run.node?.disconnect();
      run.sink?.disconnect();
      if (run.ctx && run.ctx.state !== 'closed') run.ctx.close().catch(() => {});
      run.frames.length = run.levels.length = 0;
      run.tail = new Float32Array(0);
    }
    _finish(run, message) {
      if (!this._active(run)) return '';
      this._close(run);
      this.run = null;
      const review = reviewClips(run);
      if (!message && run.missed) message = '有片段未听清，仅保留已识别文字。请核对并补写。';
      const date = unlikelyDate(run.text);
      if (!message && date) message = '「' + date + '」可能听错了，请先核对日期再发言。';
      if (!message && review.length) {
        message = '听写已放入草稿，请重点核对' + review.map(s => '「' + s + '」').join('、') + '。';
      }
      this.onText(run.text, {delta: '', final: true, review});
      this._state('ready', message);
      return run.text;
    }
    _fail(run, message) {
      if (!this._active(run)) return;
      run.abort.abort();
      if (run.text) {
        this._finish(run, '仅保留已识别片段，请核对并补写。' + message);
      } else {
        this._close(run);
        this.run = null;
        this._state('error', message);
      }
    }
    async _stop(note) {
      const run = this.run;
      if (!run || run.stopped) return '';
      if (!this.recording) { this.cancel(); return ''; }
      run.stopped = true;
      this._releaseTrack(run);
      this._state('transcribing');
      if (run.node?.port) {
        await new Promise(resolve => {
          const timer = setTimeout(resolve, 100);
          run.drain = () => { clearTimeout(timer); resolve(); };
          run.node.port.postMessage('flush');
        });
      }
      if (!this._active(run)) return '';
      if (run.tail.length) {
        const padded = new Float32Array(FRAME);
        padded.set(run.tail);
        this._frame(run, padded);
      }
      this._flush(run, run.frames.length, true);
      this._close(run);
      await run.pending;
      if (!this._active(run)) return '';
      if (!run.text) {
        this._fail(run, '未听清可用发言，麦克风已关闭。请重试或用键盘输入。');
        return '';
      }
      return this._finish(run, note);
    }
    stop() { return this._stop(); }
    cancel(message) {
      const run = this.run;
      if (!run) return;
      this.run = null;
      run.abort.abort();
      this._close(run);
      this._state('cancelled', typeof message === 'string' ? message : '');
    }
    dispose() {
      this.cancel();
      this.disposed = true;
      document.removeEventListener('visibilitychange', this._hidden);
      document.removeEventListener('freeze', this._leave);
      window.removeEventListener('pagehide', this._leave);
      window.removeEventListener('blur', this._blur);
    }
  }
  window.ContraVoice = ContraVoice;
})();
