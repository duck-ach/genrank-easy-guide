/* 손주처럼 쉬운 AI 안내소 — 화면 돕기 스크립트
   글자 크기 3단계, 고대비, 소리로 듣기(Web Speech API), 문구 복사, 느린 응답 안내, 용어 사전 거르기 */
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
  // 3) 소리로 듣기 (Web Speech API)
  // ---------------------------------------------------------------------
  var ttsSupported = typeof window.speechSynthesis !== "undefined" && typeof window.SpeechSynthesisUtterance !== "undefined";
  var speakingBtn = null;

  function announce(message) {
    var el = document.getElementById("tts-status");
    if (el) { el.textContent = ""; window.setTimeout(function () { el.textContent = message; }, 30); }
  }

  function resetSpeakButton() {
    if (!speakingBtn) return;
    var defaultLabel = speakingBtn.getAttribute("data-label") || "이 화면 소리로 듣기";
    speakingBtn.setAttribute("aria-pressed", "false");
    speakingBtn.textContent = defaultLabel;
    speakingBtn = null;
  }

  function stopSpeaking() {
    if (ttsSupported) window.speechSynthesis.cancel();
    resetSpeakButton();
    announce("읽기를 멈췄어요.");
  }

  function cleanForSpeech(text) {
    return (text || "").replace(/\s+/g, " ").trim();
  }

  function startSpeaking(text, btn) {
    if (!ttsSupported) {
      announce("이 브라우저는 소리 읽기를 지원하지 않아요.");
      window.alert("이 브라우저는 소리 읽기를 지원하지 않아요. 크롬·사파리·엣지 브라우저에서 열어 보세요.");
      return;
    }
    window.speechSynthesis.cancel();
    resetSpeakButton();

    var body = cleanForSpeech(text);
    if (!body) { announce("읽을 내용이 없어요."); return; }
    if (body.length > 6000) body = body.slice(0, 6000) + " … 내용이 길어서 앞부분만 읽었어요.";

    var chunks = body.match(/[^.!?。\n]+[.!?。]?/g) || [body];
    var joined = [];
    var buf = "";
    for (var i = 0; i < chunks.length; i++) {
      if ((buf + chunks[i]).length > 220) { if (buf) joined.push(buf); buf = chunks[i]; }
      else { buf += chunks[i]; }
    }
    if (buf) joined.push(buf);

    var utterQueue = [];
    for (var k = 0; k < joined.length; k++) {
      var u = new window.SpeechSynthesisUtterance(joined[k].trim());
      u.lang = "ko-KR";
      u.rate = 0.92;
      u.pitch = 1.0;
      utterQueue.push(u);
    }
    if (!utterQueue.length) return;

    speakingBtn = btn;
    var defaultLabel = btn.getAttribute("data-label") || btn.textContent.trim();
    btn.setAttribute("data-label", defaultLabel);
    btn.setAttribute("aria-pressed", "true");
    btn.textContent = "읽기를 멈추려면 누르세요";

    utterQueue[utterQueue.length - 1].onend = function () {
      if (speakingBtn === btn) { resetSpeakButton(); announce("다 읽었어요."); }
    };
    utterQueue[utterQueue.length - 1].onerror = function () {
      if (speakingBtn === btn) { resetSpeakButton(); }
    };

    announce("소리로 읽기 시작해요.");
    for (var j = 0; j < utterQueue.length; j++) {
      window.speechSynthesis.speak(utterQueue[j]);
    }
  }

  function initTts() {
    var pageBtn = document.getElementById("tts-page");
    if (pageBtn) {
      pageBtn.setAttribute("data-label", "이 화면 소리로 듣기");
      pageBtn.addEventListener("click", function () {
        if (speakingBtn === pageBtn) { stopSpeaking(); return; }
        var main = document.getElementById("main");
        var text = main ? main.innerText : document.body.innerText;
        startSpeaking(text, pageBtn);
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
          // 원래 말 보기(접힌 부분)는 빼고 읽는다.
          var clone = target.cloneNode(true);
          var details = clone.querySelectorAll("details");
          for (var d = 0; d < details.length; d++) details[d].remove();
          startSpeaking(clone.innerText || clone.textContent, btn);
        });
      })(answerBtns[i]);
    }
    window.addEventListener("pagehide", function () { if (ttsSupported) window.speechSynthesis.cancel(); });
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
