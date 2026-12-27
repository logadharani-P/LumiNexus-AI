import { useCallback, useEffect, useRef, useState } from "react";
import {
  History,
  MapPin,
  Mic,
  Plus,
  RotateCw,
  Send,
  Volume2,
  VolumeX,
  X,
  Wrench,
} from "lucide-react";
import { api, apiError } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { useSettings } from "../settings/SettingsContext";
import { AiOrb, type OrbState } from "./AiOrb";
import type {
  AgentStatus,
  ChatMessage,
  ChatResponse,
  ConversationDetail,
  ConversationSummary,
  PendingApproval,
  ToolExecution,
} from "../types";
import { Badge, Button, Spinner } from "./ui";

const CONVERSATION_KEY = (role: string) => `luminexus_ai_conversation:${role}`;

function statusTone(status: string): "green" | "amber" {
  return status === "success" ? "green" : "amber";
}

export function AIAssistant() {
  const { user } = useAuth();
  const { settings, voiceLang, t } = useSettings();
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [location, setLocation] = useState<{ location_text: string; latitude: number; longitude: number } | null>(null);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [showHistory, setShowHistory] = useState(false);
  const [status, setStatus] = useState<AgentStatus | null>(null);
  const [lastUser, setLastUser] = useState("");
  const [orbState, setOrbState] = useState<OrbState>("idle");
  const [speaking, setSpeaking] = useState(false);
  const speakingRef = useRef(false);
  const conversationIdRef = useRef<string | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);
  const recognitionRef = useRef<any>(null);
  const speechSupported = typeof window !== "undefined" && "speechSynthesis" in window;

  const stopSpeaking = useCallback(() => {
    window.speechSynthesis?.cancel();
    speakingRef.current = false;
    setSpeaking(false);
    setOrbState((previous) => (previous === "speaking" ? "idle" : previous));
  }, []);

  const speakText = useCallback(
    (text: string) => {
      if (!settings.voice.speech || !speechSupported || !text.trim()) return;
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = voiceLang;
      utterance.rate = settings.voice.rate;
      utterance.onend = () => {
        speakingRef.current = false;
        setSpeaking(false);
        setOrbState("idle");
      };
      utterance.onerror = () => {
        speakingRef.current = false;
        setSpeaking(false);
        setOrbState("error");
        setError("Speech synthesis failed. Type your reply instead.");
      };
      speakingRef.current = true;
      setSpeaking(true);
      setOrbState("speaking");
      window.speechSynthesis.speak(utterance);
    },
    [settings.voice.speech, settings.voice.rate, voiceLang, speechSupported],
  );

  const loadConversation = useCallback(
    async (id: string) => {
      const role = user?.role;
      if (!role) return;
      try {
        const { data } = await api.get<ConversationDetail>(`/ai/conversations/${id}`);
        const mapped: ChatMessage[] = data.messages.map((message) => ({
          role: message.role === "user" ? "user" : "assistant",
          content: message.content,
          mode: (message.metadata?.mode as "gemini" | "fallback") || undefined,
        }));
        if (data.tool_executions.length > 0) {
          for (let index = mapped.length - 1; index >= 0; index -= 1) {
            if (mapped[index].role === "assistant") {
              mapped[index].tool_executions = data.tool_executions;
              break;
            }
          }
        }
        setMessages(mapped);
        setConversationId(id);
        conversationIdRef.current = id;
        localStorage.setItem(CONVERSATION_KEY(role), id);
        setShowHistory(false);
        setError(null);
      } catch (err) {
        setError(apiError(err));
      }
    },
    [user?.role],
  );

  useEffect(() => {
    if (!user) return;
    let cancelled = false;
    setMessages([]);
    setConversationId(null);
    conversationIdRef.current = null;
    setError(null);
    setShowHistory(false);

    api.get<AgentStatus>("/ai/status").then(({ data }) => {
      if (!cancelled) setStatus(data);
    }).catch(() => {
      if (!cancelled) {
        setStatus({
          gemini_configured: false,
          gemini_model: "gemini-2.0-flash",
          mode: "fallback",
          persistence: "database",
          smtp_enabled: false,
          verification_mode: "advisory",
          tool_limits: {},
        });
      }
    });

    api.get<{ items: ConversationSummary[]; count: number }>("/ai/conversations")
      .then(({ data }) => {
        if (cancelled) return;
        setConversations(data.items);
        const saved = localStorage.getItem(CONVERSATION_KEY(user.role));
        if (saved && data.items.some((item) => item.id === saved)) {
          void loadConversation(saved);
        } else {
          localStorage.removeItem(CONVERSATION_KEY(user.role));
        }
      })
      .catch(() => {
        if (!cancelled) setConversations([]);
      });

    return () => {
      cancelled = true;
    };
  }, [user?.id, user?.role, loadConversation]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  useEffect(() => {
    const openAssistant = () => setOpen(true);
    window.addEventListener("luminexus:open-assistant", openAssistant);
    return () => window.removeEventListener("luminexus:open-assistant", openAssistant);
  }, []);

  useEffect(
    () => () => {
      window.speechSynthesis?.cancel();
      recognitionRef.current?.stop();
    },
    [],
  );

  const send = useCallback(
    async (text?: string) => {
      const message = (text ?? input).trim();
      if (!message || loading || !user) return;
      const pendingUser: ChatMessage = { role: "user", content: message };
      setMessages((previous) => [...previous, pendingUser]);
      setInput("");
      setError(null);
      setLoading(true);
      setLastUser(message);
      setOrbState("processing");
      try {
        const { data } = await api.post<ChatResponse>("/ai/chat", {
          agent: user.role,
          message,
          conversation_id: conversationIdRef.current ?? undefined,
          location: location ?? undefined,
        });
        if (data.conversation_id) {
          setConversationId(data.conversation_id);
          conversationIdRef.current = data.conversation_id;
          localStorage.setItem(CONVERSATION_KEY(user.role), data.conversation_id);
        }
        const reply: ChatMessage = {
          role: "assistant",
          content: data.reply,
          mode: data.mode,
          tool_executions: data.tool_executions ?? [],
          pending_approval: data.pending_approval ?? null,
          status: data.status,
        };
        setMessages((previous) => [...previous, reply]);
        if (data.status === "error") {
          setError(data.reply);
          setOrbState("error");
        } else if (settings.voice.speech && speechSupported) {
          speakText(data.reply);
        } else {
          setOrbState("idle");
        }
        api.get<{ items: ConversationSummary[]; count: number }>("/ai/conversations")
          .then(({ data: list }) => setConversations(list.items))
          .catch(() => {});
      } catch (err) {
        setError(apiError(err));
        setOrbState("error");
      } finally {
        setLoading(false);
        setLocation(null);
      }
    },
    [input, loading, location, user?.role, speakText],
  );

  const retry = useCallback(() => {
    if (lastUser && !loading) void send(lastUser);
  }, [lastUser, loading, send]);

  const newChat = useCallback(async () => {
    if (!user) return;
    try {
      const { data } = await api.post<ConversationSummary>("/ai/conversations", { title: "New conversation" });
      setConversationId(data.id);
      conversationIdRef.current = data.id;
      setMessages([]);
      setError(null);
      setShowHistory(false);
      localStorage.setItem(CONVERSATION_KEY(user.role), data.id);
      setConversations((previous) => [data, ...previous]);
    } catch (err) {
      setError(apiError(err));
    }
  }, [user?.role]);

  const confirmPending = (approval: PendingApproval, decision: "approve" | "reject" | "send") => {
    const payload = (approval.payload ?? {}) as Record<string, unknown>;
    let text = "";
    if (approval.kind === "verification") {
      text = `confirm ${decision} the verification for ${String(payload.task_code ?? payload.task_id ?? "")}`;
    } else if (approval.kind === "leave_decision") {
      text = `confirm ${decision} the leave`;
    } else {
      text = "confirm send the leave";
    }
    void send(text);
  };

  const stopListening = () => {
    recognitionRef.current?.stop();
    setOrbState((previous) => (previous === "listening" ? "idle" : previous));
  };

  const useVoice = () => {
    const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRecognition) {
      setError("Voice input is not supported in this browser. Type your message instead.");
      return;
    }
    if (recognitionRef.current) {
      stopListening();
      return;
    }
    try {
      const recognition = new SpeechRecognition();
      recognition.lang = voiceLang;
      recognition.interimResults = true;
      recognition.continuous = false;
      recognition.onresult = (event: any) => {
        const transcript = Array.from(event.results as any[])
          .map((result: any) => result[0])
          .map((item: any) => item.transcript)
          .join("");
        setInput(transcript);
      };
      recognition.onend = () => {
        if (recognitionRef.current === recognition) {
          setOrbState((previous) => (previous === "listening" ? "idle" : previous));
        }
      };
      recognition.onerror = () => {
        setError("Voice input failed. Please try again or type your message.");
        setOrbState("error");
      };
      recognition.start();
      recognitionRef.current = recognition;
      setOrbState("listening");
    } catch {
      setError("Voice input could not start.");
      setOrbState("error");
    }
  };

  const useGeolocation = () => {
    if (!navigator.geolocation) {
      setError("Geolocation is not available in this browser.");
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (position) => {
        setLocation({
          location_text: "GPS location",
          latitude: position.coords.latitude,
          longitude: position.coords.longitude,
        });
        setError(null);
      },
      () => setError("Location permission was denied. You can type an area or landmark instead."),
      { enableHighAccuracy: true, timeout: 10000 },
    );
  };

  const lastAssistant = [...messages].reverse().find((message) => message.role === "assistant");
  const currentMode = lastAssistant?.mode ?? status?.mode ?? "fallback";
  const geminiLive = Boolean(status?.gemini_configured) && currentMode === "gemini";
  const latestPending = messages.length > 0 && messages[messages.length - 1].role === "assistant"
    ? messages[messages.length - 1].pending_approval ?? null
    : null;

  const speakLast = () => {
    if (speaking) {
      stopSpeaking();
      return;
    }
    if (lastAssistant) speakText(lastAssistant.content);
  };

  const suggestions =
    user?.role === "citizen"
      ? [
          "Report a faulty streetlight near a landmark",
          "Track my latest complaint",
          "Show my complaint history",
        ]
      : user?.role === "employee"
        ? [
            "Show my assigned tasks",
            "Accept or reject a task with a reason",
            "Prepare a leave request",
            "Upload completion evidence",
          ]
        : [
            "Show unresolved complaints",
            "Review pending maintenance verification",
            "Review pending leave requests",
            "Show municipal analytics",
          ];

  const placeholder =
    user?.role === "citizen"
      ? "Describe the fault or ask for your complaint status…"
      : user?.role === "employee"
        ? "Ask about a task, evidence or leave…"
        : "Ask about complaints, tasks, verification or analytics…";

  return (
    <>
      <button
        onClick={() => setOpen((value) => !value)}
        className="fixed bottom-6 right-6 z-40 flex h-16 w-16 items-center justify-center rounded-full bg-coffee-700 text-ivory shadow-gold transition hover:bg-coffee-800"
        aria-label="Toggle AI assistant"
      >
        {open ? <X className="h-6 w-6" /> : <AiOrb state={orbState} size={40} />}
      </button>

      {open ? (
        <div className="fixed bottom-24 right-6 z-40 flex h-[620px] w-[min(430px,calc(100vw-2rem))] flex-col overflow-hidden rounded-2xl border border-coffee-200/15 bg-coffee-900 text-ivory shadow-soft">
          <div className="flex items-center gap-3 border-b border-coffee-200/10 bg-coffee-950/50 px-4 py-3">
            <AiOrb state={orbState} size={42} />
            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-2">
                <p className="truncate font-display text-sm font-semibold text-ivory">{t("assistant.title")}</p>
                <Badge tone={orbState === "error" ? "red" : orbState === "idle" ? "slate" : "gold"}>
                  {orbState === "idle" ? t("assistant.idle") : t(`assistant.${orbState}`)}
                </Badge>
              </div>
              <p className="truncate text-xs text-ivory/50">
                {user?.role === "citizen"
                  ? "Report and track faults · voice-first"
                  : user?.role === "employee"
                    ? "Assignments, evidence and leave"
                    : "Operations, verification and analytics"}
                {" · "}
                {geminiLive ? `Gemini · ${status?.gemini_model ?? "live"}` : t("assistant.fallback")}
                {" · "}server-persistent
              </p>
            </div>
            <button
              onClick={speakLast}
              className="rounded-lg p-1.5 text-ivory/60 transition hover:bg-white/5 hover:text-ivory"
              aria-label={speaking ? t("assistant.stopSpeak") : t("assistant.speak")}
              title={speaking ? t("assistant.stopSpeak") : t("assistant.speak")}
            >
              {speaking ? <VolumeX className="h-4 w-4" /> : <Volume2 className="h-4 w-4" />}
            </button>
            <button
              onClick={() => setShowHistory((value) => !value)}
              className="rounded-lg p-1.5 text-ivory/50 transition hover:bg-white/5 hover:text-ivory"
              aria-label={t("assistant.history")}
              title={t("assistant.history")}
            >
              <History className="h-4 w-4" />
            </button>
            <button
              onClick={() => void newChat()}
              className="rounded-lg p-1.5 text-ivory/50 transition hover:bg-white/5 hover:text-ivory"
              aria-label={t("assistant.newChat")}
              title={t("assistant.newChat")}
            >
              <Plus className="h-4 w-4" />
            </button>
            <button
              onClick={() => setOpen(false)}
              className="rounded-lg p-1.5 text-ivory/50 transition hover:bg-white/5 hover:text-ivory"
              aria-label="Close assistant"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          {showHistory ? (
            <div className="max-h-48 overflow-y-auto border-b border-white/10 bg-night-900/40 px-3 py-2">
              <div className="mb-2 flex items-center justify-between">
                <p className="text-xs font-semibold text-slate-300">Conversations</p>
                <button
                  onClick={() => void newChat()}
                  className="text-xs text-brand-300 hover:text-brand-200"
                >
                  New chat
                </button>
              </div>
              {conversations.length === 0 ? (
                <p className="py-2 text-xs text-slate-500">No saved conversations yet.</p>
              ) : (
                <ul className="space-y-1">
                  {conversations.map((conversation) => (
                    <li key={conversation.id}>
                      <button
                        onClick={() => void loadConversation(conversation.id)}
                        className={`w-full rounded-lg px-2 py-1.5 text-left transition ${
                          conversation.id === conversationId
                            ? "bg-brand-500/15 text-white"
                            : "text-slate-300 hover:bg-white/5"
                        }`}
                      >
                        <span className="block truncate text-xs">{conversation.title}</span>
                        <span className="text-[10px] text-slate-500">
                          {conversation.message_count ?? 0} messages ·{" "}
                          {new Date(conversation.updated_at).toLocaleString()}
                        </span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          ) : null}

          <div className="flex-1 space-y-3 overflow-y-auto px-4 py-4">
            {messages.length === 0 && !loading ? (
              <div className="mt-8 text-center">
                <AiOrb state={orbState} size={64} />
                <p className="mt-4 font-display text-xl font-semibold text-ivory">How can I help?</p>
                <p className="mx-auto mt-1 max-w-xs text-sm text-ivory/50">{placeholder}</p>
                <div className="mt-4 flex flex-wrap justify-center gap-2">
                  {suggestions.map((suggestion) => (
                    <button
                      key={suggestion}
                      type="button"
                      onClick={() => void send(suggestion)}
                      className="rounded-full border border-coffee-200/15 bg-coffee-800/50 px-3 py-1.5 text-left text-xs text-ivory/75 transition hover:border-gold-300/40 hover:text-ivory"
                    >
                      {suggestion}
                    </button>
                  ))}
                </div>
                <p className="mx-auto mt-4 max-w-xs text-[11px] text-ivory/35">
                  {status?.gemini_configured
                    ? "Live Gemini is configured. Chat history and tool activity are saved server-side."
                    : "Fallback mode: live Gemini is not configured. Deterministic tool orchestration is active; chats are saved server-side."}
                </p>
              </div>
            ) : null}
            {messages.map((message, index) => {
              const isLatest = index === messages.length - 1;
              return (
                <div key={`${message.role}-${index}`} className="max-w-[95%]">
                  <div
                    className={`ml-auto rounded-xl px-3 py-2 text-sm leading-relaxed ${
                      message.role === "user"
                        ? "ml-auto bg-coffee-700 text-ivory"
                        : "bg-coffee-800/60 text-ivory/90"
                    }`}
                  >
                    {message.content}
                    {message.role === "assistant" && message.mode === "fallback" ? (
                      <p className="mt-1 text-[11px] text-gold-200/80">
                        Fallback mode · deterministic tool orchestration (no live Gemini call).
                      </p>
                    ) : null}
                  </div>
                  {message.role === "assistant" && message.tool_executions && message.tool_executions.length > 0 ? (
                    <details className="mt-1 rounded-lg border border-coffee-200/10 bg-coffee-950/40 p-2">
                      <summary className="flex cursor-pointer items-center gap-2 text-xs text-ivory/50">
                        <Wrench className="h-3.5 w-3.5" />
                        Tool activity ({message.tool_executions.length})
                      </summary>
                      <ul className="mt-2 space-y-2">
                        {message.tool_executions.map((execution: ToolExecution) => (
                          <li key={execution.id} className="rounded-md border border-coffee-200/10 bg-coffee-900/50 p-2">
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-mono text-xs text-ivory/70">{execution.tool_name}</span>
                              <Badge tone={statusTone(execution.execution_status)}>{execution.execution_status}</Badge>
                            </div>
                            {execution.result_summary ? (
                              <p className="mt-1 whitespace-pre-wrap text-[11px] text-ivory/45">
                                {execution.result_summary}
                              </p>
                            ) : null}
                            {execution.error_message ? (
                              <p className="mt-1 text-[11px] text-rose-300">{execution.error_message}</p>
                            ) : null}
                            {execution.input_arguments ? (
                              <details className="mt-1">
                                <summary className="cursor-pointer text-[11px] text-ivory/35">Arguments</summary>
                                <pre className="mt-1 overflow-x-auto text-[10px] text-ivory/40">
                                  {JSON.stringify(execution.input_arguments, null, 2)}
                                </pre>
                              </details>
                            ) : null}
                          </li>
                        ))}
                      </ul>
                    </details>
                  ) : null}
                  {message.role === "assistant" && message.status === "error" ? (
                    <div className="mt-2 rounded-lg border border-rose-400/30 bg-rose-500/10 p-2 text-xs text-rose-200">
                      The agent could not complete this request.{" "}
                      <button
                        onClick={() => retry()}
                        className="font-semibold underline"
                      >
                        Retry
                      </button>
                    </div>
                  ) : null}
                  {isLatest && latestPending ? (
                    <div className="mt-2 rounded-xl border border-gold-300/30 bg-gold-400/10 p-3">
                      <p className="text-xs font-semibold text-gold-100">{t("assistant.confirm")}</p>
                      <p className="mt-1 text-xs text-ivory/80">{latestPending.summary}</p>
                      <div className="mt-2 flex flex-wrap gap-2">
                        {latestPending.kind === "leave_email" ? (
                          <Button size="sm" onClick={() => confirmPending(latestPending, "send")}>
                            {t("assistant.sendEmail")}
                          </Button>
                        ) : (
                          <>
                            <Button size="sm" onClick={() => confirmPending(latestPending, "approve")}>
                              {t("assistant.approve")}
                            </Button>
                            <Button size="sm" variant="secondary" onClick={() => confirmPending(latestPending, "reject")}>
                              {t("assistant.reject")}
                            </Button>
                          </>
                        )}
                      </div>
                    </div>
                  ) : null}
                </div>
              );
            })}
            {loading ? (
              <div className="flex items-center gap-2 text-sm text-ivory/50">
                <Spinner /> Running agent tools…
              </div>
            ) : null}
            {error ? (
              <div className="rounded-lg border border-rose-400/30 bg-rose-500/10 p-3 text-sm text-rose-200">
                <p>{error}</p>
                {lastUser ? (
                  <button
                    onClick={() => retry()}
                    className="mt-2 inline-flex items-center gap-1 font-semibold underline"
                  >
                    <RotateCw className="h-3.5 w-3.5" /> Retry
                  </button>
                ) : null}
              </div>
            ) : null}
            <div ref={bottomRef} />
          </div>

          <div className="border-t border-coffee-200/10 bg-coffee-950/40 p-3">
            <div className="mb-2 flex flex-wrap items-center gap-2">
              <Button size="sm" variant="secondary" onClick={useGeolocation}>
                <MapPin className="h-4 w-4" /> {t("assistant.useLocation")}
              </Button>
              <Button
                size="sm"
                variant="ghost"
                onClick={useVoice}
                className={orbState === "listening" ? "text-gold-200" : ""}
              >
                <Mic className="h-4 w-4" />
                {orbState === "listening" ? t("assistant.stop") : t("assistant.listen")}
              </Button>
              <span className="text-[10px] uppercase tracking-wide text-ivory/30">{voiceLang}</span>
              {speaking ? (
                <button
                  type="button"
                  onClick={stopSpeaking}
                  className="inline-flex items-center gap-1 text-xs text-ivory/50 hover:text-ivory"
                >
                  <VolumeX className="h-3.5 w-3.5" /> {t("assistant.stopSpeak")}
                </button>
              ) : null}
            </div>
            <div className="flex items-end gap-2">
              <textarea
                value={input}
                onChange={(event) => setInput(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter" && !event.shiftKey) {
                    event.preventDefault();
                    void send();
                  }
                }}
                rows={2}
                placeholder={placeholder}
                className="max-h-32 flex-1 resize-none rounded-xl border border-coffee-200/10 bg-coffee-950/70 px-3 py-2 text-sm text-ivory placeholder:text-ivory/30 focus:border-gold-300/50 focus:outline-none"
              />
              <Button onClick={() => void send()} disabled={loading || !input.trim()} size="md">
                {loading ? <Spinner /> : <Send className="h-4 w-4" />}
              </Button>
            </div>
          </div>
        </div>
      ) : null}
    </>
  );
}