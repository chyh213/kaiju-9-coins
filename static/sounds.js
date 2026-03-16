/**
 * 简单音效（Web Audio API，无需外部文件）
 */
(function() {
  let ctx = null;
  let muted = true;

  function getMuted() {
    try {
      return localStorage.getItem('game_mute') === '1';
    } catch (_) {
      return false;
    }
  }
  function setMuted(v) {
    muted = v;
    try {
      localStorage.setItem('game_mute', v ? '1' : '0');
    } catch (_) {}
  }

  function initCtx() {
    if (ctx) return ctx;
    try {
      ctx = new (window.AudioContext || window.webkitAudioContext)();
    } catch (_) {}
    return ctx;
  }

  function tone(freq, duration, type) {
    if (getMuted()) return;
    var c = initCtx();
    if (!c) return;
    var o = c.createOscillator();
    var g = c.createGain();
    o.connect(g);
    g.connect(c.destination);
    o.frequency.value = freq;
    o.type = type || 'sine';
    g.gain.setValueAtTime(0.12, c.currentTime);
    g.gain.exponentialRampToValueAtTime(0.01, c.currentTime + duration);
    o.start(c.currentTime);
    o.stop(c.currentTime + duration);
  }

  window.sounds = {
    muted: function() { return getMuted(); },
    setMuted: setMuted,
    toggle: function() {
      var next = !getMuted();
      setMuted(next);
      return next;
    },
    click: function() {
      if (getMuted()) return;
      tone(600, 0.06, 'sine');
    },
    bet: function() {
      if (getMuted()) return;
      tone(400, 0.08, 'square');
      setTimeout(function() { tone(550, 0.08, 'square'); }, 80);
    },
    win: function() {
      if (getMuted()) return;
      tone(523, 0.12, 'sine');
      setTimeout(function() { tone(659, 0.12, 'sine'); }, 100);
      setTimeout(function() { tone(784, 0.2, 'sine'); }, 220);
    },
    lose: function() {
      if (getMuted()) return;
      tone(300, 0.15, 'sawtooth');
      setTimeout(function() { tone(250, 0.2, 'sawtooth'); }, 120);
    },
    dayEnd: function() {
      if (getMuted()) return;
      tone(440, 0.1, 'sine');
    }
  };

  muted = getMuted();
})();
