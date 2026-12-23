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
  // 3) 소리로 듣기 — iOS Safari에서도 끊기지 않게
  //    - 긴 글은 100자 안팎 문장 청크로 나누어 하나씩 순차 재생
  //    - cancel() 직후 바로 speak() 하지 않고 잠깐 쉬었다가 시작
  //    - ko-KR 목소리를 먼저 고르고, 없으면 기본 목소리로 폴백
  //    - 시작/에러/지연(무음) 감시로 버튼이 '멈추기' 상태에 갇히지 않게 함
  //    - Web Speech API가 실패하면 /api/tts(서버 gTTS) 오디오로 이어 읽기
  //    - 둘 다 안 되면 "무음 모드를 끄거나 사파리에서 열어 주세요" 토스트
  // ---------------------------------------------------------------------
  var ttsSupported = typeof window.speechSynthesis !== "undefined" && typeof window.SpeechSynthesisUtterance !== "undefined";
  var speakingBtn = null;
  var ttsSession = null;
  var ttsSessionSeq = 0;
  var koVoice = null;
  var audioEl = null;
  var toastTimer = null;

  var SPEECH_CHUNK_LEN = 90;      // 100자 안팎 청크
  var START_TIMEOUT_MS = 2400;    // 이 시간 안에 소리가 시작되지 않으면 무음으로 판단
  var NEXT_DELAY_MS = 40;         // 청크 사이 짧은 숨 고르기
  var RESTART_DELAY_MS = 150;     // cancel() 뒤 바로 speak() 하면 iOS에서 씹히는 문제 방지
  var SILENT_WAV = "data:audio/wav;base64,UklGRigAAABXQVZFZm10IBIAAAABAAEAIlYAAESsAAACABAAZGF0YQQAAAAAAA==";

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
  // 문장/구두점 단위로 나눈 뒤 100자 안팎으로 묶는다. 너무 긴 문장은 쉼표·공백에서 자른다.
  function buildSpeechChunks(text, maxLen) {
    // 줄바꿈은 문장 경계로 살리고, 나머지 공백만 정리한다
    var body = (text || "").replace(/[ \t\r\f\v]+/g, " ").replace(/ *\n+ */g, "\n").trim();
    if (!body) return [];
    if (body.length > 9000) body = body.slice(0, 9000) + " … 내용이 길어서 앞부분만 읽었어요.";
    maxLen = maxLen || SPEECH_CHUNK_LEN;
    var parts = body.match(/[^.!?。？！\n]+[.!?。？！\n]?/g) || [body];
    var chunks = [];
    var buf = "";
    function flush() { if (buf.trim()) chunks.push(buf.trim()); buf = ""; }
    function splitLong(s) {
      var rest = s.trim();
      while (rest.length > maxLen) {
        var slice = rest.slice(0, maxLen);
        var cut = Math.max(slice.lastIndexOf(", "), slice.lastIndexOf(" · "), slice.lastIndexOf(" "));
        if (cut < Math.floor(maxLen * 0.4)) cut = maxLen - 1;
        chunks.push(rest.slice(0, cut + 1).trim());
        rest = rest.slice(cut + 1).trim();
      }
      if (rest) chunks.push(rest);
    }
    for (var i = 0; i < parts.length; i++) {
      var p = parts[i].replace(/\s+/g, " ").trim();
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
    return chunks;
  }

  // 소리로 읽을 본문: 첫 화면의 접근성 툴바(버튼 글자)는 빼고 본문만 읽는다.
  function textForSpeech(rootEl) {
    if (!rootEl) return "";
    var out = [];
    var BLOCK = /^(P|DIV|LI|H1|H2|H3|H4|H5|H6|DT|DD|SECTION|ARTICLE|HEADER|FOOTER|NAV|OL|UL|DL|TR|BLOCKQUOTE|BR|TIME|FIGCAPTION)$/;
    function walk(node) {
      if (!node) return;
      if (node.nodeType === 3) { out.push(node.nodeValue); return; }
      if (node.nodeType !== 1) return;
      var tag = node.tagName;
      if (tag === "SCRIPT" || tag === "STYLE" || tag === "BUTTON" || tag === "TEXTAREA" || tag === "INPUT") return;
      if (node.hidden) return;
      var cls = node.className || "";
      if (typeof cls === "string" && /(^|\s)(a11y-bar|tools|nav-search)(\s|$)/.test(cls)) return;
      var block = BLOCK.test(tag);
      if (block) out.push("\n");
      for (var c = node.firstChild; c; c = c.nextSibling) walk(c);
      if (block) out.push("\n");
    }
    try { walk(rootEl); } catch (e) { return rootEl.innerText || rootEl.textContent || ""; }
    return out.join("");
  }

  function getAudioEl() {
    if (!audioEl) {
      audioEl = new Audio();
      audioEl.preload = "auto";
      audioEl.setAttribute("playsinline", "");
    }
    return audioEl;
  }

  // 아이폰은 사용자 손가락(클릭) 순간에 오디오를 한 번 재생해 두어야
  // 나중에 서버 TTS 오디오를 재생할 수 있다. 클릭 처리 안에서 바로 호출한다.
  function unlockAudio() {
    try {
      var a = getAudioEl();
      if (a._unlocked) return;
      a.muted = true;
      a.src = SILENT_WAV;
      var p = a.play();
      if (p && typeof p.then === "function") {
        p.then(function () {
          if (a._url) { a.muted = false; a._unlocked = true; return; } // 이미 서버 오디오가 잡힌 경우
          try { a.pause(); a.removeAttribute("src"); a.load(); } catch (e) {}
          a.muted = false;
          a._unlocked = true;
        }, function () { a.muted = false; });
      } else {
        a._unlocked = true;
      }
    } catch (e) { /* 잠금 해제 실패해도 speechSynthesis는 계속 시도 */ }
  }

  function stopAudioElement() {
    if (!audioEl) return;
    var a = audioEl;
    if (a._onEnded) { a.removeEventListener("ended", a._onEnded); a._onEnded = null; }
    if (a._onError) { a.removeEventListener("error", a._onError); a._onError = null; }
    try { a.pause(); } catch (e) {}
    if (a._url) { try { URL.revokeObjectURL(a._url); } catch (e) {} a._url = null; }
    try { a.removeAttribute("src"); a.load(); } catch (e) {}
  }

  function clearSessionTimers(s) {
    if (!s) return;
    if (s.startTimer) { window.clearTimeout(s.startTimer); s.startTimer = null; }
    if (s.stallTimer) { window.clearTimeout(s.stallTimer); s.stallTimer = null; }
    if (s.nextTimer) { window.clearTimeout(s.nextTimer); s.nextTimer = null; }
  }

  function resetSpeakButton() {
    if (!speakingBtn) return;
    var btn = speakingBtn;
    speakingBtn = null;
    var defaultLabel = btn.getAttribute("data-label") || "이 화면 소리로 듣기";
    btn.setAttribute("aria-pressed", "false");
    btn.classList.remove("tts-playing");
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
    stopAudioElement();
    resetSpeakButton();
    if (!silent) announce("읽기를 멈췄어요.");
  }

  function finishSpeaking(session) {
    if (ttsSession !== session) return;
    clearSessionTimers(session);
    session.stopped = true;
    ttsSession = null;
    stopAudioElement();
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

  // Web Speech API가 말을 시작하지 못하거나(무음) 오류가 나면 서버 TTS 오디오로 이어 읽는다.
  function fallbackFromSpeech(session, reason) {
    if (ttsSession !== session || session.stopped) return;
    if (session.mode === "server") return; // 이미 서버 오디오로 넘어간 뒤의 중복 호출 무시
    session.mode = "server";
    clearSessionTimers(session);
    try { window.speechSynthesis.cancel(); } catch (e) {}
    announce("기본 음성으로 읽지 못해 서버 음성으로 이어서 읽어요.");
    session.nextTimer = window.setTimeout(function () {
      if (ttsSession !== session || session.stopped) return;
      playServerAudio(session);
    }, 60);
  }

  function fetchServerChunk(session, idx) {
    if (session.serverPromises[idx]) return session.serverPromises[idx];
    var p = fetch("/api/tts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: session.chunks[idx] })
    }).then(function (res) {
      if (!res.ok) throw new Error("tts-http-" + res.status);
      var ct = res.headers.get("Content-Type") || "";
      if (ct.indexOf("audio") < 0) throw new Error("tts-not-audio");
      return res.blob();
    });
    // 같은 약속을 다른 조각이 또 기다릴 수 있게 저장
    session.serverPromises[idx] = p;
    p["catch"](function () { delete session.serverPromises[idx]; });
    return p;
  }

  function playServerAudio(session) {
    if (ttsSession !== session || session.stopped || session.mode !== "server") return;
    if (session.idx >= session.chunks.length) { finishSpeaking(session); return; }
    var idx = session.idx;
    fetchServerChunk(session, idx).then(function (blob) {
      if (ttsSession !== session || session.stopped || session.idx !== idx) return;
      var a = getAudioEl();
      stopAudioElement();
      var url = URL.createObjectURL(blob);
      a._url = url;
      a._onEnded = function () {
        if (ttsSession !== session || session.stopped) return;
        session.idx = idx + 1;
        playServerAudio(session);
      };
      a._onError = function () {
        if (ttsSession === session) failSpeaking(session);
      };
      a.addEventListener("ended", a._onEnded);
      a.addEventListener("error", a._onError);
      a.muted = false;
      a.src = url;
      var playPromise = a.play();
      if (playPromise && typeof playPromise.then === "function") {
        playPromise.then(function () {
          // 지금 조각이 나는 동안 다음 조각을 미리 받아 둔다
          if (ttsSession === session && idx + 1 < session.chunks.length) {
            fetchServerChunk(session, idx + 1)["catch"](function () {});
          }
        }, function () {
          if (ttsSession === session) failSpeaking(session);
        });
      }
    })["catch"](function () {
      if (ttsSession !== session || session.stopped) return;
      failSpeaking(session);
    });
  }

  function speakChunk(session) {
    if (ttsSession !== session || session.stopped) return;
    if (session.mode !== "speech") return;
    if (session.idx >= session.chunks.length) { finishSpeaking(session); return; }

    var chunkIdx = session.idx;
    var chunk = session.chunks[chunkIdx];
    var u;
    try {
      u = new window.SpeechSynthesisUtterance(chunk);
    } catch (e) {
      fallbackFromSpeech(session, "utterance");
      return;
    }
    u.lang = "ko-KR";
    if (koVoice) { try { u.voice = koVoice; } catch (e) {} }
    u.rate = 0.95;
    u.pitch = 1.0;
    u.volume = 1.0;

    var started = false;

    u.onstart = function () {
      if (ttsSession !== session || session.stopped || session.mode !== "speech" || session.idx !== chunkIdx) return;
      started = true;
      session.started = true;
      if (session.startTimer) { window.clearTimeout(session.startTimer); session.startTimer = null; }
      if (session.stallTimer) window.clearTimeout(session.stallTimer);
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
      session.nextTimer = window.setTimeout(function () { speakChunk(session); }, NEXT_DELAY_MS);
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
      mode: ttsSupported ? "speech" : "server",
      serverPromises: {}
    };
    ttsSession = session;
    speakingBtn = btn;

    var defaultLabel = btn.getAttribute("data-label") || btn.textContent.trim();
    btn.setAttribute("data-label", defaultLabel);
    btn.setAttribute("aria-pressed", "true");
    btn.classList.add("tts-playing");
    btn.textContent = "읽기 멈추기";
    announce("소리로 읽기를 시작해요.");

    function begin() {
      if (ttsSession !== session || session.stopped) return;
      if (!ttsSupported) { playServerAudio(session); return; }
      speakChunk(session);
    }

    if (wasActive) {
      // cancel() 뒤 바로 speak() 하면 iOS Safari에서 소리가 씹히므로 잠깐 기다린다
      session.nextTimer = window.setTimeout(begin, RESTART_DELAY_MS);
    } else {
      begin(); // 첫 재생은 클릭 순간에 바로 시작해야 아이폰에서도 소리가 난다
    }
  }

  function initTts() {
    initVoices();
    var pageBtn = document.getElementById("tts-page");
    if (pageBtn) {
      pageBtn.setAttribute("data-label", "이 화면 소리로 듣기");
      pageBtn.addEventListener("click", function () {
        unlockAudio();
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
          unlockAudio();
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
