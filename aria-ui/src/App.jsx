import { useEffect, useRef, useState } from "react";
import "./App.css";

const API_BASE = "http://127.0.0.1:8000";

const QUICK_COMMANDS = [
  "Bugün İstanbul hava durumu nasıl?",
  "Sistem kaynaklarını özetle",
  "Çalışma dizinindeki dosyaları listele",
];

function renderInline(text) {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return parts.map((part, i) => {
    if (part.startsWith("**") && part.endsWith("**")) {
      return <strong key={i}>{part.slice(2, -2)}</strong>;
    }
    if (part.startsWith("`") && part.endsWith("`")) {
      return (
        <code key={i} className="inline-code">
          {part.slice(1, -1)}
        </code>
      );
    }
    return part;
  });
}

function FormattedResponse({ content }) {
  const tokens = content.split(/(```[\s\S]*?```)/g).filter(Boolean);

  return (
    <div className="prose-body">
      {tokens.map((token, tIdx) => {
        if (token.startsWith("```") && token.endsWith("```")) {
          const inner = token.replace(/^```[^\n]*\n?/, "").replace(/```$/, "").trim();
          return (
            <pre key={tIdx} className="code-block">
              <code>{inner}</code>
            </pre>
          );
        }

        const blocks = token
          .split(/\n{2,}/)
          .map((b) => b.trim())
          .filter(Boolean);

        return blocks.map((block, bIdx) => {
          const headingMatch = block.match(/^(#{1,4})\s+(.+)$/);
          if (headingMatch) {
            const level = headingMatch[1].length;
            const HeadingTag = level === 1 ? "h3" : level === 2 ? "h4" : "h5";
            return (
              <HeadingTag key={`${tIdx}-${bIdx}`} className="prose-heading">
                {renderInline(headingMatch[2])}
              </HeadingTag>
            );
          }

          const lines = block.split("\n").map((l) => l.trim()).filter(Boolean);
          const isList = lines.length > 0 && lines.every((l) => /^([-*•]|\d+\.)\s+/.test(l));

          if (isList) {
            const isOrdered = /^\d+\.\s+/.test(lines[0]);
            const ListTag = isOrdered ? "ol" : "ul";
            return (
              <ListTag key={`${tIdx}-${bIdx}`} className="prose-list">
                {lines.map((line, lIdx) => (
                  <li key={lIdx}>
                    {renderInline(line.replace(/^([-*•]|\d+\.)\s+/, ""))}
                  </li>
                ))}
              </ListTag>
            );
          }

          return (
            <p key={`${tIdx}-${bIdx}`} className="prose-p">
              {lines.map((line, lIdx) => (
                <span key={lIdx}>
                  {lIdx > 0 && <br />}
                  {renderInline(line)}
                </span>
              ))}
            </p>
          );
        });
      })}
    </div>
  );
}

export default function App() {
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      content: "Hazırım. Yazarak, mikrofonla veya el hareketiyle komut verebilirsin.",
    },
  ]);
  const [streamingText, setStreamingText] = useState("");
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [isListening, setIsListening] = useState(false);
  const [voiceStageOpen, setVoiceStageOpen] = useState(false);
  const [voicePhase, setVoicePhase] = useState("idle");
  const [audioLevel, setAudioLevel] = useState(0.12);
  const [cameraActive, setCameraActive] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(true);

  const videoRef = useRef(null);
  const chatEndRef = useRef(null);
  const textareaRef = useRef(null);
  const streamTimerRef = useRef(null);
  const audioCtxRef = useRef(null);
  const analyserRef = useRef(null);
  const micStreamRef = useRef(null);
  const rafRef = useRef(null);

  useEffect(() => {
    let active = true;
    fetch(`${API_BASE}/api/chat/history`)
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (!active || !data?.history?.length) return;
        setMessages(data.history);
      })
      .catch(() => {});
    return () => {
      active = false;
      if (streamTimerRef.current) clearInterval(streamTimerRef.current);
      if (rafRef.current) cancelAnimationFrame(rafRef.current);
      if (micStreamRef.current) {
        micStreamRef.current.getTracks().forEach((t) => t.stop());
      }
      if (audioCtxRef.current && audioCtxRef.current.state !== "closed") {
        audioCtxRef.current.close().catch(() => {});
      }
    };
  }, []);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streamingText, isLoading]);

  useEffect(() => {
    if (!textareaRef.current) return;
    textareaRef.current.style.height = "auto";
    textareaRef.current.style.height = `${Math.min(textareaRef.current.scrollHeight, 150)}px`;
  }, [input]);

  useEffect(() => {
    let stream;
    if (navigator.mediaDevices?.getUserMedia) {
      navigator.mediaDevices
        .getUserMedia({ video: true, audio: false })
        .then((mediaStream) => {
          stream = mediaStream;
          setCameraActive(true);
          if (videoRef.current) {
            videoRef.current.srcObject = mediaStream;
          }
        })
        .catch(() => setCameraActive(false));
    }
    return () => {
      if (stream) {
        stream.getTracks().forEach((track) => track.stop());
      }
    };
  }, [sidebarOpen]);

  useEffect(() => {
    if (rafRef.current) {
      cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }

    const tick = (now) => {
      if (analyserRef.current && isListening) {
        const data = new Uint8Array(analyserRef.current.frequencyBinCount);
        analyserRef.current.getByteFrequencyData(data);
        let sum = 0;
        const sampleCount = Math.min(data.length, 48);
        for (let i = 0; i < sampleCount; i++) {
          sum += data[i];
        }
        const norm = Math.min(1, Math.max(0.08, (sum / (sampleCount * 255)) * 2.5));
        setAudioLevel((prev) => prev * 0.65 + norm * 0.35);
      } else if (voicePhase === "speaking" || (isLoading && voiceStageOpen)) {
        const wave = 0.38 + 0.28 * Math.sin(now * 0.009) + 0.14 * Math.cos(now * 0.015);
        setAudioLevel((prev) => prev * 0.7 + Math.max(0.16, Math.min(0.95, wave)) * 0.3);
      } else if (voiceStageOpen || isListening) {
        const idleWave = 0.18 + 0.08 * Math.sin(now * 0.0032);
        setAudioLevel((prev) => prev * 0.8 + idleWave * 0.2);
      } else {
        setAudioLevel((prev) => prev * 0.8 + 0.08 * 0.2);
      }
      rafRef.current = requestAnimationFrame(tick);
    };

    rafRef.current = requestAnimationFrame(tick);
    return () => {
      if (rafRef.current) {
        cancelAnimationFrame(rafRef.current);
        rafRef.current = null;
      }
    };
  }, [isListening, voicePhase, isLoading, voiceStageOpen]);

  const attachMicAnalyser = async () => {
    if (!navigator.mediaDevices?.getUserMedia) return;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true, video: false });
      micStreamRef.current = stream;
      const AudioContextClass = window.AudioContext || window.webkitAudioContext;
      const ctx = new AudioContextClass();
      audioCtxRef.current = ctx;
      const source = ctx.createMediaStreamSource(stream);
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 128;
      analyser.smoothingTimeConstant = 0.78;
      source.connect(analyser);
      analyserRef.current = analyser;
    } catch {}
  };

  const releaseMicAnalyser = () => {
    if (micStreamRef.current) {
      micStreamRef.current.getTracks().forEach((t) => t.stop());
      micStreamRef.current = null;
    }
    analyserRef.current = null;
    if (audioCtxRef.current && audioCtxRef.current.state !== "closed") {
      audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
    }
  };

  const revealResponseSmoothly = (fullText, isVoiceMode) => {
    return new Promise((resolve) => {
      if (streamTimerRef.current) clearInterval(streamTimerRef.current);
      if (!fullText) {
        resolve("");
        return;
      }
      if (isVoiceMode) {
        setVoicePhase("speaking");
      }
      let index = 0;
      const step = fullText.length > 260 ? 5 : 3;
      setStreamingText("");

      streamTimerRef.current = setInterval(() => {
        index += step;
        if (index >= fullText.length) {
          clearInterval(streamTimerRef.current);
          streamTimerRef.current = null;
          setStreamingText("");
          resolve(fullText);
        } else {
          setStreamingText(fullText.slice(0, index));
        }
      }, 18);
    });
  };

  const sendMessage = async (textToSend, inputMode = "text") => {
    const trimmed = (textToSend ?? input).trim();
    if (!trimmed || isLoading) return;

    const isVoiceMode = inputMode === "voice";
    setMessages((prev) => [...prev, { role: "user", content: trimmed }]);
    if (textToSend === undefined) {
      setInput("");
    }
    setIsLoading(true);
    setStreamingText("");
    if (isVoiceMode) {
      setVoiceStageOpen(true);
      setVoicePhase("speaking");
    }

    try {
      const res = await fetch(`${API_BASE}/api/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: trimmed,
          input_mode: inputMode,
          speak_reply: isVoiceMode,
        }),
      });
      const data = await res.json();
      const finalText = data.response || "Yanıt alınamadı.";
      await revealResponseSmoothly(finalText, isVoiceMode);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: finalText,
        },
      ]);
    } catch {
      const errText = "Sunucuya bağlanılamadı. Backend servisinin açık olduğunu kontrol et.";
      await revealResponseSmoothly(errText, isVoiceMode);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: errText,
        },
      ]);
    } finally {
      setIsLoading(false);
      setStreamingText("");
      if (isVoiceMode) {
        setVoicePhase("idle");
      }
    }
  };

  const handleNewChat = async () => {
    if (isLoading) return;
    try {
      await fetch(`${API_BASE}/api/chat/reset`, { method: "POST" });
    } catch {}
    setVoiceStageOpen(false);
    setVoicePhase("idle");
    setMessages([
      {
        role: "assistant",
        content: "Yeni sohbet başlatıldı. Nasıl yardımcı olabilirim?",
      },
    ]);
  };

  const stopVoiceSession = () => {
    setIsListening(false);
    setVoicePhase("idle");
    setVoiceStageOpen(false);
    releaseMicAnalyser();
  };

  const toggleVoiceInput = async () => {
    if (isListening) {
      stopVoiceSession();
      return;
    }

    setVoiceStageOpen(true);
    setVoicePhase("listening");
    setIsListening(true);
    await attachMicAnalyser();

    const SpeechRecognition =
      window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
      return;
    }

    const recognition = new SpeechRecognition();
    recognition.lang = "tr-TR";
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;

    recognition.onresult = (event) => {
      const spoken = event.results?.[0]?.[0]?.transcript || "";
      setIsListening(false);
      releaseMicAnalyser();
      if (spoken.trim()) {
        sendMessage(spoken.trim(), "voice");
      } else {
        setVoicePhase("idle");
      }
    };
    recognition.onerror = () => {
      setIsListening(false);
      setVoicePhase("idle");
      releaseMicAnalyser();
    };
    recognition.onend = () => {
      setIsListening(false);
      releaseMicAnalyser();
    };
    recognition.start();
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage(undefined, "text");
    }
  };

  const orbScale = 1 + audioLevel * 0.24;
  const outerRingScale = 1 + audioLevel * 0.52;
  const innerRingScale = 1 + audioLevel * 0.34;

  return (
    <div className="layout">
      {sidebarOpen && (
        <aside className="rail">
          <div className="rail-top">
            <div className="brand">
              <span className="brand-dot" />
              <span className="brand-text">Aria</span>
            </div>

            <button
              type="button"
              className="new-chat-btn"
              onClick={handleNewChat}
              disabled={isLoading}
            >
              + New chat
            </button>
          </div>

          <div className="rail-spacer" />

          <div className="cam-card">
            <div className="cam-header">
              <span>Kamera</span>
              <span className={`cam-badge ${cameraActive ? "live" : ""}`}>
                {cameraActive ? "Aktif" : "Kapalı"}
              </span>
            </div>
            <div className="cam-viewport">
              <video ref={videoRef} autoPlay playsInline muted className="cam-video" />
              {!cameraActive && (
                <div className="cam-placeholder">Görüntü yok</div>
              )}
            </div>
            <div className="cam-note">
              {isListening ? "Mikrofon dinliyor..." : "Pinch ile sesli komut aktif"}
            </div>
          </div>
        </aside>
      )}

      <main className="main">
        <header className="topbar">
          <div className="topbar-left">
            <button
              type="button"
              className="icon-ghost"
              onClick={() => setSidebarOpen((v) => !v)}
              title="Kenar çubuğunu aç/kapat"
              aria-label="Kenar çubuğunu aç/kapat"
            >
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
                <rect x="3" y="4" width="18" height="16" rx="2" />
                <line x1="9" y1="4" x2="9" y2="20" />
              </svg>
            </button>
            <div className="model-meta">
              <span className="model-label">Aria</span>
              <span className="model-sub">Workspace</span>
            </div>
          </div>

          <div className="topbar-actions">
            <button
              type="button"
              className={`voice-mode-btn ${voiceStageOpen ? "active" : ""}`}
              onClick={() => (voiceStageOpen ? stopVoiceSession() : toggleVoiceInput())}
            >
              {voiceStageOpen ? "Ses modunu kapat" : "Ses modu"}
            </button>
            <button
              type="button"
              className="new-chat-pill"
              onClick={handleNewChat}
              disabled={isLoading}
            >
              New chat
            </button>
          </div>
        </header>

        {voiceStageOpen && (
          <div className="voice-overlay" role="dialog" aria-label="Sesli etkileşim">
            <div className="voice-overlay-top">
              <span className="voice-state-text">
                {isListening
                  ? "Dinleniyor"
                  : voicePhase === "speaking" || isLoading
                  ? "Yanıtlanıyor"
                  : "Beklemede"}
              </span>
              <button
                type="button"
                className="voice-close-btn"
                onClick={stopVoiceSession}
              >
                Kapat
              </button>
            </div>

            <div className="voice-center">
              <div className="orb-stage-box">
                <div
                  className="orb-wave-outer"
                  style={{
                    transform: `scale(${outerRingScale})`,
                    opacity: 0.22 + audioLevel * 0.45,
                  }}
                />
                <div
                  className="orb-wave-inner"
                  style={{
                    transform: `scale(${innerRingScale})`,
                    opacity: 0.35 + audioLevel * 0.5,
                  }}
                />
                <div
                  className={`orb-sphere ${voicePhase}`}
                  style={{
                    transform: `scale(${orbScale})`,
                  }}
                >
                  <div className="orb-glow-layer" />
                  <div className="orb-highlight" />
                </div>
              </div>

              <div className="voice-caption">
                {isListening
                  ? "Konuşabilirsin, ses frekansın takip ediliyor"
                  : voicePhase === "speaking" || isLoading
                  ? "Aria sesli yanıt veriyor"
                  : "Konuşmak için alttaki mikrofona bas"}
              </div>
            </div>
          </div>
        )}

        <div className="messages-wrap">
          <div className="messages-container">
            {messages.map((msg, idx) =>
              msg.role === "user" ? (
                <div key={idx} className="row-user">
                  <div className="bubble-user">{msg.content}</div>
                </div>
              ) : (
                <div key={idx} className="row-assistant">
                  <div className="avatar-aria">A</div>
                  <div className="assistant-col">
                    <div className="assistant-author">Aria</div>
                    <FormattedResponse content={msg.content} />
                  </div>
                </div>
              )
            )}

            {isLoading && (
              <div className="row-assistant">
                <div className="avatar-aria">A</div>
                <div className="assistant-col">
                  <div className="assistant-author">Aria</div>
                  {streamingText ? (
                    <FormattedResponse content={streamingText} />
                  ) : (
                    <div className="typing-dots">
                      <span />
                      <span />
                      <span />
                    </div>
                  )}
                </div>
              </div>
            )}

            <div ref={chatEndRef} />
          </div>
        </div>

        <footer className="footer">
          <div className="footer-container">
            <div className="chips">
              {QUICK_COMMANDS.map((cmd) => (
                <button
                  key={cmd}
                  type="button"
                  className="chip"
                  onClick={() => sendMessage(cmd, "text")}
                  disabled={isLoading}
                >
                  {cmd}
                </button>
              ))}
            </div>

            <div className="composer">
              <textarea
                ref={textareaRef}
                rows={1}
                className="composer-textarea"
                placeholder={
                  isListening ? "Seni dinliyorum..." : "Aria'ya mesaj gönder..."
                }
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={handleKeyDown}
              />

              <div className="composer-btns">
                <button
                  type="button"
                  className={`tool-btn ${isListening ? "active" : ""}`}
                  onClick={toggleVoiceInput}
                  title="Sesli giriş"
                  aria-label="Sesli giriş"
                >
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
                    <rect x="9" y="3" width="6" height="11" rx="3" />
                    <path d="M5 10a7 7 0 0 0 14 0" />
                    <line x1="12" y1="17" x2="12" y2="21" />
                  </svg>
                </button>

                <button
                  type="button"
                  className="send-circle"
                  onClick={() => sendMessage(undefined, "text")}
                  disabled={isLoading || !input.trim()}
                  aria-label="Gönder"
                >
                  <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
                    <line x1="12" y1="19" x2="12" y2="5" />
                    <polyline points="6 11 12 5 18 11" />
                  </svg>
                </button>
              </div>
            </div>
          </div>
        </footer>
      </main>
    </div>
  );
}
