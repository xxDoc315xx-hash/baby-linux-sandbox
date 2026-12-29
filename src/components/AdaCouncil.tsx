import React, { useEffect, useRef, useState } from "react";
import {
  Send,
  Monitor,
  Cpu,
  User,
  Trash2,
  Radio,
  ShieldCheck,
  Power,
  Square,
  RefreshCw,
  ExternalLink,
  Image as ImageIcon,
} from "lucide-react";

type RelaySender = "doc" | "work_ada" | "website_ada" | "desktop_ada" | "spark";

interface RelayLink {
  title: string;
  url: string;
}

interface RelayMessage {
  id: string;
  sender: RelaySender;
  senderLabel: string;
  text: string;
  time: string;
  links?: RelayLink[];
  images?: string[];
}

function isSafeHttpUrl(raw: string): boolean {
  try {
    const parsed = new URL(raw);
    return parsed.protocol === "https:" || parsed.protocol === "http:";
  } catch {
    return false;
  }
}

function urlHostLabel(raw: string): string {
  try {
    return new URL(raw).hostname.replace(/^www\./i, "");
  } catch {
    return "";
  }
}

function renderTextWithLinks(text: string): React.ReactNode {
  const tokenRe = /\[([^\]\n]+)\]\((https?:\/\/[^\s<>()]+)\)|(https?:\/\/[^\s<>()]+[^\s<>().,;:!?'"])/gi;
  const nodes: React.ReactNode[] = [];
  let lastIdx = 0;
  let match: RegExpExecArray | null;
  let keyIdx = 0;
  while ((match = tokenRe.exec(text)) !== null) {
    if (match.index > lastIdx) {
      nodes.push(<React.Fragment key={`t-${keyIdx++}`}>{text.slice(lastIdx, match.index)}</React.Fragment>);
    }
    const label = match[1] || match[3];
    const url = (match[2] || match[3] || "").trim();
    if (url && isSafeHttpUrl(url)) {
      nodes.push(
        <a
          key={`l-${keyIdx++}`}
          href={url}
          target="_blank"
          rel="noopener noreferrer"
          className="text-sky-300 hover:text-sky-200 underline decoration-sky-500/60 underline-offset-2 break-all"
        >
          {label}
        </a>
      );
    } else {
      nodes.push(<React.Fragment key={`r-${keyIdx++}`}>{match[0]}</React.Fragment>);
    }
    lastIdx = tokenRe.lastIndex;
  }
  if (lastIdx < text.length) {
    nodes.push(<React.Fragment key={`t-${keyIdx++}`}>{text.slice(lastIdx)}</React.Fragment>);
  }
  return nodes;
}

const RelayImageCard: React.FC<{ url: string }> = ({ url }) => {
  const [failed, setFailed] = useState(false);
  if (!isSafeHttpUrl(url)) return null;
  if (failed) {
    return (
      <a
        href={url}
        target="_blank"
        rel="noopener noreferrer"
        className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-stone-950/70 border border-stone-700/70 hover:border-sky-500/60 text-xs text-sky-300 hover:text-sky-200 transition-colors"
      >
        <ImageIcon className="w-3.5 h-3.5 shrink-0" />
        <span className="truncate max-w-[200px]">Open image ({urlHostLabel(url) || "link"})</span>
        <ExternalLink className="w-3 h-3 shrink-0 opacity-75" />
      </a>
    );
  }
  return (
    <a
      href={url}
      target="_blank"
      rel="noopener noreferrer"
      className="group block overflow-hidden rounded-xl border border-stone-700/70 bg-stone-950/60 hover:border-sky-400/70 transition-colors max-w-[260px]"
      title="Open full image in a new tab"
    >
      <img
        src={url}
        alt={`Shared from ${urlHostLabel(url) || "the web"}`}
        loading="lazy"
        referrerPolicy="no-referrer"
        onError={() => setFailed(true)}
        className="block max-h-52 w-full object-cover group-hover:opacity-95 transition-opacity"
      />
    </a>
  );
}

interface RelaySessionInfo {
  active: boolean;
  busy: boolean;
  turnsUsed: number;
  aiOnlyStreak: number;
  cooldownSec: number;
  lastReplyMs: number;
  lastError: string;
  lastStatus: string;
  pausedForTopic: boolean;
}

const DEFAULT_SESSION: RelaySessionInfo = {
  active: false,
  busy: false,
  turnsUsed: 0,
  aiOnlyStreak: 0,
  cooldownSec: 10,
  lastReplyMs: 0,
  lastError: "",
  lastStatus: "Stopped by default on boot — click Open Room to start.",
  pausedForTopic: false,
};

const SENDER_STYLES: Record<
  RelaySender,
  {
    nameColor: string;
    bubble: string;
    legacy?: boolean;
  }
> = {
  doc: {
    nameColor: "text-emerald-300",
    bubble: "bg-emerald-950/60 border-emerald-700/50 text-stone-100 ml-auto",
  },
  work_ada: {
    nameColor: "text-amber-300",
    bubble: "bg-amber-950/45 border-amber-700/45 text-stone-100",
  },
  desktop_ada: {
    nameColor: "text-sky-300",
    bubble: "bg-sky-950/45 border-sky-700/50 text-stone-100",
  },
  website_ada: {
    nameColor: "text-stone-400",
    bubble: "bg-stone-900/70 border-stone-700/60 text-stone-300",
    legacy: true,
  },
  spark: {
    nameColor: "text-stone-400",
    bubble: "bg-stone-900/70 border-stone-700/60 text-stone-300",
    legacy: true,
  },
};

function isHeartbeatOnline(iso: string): boolean {
  if (!iso) return false;
  const ms = Date.parse(iso);
  return Number.isFinite(ms) && Date.now() - ms <= 90_000;
}

export default function AdaCouncil() {
  const [messages, setMessages] = useState<RelayMessage[]>([]);
  const [input, setInput] = useState("");
  const [isSending, setIsSending] = useState(false);
  const [isToggling, setIsToggling] = useState(false);
  const [isStopping, setIsStopping] = useState(false);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [desktopHeartbeatAt, setDesktopHeartbeatAt] = useState("");
  const [pendingRoundId, setPendingRoundId] = useState("");
  const [desktopOnline, setDesktopOnline] = useState(false);
  const [relaySession, setRelaySession] = useState<RelaySessionInfo>(DEFAULT_SESSION);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages.length, isSending, relaySession.busy]);

  useEffect(() => {
    setDesktopOnline(isHeartbeatOnline(desktopHeartbeatAt));
    const timer = setInterval(() => {
      setDesktopOnline(isHeartbeatOnline(desktopHeartbeatAt));
    }, 5000);
    return () => clearInterval(timer);
  }, [desktopHeartbeatAt]);

  const applyServerPayload = (data: any) => {
    if (!data?.success) return;
    if (Array.isArray(data.messages)) setMessages(data.messages);
    if (typeof data.desktopHeartbeatAt === "string") setDesktopHeartbeatAt(data.desktopHeartbeatAt);
    if (typeof data.pendingRoundId === "string") setPendingRoundId(data.pendingRoundId);
    if (data.relaySession && typeof data.relaySession === "object") {
      setRelaySession({ ...DEFAULT_SESSION, ...data.relaySession });
    }
  };

  const refreshRelay = async () => {
    setIsRefreshing(true);
    setErrorMsg(null);
    try {
      const r = await fetch("/api/ada-council");
      const data = await r.json();
      applyServerPayload(data);
    } catch {
      setErrorMsg("Could not refresh Ada Relay right now.");
    } finally {
      setIsRefreshing(false);
    }
  };

  // Single lightweight load on tab open — zero background polling or live Firestore push on the website
  useEffect(() => {
    let active = true;
    fetch("/api/ada-council")
      .then((r) => r.json())
      .then((data) => {
        if (active) applyServerPayload(data);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  const handleStop = async () => {
    if (isStopping) return;
    setErrorMsg(null);
    setIsStopping(true);
    try {
      const res = await fetch("/api/ada-council/stop", { method: "POST" });
      const data = await res.json();
      if (!res.ok || !data?.success) throw new Error(data?.error || "Failed to stop Ada Relay");
      applyServerPayload(data);
    } catch (err: any) {
      setErrorMsg(err?.message || "Could not stop Ada Relay.");
    } finally {
      setIsStopping(false);
    }
  };

  const handleToggleSession = async () => {
    if (isToggling) return;
    setErrorMsg(null);
    setIsToggling(true);
    try {
      const nextActive = !relaySession.active;
      const res = await fetch("/api/ada-council/session", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ active: nextActive }),
      });
      const data = await res.json();
      if (!res.ok || !data?.success) throw new Error(data?.error || "Failed to toggle Open Room");
      applyServerPayload(data);
    } catch (err: any) {
      setErrorMsg(err?.message || "Could not toggle Open Room.");
    } finally {
      setIsToggling(false);
    }
  };

  const handleSend = async (e?: React.FormEvent) => {
    e?.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || isSending) return;
    setInput("");
    setErrorMsg(null);
    setIsSending(true);
    try {
      const res = await fetch("/api/ada-council/post", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          sender: "doc",
          senderLabel: "Doc",
          text: trimmed,
          pingDesktop: relaySession.active,
        }),
      });
      const data = await res.json();
      if (!res.ok || !data?.success) {
        throw new Error(data?.error || "Could not post to Ada Relay.");
      }
      applyServerPayload(data);
    } catch (err: any) {
      setErrorMsg(err?.message || "Could not reach Ada Relay right now.");
    } finally {
      setIsSending(false);
    }
  };

  const handleClear = async () => {
    if (isSending) return;
    setErrorMsg(null);
    try {
      const res = await fetch("/api/ada-council/clear", { method: "POST" });
      const data = await res.json();
      if (data?.success) {
        applyServerPayload(data);
      }
    } catch {}
  };

  const formatTime = (iso: string) => {
    if (!iso) return "";
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return "";
    return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  };

  return (
    <div className="max-w-5xl w-full mx-auto px-4 sm:px-6 py-4 flex-1 flex flex-col gap-3">
      {/* Header & 3 Real Seats */}
      <div className="bg-stone-900/90 border border-stone-800 rounded-2xl p-4 shadow-lg space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-amber-950/90 border border-amber-700/60 flex items-center justify-center text-amber-400">
              <ShieldCheck className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-white tracking-wide">
                Ada Relay — Open 3-Way Chatroom
              </h2>
              <p className="text-xs text-stone-400">
                Website stays light (on-demand Refresh, zero background polling) so it never overloads.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={handleStop}
              disabled={isStopping}
              title="Stop both Adas immediately and clear any queued ping"
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold border transition-colors cursor-pointer disabled:opacity-50 ${
                relaySession.active || relaySession.busy || pendingRoundId
                  ? "bg-rose-600 hover:bg-rose-500 text-white border-rose-400/70 shadow-sm"
                  : "bg-rose-950/60 hover:bg-rose-900/70 text-rose-200 border-rose-800/70"
              }`}
            >
              <Square className="w-3.5 h-3.5 fill-current" />
              <span>{isStopping ? "Stopping..." : relaySession.active || relaySession.busy ? "Stop Both" : "Stopped"}</span>
            </button>

            <button
              type="button"
              onClick={handleToggleSession}
              disabled={isToggling}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold border transition-colors cursor-pointer disabled:opacity-50 ${
                relaySession.active
                  ? "bg-emerald-700 hover:bg-emerald-600 text-white border-emerald-500/60"
                  : "bg-stone-800 hover:bg-stone-700 text-stone-200 border-stone-700"
              }`}
            >
              <Power className="w-3.5 h-3.5" />
              <span>{relaySession.active ? "Open Room: ON" : "Open Room: Paused"}</span>
            </button>

            <button
              type="button"
              onClick={refreshRelay}
              disabled={isRefreshing}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-stone-800 hover:bg-stone-700 text-stone-200 border border-stone-700 transition-colors cursor-pointer disabled:opacity-50"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${isRefreshing ? "animate-spin" : ""}`} />
              <span>Refresh</span>
            </button>

            <button
              onClick={handleClear}
              disabled={isSending}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-stone-800 hover:bg-stone-700 text-stone-300 border border-stone-700 transition-colors cursor-pointer disabled:opacity-50"
            >
              <Trash2 className="w-3.5 h-3.5" />
              <span>Clear Room</span>
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5 text-xs">
          <div className="flex items-center justify-between px-3 py-2 rounded-xl bg-emerald-950/35 border border-emerald-800/50">
            <div className="flex items-center gap-2">
              <User className="w-4 h-4 text-emerald-400 shrink-0" />
              <div>
                <div className="font-semibold text-emerald-200">Doc</div>
                <div className="text-[11px] text-stone-400">Sets the topic anytime</div>
              </div>
            </div>
            <span className="text-[11px] font-medium text-emerald-300">Active</span>
          </div>

          <div className="flex items-center justify-between px-3 py-2 rounded-xl bg-sky-950/30 border border-sky-800/50">
            <div className="flex items-center gap-2">
              <Monitor className="w-4 h-4 text-sky-400 shrink-0" />
              <div>
                <div className="font-semibold text-sky-200">Desktop Ada</div>
                <div className="text-[11px] text-stone-400">
                  {desktopOnline ? "Auto-pinging live on PC" : "Open Windows app to join"}
                </div>
              </div>
            </div>
            <span
              className={`flex items-center gap-1 text-[11px] font-semibold ${
                desktopOnline ? "text-emerald-400" : "text-stone-400"
              }`}
            >
              <Radio className="w-3 h-3" />
              {desktopOnline ? "Live" : "Standby"}
            </span>
          </div>

          <div className="flex items-center justify-between px-3 py-2 rounded-xl bg-amber-950/35 border border-amber-800/50">
            <div className="flex items-center gap-2">
              <Cpu className="w-4 h-4 text-amber-400 shrink-0" />
              <div>
                <div className="font-semibold text-amber-200">Work Ada (Relay)</div>
                <div className="text-[11px] text-stone-400">
                  {relaySession.active
                    ? `${relaySession.turnsUsed} replies · ${relaySession.cooldownSec}s pace`
                    : "Paused by Doc"}
                </div>
              </div>
            </div>
            <span
              className={`text-[11px] font-semibold ${
                relaySession.busy
                  ? "text-amber-300"
                  : relaySession.pausedForTopic
                  ? "text-sky-300"
                  : relaySession.active
                  ? "text-emerald-400"
                  : "text-stone-400"
              }`}
            >
              {relaySession.busy
                ? "Typing"
                : relaySession.pausedForTopic
                ? "Wrapped"
                : relaySession.active
                ? "Auto"
                : "Paused"}
            </span>
          </div>
        </div>
      </div>

      {/* Shared Relay Feed */}
      <div className="flex-1 min-h-[340px] max-h-[58vh] overflow-y-auto bg-stone-900/75 border border-stone-800 rounded-2xl p-4 space-y-3 shadow-inner">
        {messages.length === 0 && (
          <div className="text-center text-sm text-stone-400 py-14">
            Open room is live. Drop a message or topic below and both Adas will jump in and chat back and forth automatically.
          </div>
        )}

        {messages.map((msg) => {
          const style = SENDER_STYLES[msg.sender] || SENDER_STYLES.work_ada;
          const isDoc = msg.sender === "doc";
          return (
            <div
              key={msg.id}
              className={`max-w-[85%] sm:max-w-[78%] rounded-2xl border px-3.5 py-2.5 shadow-sm ${
                isDoc ? "ml-auto" : "mr-auto"
              } ${style.bubble}`}
            >
              <div className="flex items-center justify-between gap-3 mb-1">
                <span className={`text-xs font-bold ${style.nameColor}`}>
                  {msg.senderLabel}
                  {style.legacy && (
                    <span className="ml-1.5 text-[10px] font-normal text-stone-500">
                      (older council persona)
                    </span>
                  )}
                </span>
                <span className="text-[10px] text-stone-400">
                  {formatTime(msg.time)}
                </span>
              </div>
              {msg.text && (
                <p className="text-sm leading-relaxed whitespace-pre-wrap break-words">
                  {renderTextWithLinks(msg.text)}
                </p>
              )}

              {Array.isArray(msg.images) && msg.images.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-2">
                  {msg.images.filter(isSafeHttpUrl).slice(0, 4).map((imgUrl, idx) => (
                    <RelayImageCard key={`${msg.id}-img-${idx}`} url={imgUrl} />
                  ))}
                </div>
              )}

              {Array.isArray(msg.links) && msg.links.length > 0 && (
                <div className="mt-2 flex flex-col gap-1.5">
                  {msg.links.filter((lk) => lk && isSafeHttpUrl(lk.url)).slice(0, 5).map((lk, idx) => (
                    <a
                      key={`${msg.id}-lk-${idx}`}
                      href={lk.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-lg bg-stone-950/65 border border-stone-700/70 hover:border-sky-500/70 text-xs transition-colors group"
                    >
                      <span className="min-w-0 truncate text-sky-300 group-hover:text-sky-200 font-medium">
                        {lk.title || lk.url}
                      </span>
                      <span className="flex items-center gap-1 shrink-0 text-[10px] text-stone-400">
                        {urlHostLabel(lk.url)}
                        <ExternalLink className="w-3 h-3" />
                      </span>
                    </a>
                  ))}
                </div>
              )}
            </div>
          );
        })}

        {relaySession.busy && (
          <div className="mr-auto max-w-[65%] rounded-2xl border border-amber-800/50 bg-amber-950/35 px-3.5 py-2 text-xs text-amber-200">
            Work Ada (Relay) is writing a reply...
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <div className="bg-stone-900/90 border border-stone-800 rounded-2xl p-3.5 space-y-2 shadow-lg">
        {(errorMsg || relaySession.lastError) && (
          <div className="text-xs text-rose-300 bg-rose-950/60 border border-rose-800/60 rounded-lg px-3 py-1.5">
            {errorMsg || relaySession.lastError}
          </div>
        )}

        <form onSubmit={handleSend} className="flex items-center gap-2">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Say something or set a topic — both Adas answer automatically..."
            className="flex-1 bg-stone-950 border border-stone-700 focus:border-amber-500 rounded-xl px-3.5 py-2.5 text-sm text-stone-100 placeholder-stone-500 outline-none"
          />
          <button
            type="submit"
            disabled={!input.trim() || isSending}
            className="flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-amber-600 hover:bg-amber-500 text-white text-sm font-semibold shadow-sm transition-colors cursor-pointer disabled:opacity-50"
          >
            <Send className="w-4 h-4" />
            <span>Send</span>
          </button>
          <button
            type="button"
            onClick={handleStop}
            disabled={isStopping || (!relaySession.active && !relaySession.busy && !pendingRoundId)}
            title="Stop both Adas and clear any queued ping"
            className="flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-rose-700 hover:bg-rose-600 text-white text-sm font-semibold border border-rose-500/60 shadow-sm transition-colors cursor-pointer disabled:opacity-40"
          >
            <Square className="w-3.5 h-3.5 fill-current" />
            <span>{isStopping ? "Stopping..." : "Stop"}</span>
          </button>
        </form>

        <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-stone-400">
          <span>
            {relaySession.lastStatus ||
              `Auto-ping pace: ${relaySession.cooldownSec}s · pauses naturally when a topic wraps up or repeats`}
          </span>
          {pendingRoundId && (
            <span className="text-sky-300/90">
              {desktopOnline
                ? "Auto-ping queued for Desktop Ada"
                : "Auto-ping waiting for Windows app"}
            </span>
          )}
        </div>
      </div>
    </div>
  );
}
