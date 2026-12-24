/* 손주처럼 쉬운 AI 안내소 — 화면 돕기 스크립트
   글자 크기 3단계, 고대비, 소리로 듣기(Web Speech API + 서버 TTS 보조), 문구 복사,
   느린 응답 안내, 용어 사전 거르기 */
(function () {
  "use strict";

  var root = document.documentElement;
  var FONT_KEY = "gps-font";
  var CONTRAST_KEY = "gps-contrast";
  var FONT_SIZES = ["normal", "large", "xlarge"];

  function safeGet(key) {
    try { return window.localStorage.getItem(key); } catch (e) { return null; }
  }
  function safeSet(key, value) {
    try { window.localStorage.setItem(key, value); } catch (e) { /* 저장 못 해도 동작은 계속 */ }
  }

  function announce(message) {
    var el = document.getElementById("tts-status");
    if (el) { el.textContent = ""; window.setTimeout(function () { el.textContent = message; }, 30); }
  }

  // ---------------------------------------------------------------------
  // 1) 글자 크기 3단계
  // ---------------------------------------------------------------------
  function applyFont(size) {
    if (FONT_SIZES.indexOf(size) < 0) size = "normal";
    root.setAttribute("data-font", size);
    var buttons = document.querySelectorAll("[data-font-set]");
    for (var i = 0; i < buttons.length; i++) {
      buttons[i].setAttribute("aria-pressed", buttons[i].getAttribute("data-font-set") === size ? "true" : "false");
    }
    safeSet(FONT_KEY, size);
    announce("글자 크기를 " + (size === "normal" ? "보통" : size === "large" ? "크게" : "아주 크게") + "로 바꿨어요.");
  }

  function initFont() {
    var saved = safeGet(FONT_KEY) || "normal";
    applyFont(saved);
    var buttons = document.querySelectorAll("[data-font-set]");
    for (var i = 0; i < buttons.length; i++) {
      buttons[i].addEventListener("click", function () {
        applyFont(this.getAttribute("data-font-set"));
      });
    }
  }

  // ---------------------------------------------------------------------
  // 2) 고대비 모드
  // ---------------------------------------------------------------------
  function applyContrast(mode) {
    root.setAttribute("data-contrast", mode === "high" ? "high" : "normal");
    var btn = document.getElementById("contrast-toggle");
    if (btn) {
      var on = mode === "high";
      btn.setAttribute("aria-pressed", on ? "true" : "false");
      btn.textContent = on ? "고대비 끄기" : "고대비 켜기";
    }
    safeSet(CONTRAST_KEY, mode === "high" ? "high" : "normal");
  }

  function initContrast() {
    applyContrast(safeGet(CONTRAST_KEY) || "normal");
    var btn = document.getElementById("contrast-toggle");
    if (btn) {
      btn.addEventListener("click", function () {
        var now = root.getAttribute("data-contrast") === "high" ? "normal" : "high";
        applyContrast(now);
        announce(now === "high" ? "고대비를 켰어요." : "고대비를 껐어요.");
      });
    }
  }

  // ---------------------------------------------------------------------
  // 3) 소리로 듣기 — 아이폰(iOS)에서도 클릭 즉시 재생
  //    - 페이지 전체가 공유하는 HTMLAudioElement 하나(sharedAudio)만 쓴다.
  //    - iOS/iPadOS/모바일은 speechSynthesis를 기다리지 않고 클릭 이벤트 핸들러
  //      안에서 동기적으로 sharedAudio.src = '/api/tts?text=...' 와 play()를
  //      호출해 User Gesture를 유지한다(iOS Safari·인앱 웹뷰·무음 스위치에서도 재생).
  //    - 다음 청크는 onended에서 같은 sharedAudio로 이어 재생한다.
  //    - 데스크톱은 speechSynthesis를 먼저 쓰되, 클릭 순간 0.05초 무음 WAV로
  //      sharedAudio를 1회 unlock해 두어 서버 TTS 폴백도 막히지 않게 한다.
  //    - 재생 시작 전에는 "🔊 소리 준비 중...", playing 뒤 "■ 소리 멈추기"로 바꾼다.
  //    - 실패하면 토스트로 안내하고 버튼을 즉시 원래대로 돌린다.
  // ---------------------------------------------------------------------
  var ttsSupported = typeof window.speechSynthesis !== "undefined" && typeof window.SpeechSynthesisUtterance !== "undefined";
  var speakingBtn = null;
  var ttsSession = null;
  var ttsSessionSeq = 0;
  var koVoice = null;
  var sharedAudio = null;
  var toastTimer = null;

  var SPEECH_CHUNK_LEN = 90;             // 100자 안팎 청크
  var START_TIMEOUT_MS = 2400;           // speechSynthesis가 이 시간 안에 시작 안 하면 무음으로 판단
  var SERVER_START_TIMEOUT_MS = 15000;   // 서버 TTS가 이 시간 안에 재생 시작 안 하면 실패 처리
  var NEXT_DELAY_MS = 40;                // 청크 사이 짧은 숨 고르기
  var RESTART_DELAY_MS = 150;            // cancel() 뒤 바로 speak() 하면 iOS에서 씹히는 문제 방지
  var SILENT_WAV = "data:audio/wav;base64,UklGRkQDAABXQVZFZm10IBAAAAABAAEAQB8AAIA+AAACABAAZGF0YSADAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA==";
  var TOUCH_MAC = navigator.platform === "MacIntel" && (navigator.maxTouchPoints || 0) > 1;

  function isIosOrMobile() {
    var ua = navigator.userAgent || "";
    return TOUCH_MAC || /iPhone|iPad|iPod|Android|Mobile/i.test(ua);
  }
  var SERVER_FIRST = isIosOrMobile() || !ttsSupported;

  function toastEl() {
    var el = document.getElementById("tts-toast");
    if (!el) {
      el = document.createElement("div");
      el.id = "tts-toast";
      el.className = "toast";
      el.setAttribute("role", "alert");
      el.setAttribute("aria-live", "assertive");
      el.hidden = true;
      document.body.appendChild(el);
    }
    return el;
  }

  function showToast(message, ms) {
    var el = toastEl();
    el.textContent = message;
    el.hidden = false;
    // 다음 프레임에 보여야 전환 효과가 살아난다
    window.setTimeout(function () { el.classList.add("toast-show"); }, 10);
    if (toastTimer) window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(function () {
      el.classList.remove("toast-show");
      el.hidden = true;
    }, ms || 9000);
  }

  function pickKoreanVoice() {
    if (!ttsSupported || typeof window.speechSynthesis.getVoices !== "function") return null;
    var voices = [];
    try { voices = window.speechSynthesis.getVoices() || []; } catch (e) { voices = []; }
    var ko = [];
    for (var i = 0; i < voices.length; i++) {
      var lang = (voices[i].lang || "").toLowerCase();
      if (lang.indexOf("ko") === 0) ko.push(voices[i]);
    }
    if (!ko.length) return null;
    function score(v) {
      var s = 0;
      var lang = (v.lang || "").toLowerCase();
      var name = (v.name || "").toLowerCase();
      if (lang === "ko-kr") s += 4;
      if (/yuna|sora|korean|한국|google/.test(name)) s += 2;
      if (v.localService) s += 1;
      if (v["default"]) s += 1;
      return s;
    }
    ko.sort(function (a, b) { return score(b) - score(a); });
    return ko[0];
  }

  function initVoices() {
    if (!ttsSupported) return;
    try {
      koVoice = pickKoreanVoice();
      if (typeof window.speechSynthesis.addEventListener === "function") {
        window.speechSynthesis.addEventListener("voiceschanged", function () { koVoice = pickKoreanVoice(); });
      } else if ("onvoiceschanged" in window.speechSynthesis) {
        window.speechSynthesis.onvoiceschanged = function () { koVoice = pickKoreanVoice(); };
      }
    } catch (e) { koVoice = null; }
  }

  function cleanForSpeech(text) {
    return (text || "").replace(/\s+/g, " ").trim();
  }

  // 2026-12-23 / 2026.12.23 / 2026. 12. 23. → "2026년 12월 23일"
  // 12/23, 12.23 → "12월 23일" (전화번호 1588-3333·112·1332와 소수 1.5는 건드리지 않는다)
  function naturalizeDates(text) {
    var s = text || "";
    s = s.replace(/(^|[^\d])(\d{4})\s*[.\-/]\s*(\d{1,2})\s*[.\-/]\s*(\d{1,2})(?!\d)\.?/g, function (m, pre, y, mo, d) {
      var mm = parseInt(mo, 10), dd = parseInt(d, 10);
      if (mm < 1 || mm > 12 || dd < 1 || dd > 31) return m;
      return pre + y + "년 " + mm + "월 " + dd + "일";
    });
    function md(m, pre, mo, d) {
      var mm = parseInt(mo, 10), dd = parseInt(d, 10);
      if (mm < 1 || mm > 12 || dd < 1 || dd > 31) return m;
      return pre + mm + "월 " + dd + "일";
    }
    s = s.replace(/(^|[^\d])(\d{1,2})\s*\/\s*(\d{1,2})(?!\d)(?!\s*%)(?!\s*\.\d)/g, md);
    s = s.replace(/(^|[^\d])(\d{1,2})\.(\d{1,2})\.(?!\d)/g, md);
    return s;
  }

  function naturalizeForSpeech(text) {
    var s = naturalizeDates(text || "");
    s = s.replace(/\s*[·•]\s*/g, ", ");
    s = s.replace(/[ \t\r\f\v]+/g, " ").replace(/ *\n+ */g, "\n").trim();
    return s;
  }

  function endWithPeriod(s) {
    var t = (s || "").trim();
    if (!t) return "";
    if (/[.!?。？！…:,]$/.test(t)) return t;
    return t + ".";
  }

  // 문장/구두점 단위로 나누되, 블록(제목·문단·목록 한 줄)마다 별도 청크로 끊어
  // 제목 → 본문 → 대처법 사이에 또렷한 쉼(pause, ms)을 넣는다.
  function buildSpeechChunks(text, maxLen) {
    var body = naturalizeForSpeech(text);
    if (!body) return [];
    if (body.length > 9000) body = body.slice(0, 9000) + " … 내용이 길어서 앞부분만 읽었어요.";
    maxLen = maxLen || SPEECH_CHUNK_LEN;
    var lines = body.split("\n");
    var chunks = [];
    for (var li = 0; li < lines.length; li++) {
      var line = cleanForSpeech(lines[li]);
      if (!line) continue;
      line = endWithPeriod(line);
      var parts = line.match(/[^.!?。？！]+[.!?。？！]?/g) || [line];
      var lineChunks = [];
      var buf = "";
      function flush() { if (buf.trim()) lineChunks.push(buf.trim()); buf = ""; }
      function splitLong(s) {
        var rest = s.trim();
        while (rest.length > maxLen) {
          var slice = rest.slice(0, maxLen);
          var cut = Math.max(slice.lastIndexOf(", "), slice.lastIndexOf(" "), slice.lastIndexOf("·"));
          if (cut < Math.floor(maxLen * 0.4)) cut = maxLen - 1;
          lineChunks.push(rest.slice(0, cut + 1).trim());
          rest = rest.slice(cut + 1).trim();
        }
        if (rest) lineChunks.push(rest);
      }
      for (var i = 0; i < parts.length; i++) {
        var p = cleanForSpeech(parts[i]);
        if (!p) continue;
        if (p.length > maxLen) {
          flush();
          splitLong(p);
        } else if ((buf ? buf + " " + p : p).length > maxLen) {
          flush();
          buf = p;
        } else {
          buf = buf ? buf + " " + p : p;
        }
      }
      flush();
      if (!lineChunks.length) continue;
      // 짧은 줄(제목·날짜·소제목)일수록 다음 내용 앞에 조금 더 길게 쉰다.
      var blockPause = line.length <= 46 ? 520 : 380;
      for (var k = 0; k < lineChunks.length; k++) {
        var isLast = k === lineChunks.length - 1;
        chunks.push({ text: lineChunks[k], pause: isLast ? blockPause : 160 });
      }
    }
    return chunks;
  }

  var KOREAN_ORDINALS = ["첫째", "둘째", "셋째", "넷째", "다섯째", "여섯째", "일곱째", "여덟째", "아홉째", "열째"];

  // 소리로 읽을 본문: 첫 화면의 접근성 툴바(버튼 글자)는 빼고 본문만 읽는다.
  // 블록마다 줄을 바꿔 제목·날짜·본문이 붙여 읽히지 않게 하고, 순서 목록에는 첫째·둘째를 붙인다.
  function textForSpeech(rootEl) {
    if (!rootEl) return "";
    var out = [];
    var BLOCK = /^(P|DIV|LI|H1|H2|H3|H4|H5|H6|DT|DD|SECTION|ARTICLE|HEADER|FOOTER|NAV|OL|UL|DL|TR|BLOCKQUOTE|TIME|FIGCAPTION|FIGURE)$/;
    function walk(node, parent) {
      if (!node) return;
      if (node.nodeType === 3) { out.push(node.nodeValue); return; }
      if (node.nodeType !== 1) return;
      var tag = node.tagName;
      if (tag === "SCRIPT" || tag === "STYLE" || tag === "BUTTON" || tag === "TEXTAREA" || tag === "INPUT") return;
      if (node.hidden) return;
      if (node.getAttribute && node.getAttribute("aria-hidden") === "true") return;
      var cls = node.className || "";
      if (typeof cls === "string" && /(^|\s)(a11y-bar|tools|nav-search)(\s|$)/.test(cls)) return;
      if (tag === "BR") { out.push(" "); return; }
      var block = BLOCK.test(tag);
      if (block) out.push("\n");
      if (tag === "LI" && parent && parent.tagName === "OL") {
        var ordIdx = 0;
        for (var sib = parent.firstChild; sib; sib = sib.nextSibling) {
          if (sib === node) break;
          if (sib.nodeType === 1 && sib.tagName === "LI") ordIdx++;
        }
        out.push((KOREAN_ORDINALS[ordIdx] || (ordIdx + 1) + "번째") + ", ");
      }
      for (var c = node.firstChild; c; c = c.nextSibling) walk(c, node);
      if (block) out.push("\n");
    }
    try { walk(rootEl, null); } catch (e) { return rootEl.innerText || rootEl.textContent || ""; }
    return out.join("");
  }

  // 페이지 전체에서 하나만 쓰는 HTMLAudioElement
  function getSharedAudio() {
    if (!sharedAudio) {
      sharedAudio = new Audio();
      sharedAudio.preload = "auto";
      sharedAudio.setAttribute("playsinline", "");
      sharedAudio._unlocked = false;
      sharedAudio._unlocking = false;
      sharedAudio._serverActive = false;
    }
    return sharedAudio;
  }

  // 데스크톱에서 speechSynthesis를 먼저 쓸 때도 클릭 순간 0.05초 무음 WAV로
  // sharedAudio를 한 번 재생해 두어, 나중에 서버 TTS로 넘어가도 막히지 않게 한다.
  function unlockSharedAudio() {
    var a = getSharedAudio();
    if (a._unlocked || a._unlocking) return;
    a._unlocking = true;
    try {
      a.muted = true;
      a.src = SILENT_WAV;
      var p = a.play();
      if (p && typeof p.then === "function") {
        p.then(function () {
          a._unlocking = false;
          a.muted = false;
          a._unlocked = true;
          if (a._serverActive) return; // 곧바로 서버 TTS 재생으로 넘어간 경우
          try { a.pause(); a.removeAttribute("src"); a.load(); } catch (e) {}
        }, function () {
          a._unlocking = false;
          a.muted = false;
        });
      } else {
        a._unlocking = false;
        a.muted = false;
        a._unlocked = true;
      }
    } catch (e) {
      a._unlocking = false;
      a.muted = false;
    }
  }

  function stopSharedAudioElement() {
    if (!sharedAudio) return;
    var a = sharedAudio;
    a._serverActive = false;
    a.onplaying = null;
    a.onended = null;
    a.onerror = null;
    try { a.pause(); } catch (e) {}
    try { a.removeAttribute("src"); a.load(); } catch (e) {}
  }

  function clearSessionTimers(s) {
    if (!s) return;
    if (s.startTimer) { window.clearTimeout(s.startTimer); s.startTimer = null; }
    if (s.stallTimer) { window.clearTimeout(s.stallTimer); s.stallTimer = null; }
    if (s.nextTimer) { window.clearTimeout(s.nextTimer); s.nextTimer = null; }
  }

  function defaultLabelFor(btn) {
    return btn.getAttribute("data-label") || btn.textContent.trim();
  }

  function setButtonPreparing(btn) {
    if (!btn) return;
    btn.setAttribute("data-label", defaultLabelFor(btn));
    btn.setAttribute("aria-pressed", "true");
    btn.classList.add("tts-preparing");
    btn.classList.remove("tts-playing");
    btn.textContent = "🔊 소리 준비 중...";
  }

  function setButtonPlaying(btn) {
    if (!btn) return;
    btn.classList.remove("tts-preparing");
    btn.classList.add("tts-playing");
    btn.setAttribute("aria-pressed", "true");
    btn.textContent = "■ 소리 멈추기";
  }

  function resetSpeakButton() {
    if (!speakingBtn) return;
    var btn = speakingBtn;
    speakingBtn = null;
    var defaultLabel = defaultLabelFor(btn);
    btn.setAttribute("aria-pressed", "false");
    btn.classList.remove("tts-playing");
    btn.classList.remove("tts-preparing");
    btn.textContent = defaultLabel;
  }

  function stopSpeaking(silent) {
    var s = ttsSession;
    ttsSession = null;
    if (s) {
      s.stopped = true;
      clearSessionTimers(s);
    }
    if (ttsSupported) {
      try { window.speechSynthesis.cancel(); } catch (e) {}
    }
    stopSharedAudioElement();
    resetSpeakButton();
    if (!silent) announce("읽기를 멈췄어요.");
  }

  function finishSpeaking(session) {
    if (ttsSession !== session) return;
    clearSessionTimers(session);
    session.stopped = true;
    ttsSession = null;
    stopSharedAudioElement();
    resetSpeakButton();
    announce("다 읽었어요.");
  }

  function failSpeaking(session) {
    if (ttsSession !== session) return;
    stopSpeaking(true);
    var msg = "소리가 나지 않으면 휴대폰 무음 모드를 끄거나, 사파리(Safari) 브라우저에서 다시 열어 주세요.";
    announce(msg);
    showToast(msg, 10000);
  }

  // 서버 TTS 오디오를 sharedAudio로 바로 재생한다.
  // 첫 청크는 반드시 클릭 이벤트 핸들러 안에서 동기적으로 불려야 한다.
  function playServerChunk(session, idx) {
    if (ttsSession !== session || session.stopped || session.mode !== "server") return;
    if (idx >= session.chunks.length) { finishSpeaking(session); return; }

    var a = getSharedAudio();
    session.idx = idx;
    session.started = false;
    if (session.startTimer) { window.clearTimeout(session.startTimer); session.startTimer = null; }

    a._serverActive = true;
    a.muted = false;
    a.onplaying = function () {
      if (ttsSession !== session || session.stopped || session.mode !== "server" || session.idx !== idx) return;
      session.started = true;
      if (session.startTimer) { window.clearTimeout(session.startTimer); session.startTimer = null; }
      if (speakingBtn) setButtonPlaying(speakingBtn);
      announce("소리로 읽고 있어요.");
    };
    a.onended = function () {
      if (ttsSession !== session || session.stopped || session.mode !== "server" || session.idx !== idx) return;
      if (session.startTimer) { window.clearTimeout(session.startTimer); session.startTimer = null; }
      var next = idx + 1;
      if (next >= session.chunks.length) { finishSpeaking(session); return; }
      // 제목 → 본문 → 대처법 사이에 청크별 쉼(pause)을 두고 이어 읽는다.
      var pause = session.chunks[idx].pause || NEXT_DELAY_MS;
      session.nextTimer = window.setTimeout(function () {
        if (ttsSession !== session || session.stopped || session.mode !== "server") return;
        playServerChunk(session, next);
      }, pause);
    };
    a.onerror = function () {
      if (ttsSession !== session || session.stopped) return;
      failSpeaking(session);
    };

    session.startTimer = window.setTimeout(function () {
      if (ttsSession !== session || session.stopped || session.mode !== "server" || session.idx !== idx || session.started) return;
      failSpeaking(session);
    }, SERVER_START_TIMEOUT_MS);

    // ↓ 이 두 줄은 클릭 이벤트 핸들러 안에서 동기적으로 실행되어야 iOS User Gesture가 유지된다.
    sharedAudio.src = "/api/tts?text=" + encodeURIComponent(session.chunks[idx].text);
    var p;
    try {
      p = sharedAudio.play();
    } catch (e) {
      failSpeaking(session);
      return;
    }
    if (p && typeof p.then === "function") {
      p.then(function () {
        // 실제 재생 시작은 onplaying(playing 이벤트)에서 버튼을 바꾼다.
      }, function () {
        if (ttsSession !== session || session.stopped) return;
        failSpeaking(session);
      });
    }
  }

  // Web Speech API가 말을 시작하지 못하거나(무음) 오류가 나면 서버 TTS로 이어 읽는다.
  function fallbackFromSpeech(session, reason) {
    if (ttsSession !== session || session.stopped) return;
    if (session.mode === "server") return;
    session.mode = "server";
    clearSessionTimers(session);
    try { window.speechSynthesis.cancel(); } catch (e) {}
    if (speakingBtn) setButtonPreparing(speakingBtn);
    announce("기본 음성으로 읽지 못해 서버 음성으로 이어서 읽어요.");
    session.nextTimer = window.setTimeout(function () {
      if (ttsSession !== session || session.stopped || session.mode !== "server") return;
      playServerChunk(session, session.idx);
    }, 60);
  }

  function speakChunk(session) {
    if (ttsSession !== session || session.stopped) return;
    if (session.mode !== "speech") return;
    if (session.idx >= session.chunks.length) { finishSpeaking(session); return; }

    var chunkIdx = session.idx;
    var chunk = session.chunks[chunkIdx].text;
    var u;
    try {
      u = new window.SpeechSynthesisUtterance(chunk);
    } catch (e) {
      fallbackFromSpeech(session, "utterance");
      return;
    }
    u.lang = "ko-KR";
    if (koVoice) { try { u.voice = koVoice; } catch (e) {} }
    u.rate = 0.93;
    u.pitch = 1.0;
    u.volume = 1.0;

    var started = false;

    u.onstart = function () {
      if (ttsSession !== session || session.stopped || session.mode !== "speech" || session.idx !== chunkIdx) return;
      started = true;
      session.started = true;
      if (session.startTimer) { window.clearTimeout(session.startTimer); session.startTimer = null; }
      if (session.stallTimer) window.clearTimeout(session.stallTimer);
      if (speakingBtn) setButtonPlaying(speakingBtn);
      // 소리가 시작된 뒤에도 끝이 오지 않으면(멈춤) 감지한다
      session.stallTimer = window.setTimeout(function () {
        if (ttsSession !== session || session.stopped || session.idx !== chunkIdx) return;
        fallbackFromSpeech(session, "stall");
      }, Math.max(8000, chunk.length * 320 + 5000));
    };

    u.onend = function () {
      if (ttsSession !== session || session.stopped || session.mode !== "speech") return;
      if (session.idx !== chunkIdx) return;
      if (session.startTimer) { window.clearTimeout(session.startTimer); session.startTimer = null; }
      if (session.stallTimer) { window.clearTimeout(session.stallTimer); session.stallTimer = null; }
      session.idx = chunkIdx + 1;
      if (session.idx >= session.chunks.length) { finishSpeaking(session); return; }
      var pause = session.chunks[chunkIdx].pause || NEXT_DELAY_MS;
      session.nextTimer = window.setTimeout(function () { speakChunk(session); }, pause);
    };

    u.onerror = function (ev) {
      if (ttsSession !== session || session.stopped || session.mode !== "speech") return;
      var err = ev && ev.error ? ev.error : "";
      if (err === "interrupted" || err === "canceled") return; // 사용자가 멈춘 경우
      fallbackFromSpeech(session, err || "error");
    };

    // 말이 시작되기 전에 조용히 멈춰 버리는 경우(아이폰 무음 등)를 감지
    if (session.startTimer) window.clearTimeout(session.startTimer);
    session.startTimer = window.setTimeout(function () {
      if (ttsSession !== session || session.stopped || session.mode !== "speech" || started || session.idx !== chunkIdx) return;
      fallbackFromSpeech(session, "no-start");
    }, START_TIMEOUT_MS);

    try {
      var synth = window.speechSynthesis;
      if (synth.paused) synth.resume();
      synth.speak(u);
    } catch (e) {
      fallbackFromSpeech(session, "throw");
    }
  }

  function startSpeaking(text, btn) {
    var wasActive = !!(ttsSession || speakingBtn);
    if (wasActive) stopSpeaking(true); else resetSpeakButton();

    var chunks = buildSpeechChunks(text, SPEECH_CHUNK_LEN);
    if (!chunks.length) { announce("읽을 내용이 없어요."); return; }

    var session = {
      id: ++ttsSessionSeq,
      chunks: chunks,
      idx: 0,
      stopped: false,
      started: false,
      mode: SERVER_FIRST ? "server" : "speech"
    };
    ttsSession = session;
    speakingBtn = btn;
    setButtonPreparing(btn);
    announce("소리로 읽기를 시작해요.");

    if (session.mode === "server") {
      // 모바일·iOS: 클릭 이벤트 핸들러 안에서 동기적으로 GET /api/tts src 설정 + play()
      playServerChunk(session, 0);
      return;
    }

    // 데스크톱: speechSynthesis를 먼저 쓰더라도 클릭 순간 sharedAudio를 1회 unlock
    unlockSharedAudio();

    if (wasActive) {
      // cancel() 뒤 바로 speak() 하면 iOS Safari에서 소리가 씹히므로 잠깐 기다린다
      session.nextTimer = window.setTimeout(function () {
        if (ttsSession !== session || session.stopped) return;
        speakChunk(session);
      }, RESTART_DELAY_MS);
    } else {
      speakChunk(session);
    }
  }

  function initTts() {
    initVoices();
    var pageBtn = document.getElementById("tts-page");
    if (pageBtn) {
      pageBtn.setAttribute("data-label", "이 화면 소리로 듣기");
      pageBtn.addEventListener("click", function () {
        if (speakingBtn === pageBtn) { stopSpeaking(); return; }
        var main = document.getElementById("main") || document.body;
        startSpeaking(textForSpeech(main), pageBtn);
      });
    }
    var answerBtns = document.querySelectorAll(".tts-btn[data-tts-target]");
    for (var i = 0; i < answerBtns.length; i++) {
      (function (btn) {
        btn.setAttribute("data-label", btn.textContent.trim());
        btn.addEventListener("click", function () {
          if (speakingBtn === btn) { stopSpeaking(); return; }
          var target = document.querySelector(btn.getAttribute("data-tts-target"));
          if (!target) return;
          startSpeaking(textForSpeech(target), btn);
        });
      })(answerBtns[i]);
    }
    window.addEventListener("pagehide", function () { stopSpeaking(true); });
  }

  // ---------------------------------------------------------------------
  // 4) 문구 복사하기
  // ---------------------------------------------------------------------
  function initCopy() {
    var buttons = document.querySelectorAll("[data-copy-target]");
    for (var i = 0; i < buttons.length; i++) {
      (function (btn) {
        var feedback = document.querySelector(btn.getAttribute("data-feedback") || "");
        btn.addEventListener("click", function () {
          var target = document.querySelector(btn.getAttribute("data-copy-target"));
          if (!target) return;
          var text = ("value" in target) ? target.value : target.innerText;
          function done(ok) {
            if (feedback) {
              feedback.textContent = ok
                ? "복사했어요. 문자나 카카오톡을 열어 붙여 넣으세요."
                : "글자를 선택했어요. 길게 눌러 ‘복사’를 눌러 주세요.";
            }
            announce(feedback ? feedback.textContent : "복사했어요.");
            window.setTimeout(function () { if (feedback) feedback.textContent = ""; }, 6000);
          }
          function fallback() {
            try {
              if ("select" in target) target.select();
              var ok = document.execCommand("copy");
              done(!!ok);
            } catch (e) { done(false); }
          }
          if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(text).then(function () { done(true); }, fallback);
          } else {
            fallback();
          }
        });
      })(buttons[i]);
    }
  }

  // ---------------------------------------------------------------------
  // 5) 느린 응답 안내 (화면 넘어갈 때 0.9초 지나면 안내 띄우기)
  // ---------------------------------------------------------------------
  function initLoadingNote() {
    var note = document.getElementById("loading-note");
    if (!note) return;
    var timer = null;
    document.addEventListener("click", function (ev) {
      var a = ev.target.closest ? ev.target.closest("a") : null;
      if (!a) return;
      var href = a.getAttribute("href") || "";
      if (!href || href.charAt(0) === "#" || a.target === "_blank" || href.indexOf("tel:") === 0 || href.indexOf("sms:") === 0) return;
      timer = window.setTimeout(function () { note.hidden = false; }, 900);
    });
    document.addEventListener("submit", function (ev) {
      var form = ev.target;
      if (!form || !form.getAttribute) return;
      var method = (form.getAttribute("method") || "get").toLowerCase();
      if (method === "post") return;
      timer = window.setTimeout(function () { note.hidden = false; }, 900);
    });
    window.addEventListener("pagehide", function () {
      if (timer) window.clearTimeout(timer);
      note.hidden = true;
    });
    window.addEventListener("pageshow", function () { note.hidden = true; });
  }

  // ---------------------------------------------------------------------
  // 6) 쉬운 말 사전 거르기
  // ---------------------------------------------------------------------
  function initGlossaryFilter() {
    var input = document.getElementById("glossary-filter");
    var list = document.getElementById("glossary-list");
    if (!input || !list) return;
    var items = list.querySelectorAll(".glossary-item");
    var countEl = document.getElementById("glossary-count");
    var emptyEl = document.getElementById("glossary-empty");
    function apply() {
      var q = input.value.trim().toLowerCase();
      var shown = 0;
      for (var i = 0; i < items.length; i++) {
        var hit = !q || items[i].getAttribute("data-term").indexOf(q) >= 0;
        items[i].style.display = hit ? "" : "none";
        if (hit) shown++;
      }
      if (countEl) countEl.textContent = q ? shown + "개를 찾았어요." : "모두 " + items.length + "개예요.";
      if (emptyEl) emptyEl.hidden = shown !== 0;
    }
    input.addEventListener("input", apply);
    apply();
  }

  document.addEventListener("DOMContentLoaded", function () {
    initFont();
    initContrast();
    initTts();
    initCopy();
    initLoadingNote();
    initGlossaryFilter();
  });
})();
