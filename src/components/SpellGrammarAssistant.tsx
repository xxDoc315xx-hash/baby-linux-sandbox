import React, { useCallback, useEffect, useRef, useState } from "react";
import { SpellCheck2, Check, Undo2, X, Loader2 } from "lucide-react";

type ProofreadIssue = {
  original: string;
  suggestion: string;
  type: "spelling" | "grammar" | "punctuation";
};

type ProofreadResult = {
  original: string;
  corrected: string;
  changed: boolean;
  summary: string;
  issues: ProofreadIssue[];
};

const SKIP_INPUT_TYPES = new Set([
  "password",
  "email",
  "url",
  "number",
  "date",
  "datetime-local",
  "month",
  "week",
  "time",
  "range",
  "color",
  "checkbox",
  "radio",
  "file",
  "hidden",
  "submit",
  "button",
  "reset",
  "image",
]);

function isEditableProofreadTarget(el: EventTarget | null): el is HTMLInputElement | HTMLTextAreaElement {
  if (!(el instanceof HTMLElement)) return false;
  if (el.dataset.noSpellcheck === "true") return false;
  if (el.getAttribute("spellcheck") === "false") return false;
  if (el instanceof HTMLTextAreaElement) {
    return !el.disabled && !el.readOnly;
  }
  if (el instanceof HTMLInputElement) {
    const inputType = (el.type || "text").toLowerCase();
    if (SKIP_INPUT_TYPES.has(inputType)) return false;
    return !el.disabled && !el.readOnly;
  }
  return false;
}

function enableNativeSpellCheck(el: HTMLInputElement | HTMLTextAreaElement) {
  if (!el.hasAttribute("spellcheck")) {
    el.setAttribute("spellcheck", "true");
  }
  if (!el.hasAttribute("lang")) {
    el.setAttribute("lang", "en");
  }
}

function setReactControlValue(el: HTMLInputElement | HTMLTextAreaElement, nextValue: string) {
  const proto = el instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
  const descriptor = Object.getOwnPropertyDescriptor(proto, "value");
  if (descriptor?.set) {
    descriptor.set.call(el, nextValue);
  } else {
    el.value = nextValue;
  }
  el.dispatchEvent(new Event("input", { bubbles: true }));
  el.dispatchEvent(new Event("change", { bubbles: true }));
}

export default function SpellGrammarAssistant() {
  const activeRef = useRef<HTMLInputElement | HTMLTextAreaElement | null>(null);
  const [btnPos, setBtnPos] = useState<{ top: number; left: number; show: boolean }>({ top: 0, left: 0, show: false });
  const [popoverOpen, setPopoverOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ProofreadResult | null>(null);
  const [undoState, setUndoState] = useState<{ el: HTMLInputElement | HTMLTextAreaElement; text: string } | null>(null);

  const reposition = useCallback(() => {
    const el = activeRef.current;
    if (!el || !el.isConnected) {
      setBtnPos((prev) => (prev.show ? { ...prev, show: false } : prev));
      return;
    }
    const text = (el.value || "").trim();
    const canShow = text.length >= 2;
    if (!canShow && !popoverOpen) {
      setBtnPos((prev) => (prev.show ? { ...prev, show: false } : prev));
      return;
    }
    const rect = el.getBoundingClientRect();
    if (rect.width < 60 || rect.height < 20) {
      setBtnPos((prev) => (prev.show ? { ...prev, show: false } : prev));
      return;
    }
    const top = Math.max(8, rect.top - 28);
    const left = Math.max(8, Math.min(window.innerWidth - 78, rect.right - 68));
    setBtnPos({ top, left, show: true });
  }, [popoverOpen]);

  const runProofread = useCallback(async (target?: HTMLInputElement | HTMLTextAreaElement | null) => {
    const el = target || activeRef.current;
    if (!el) return;
    const text = (el.value || "").trim();
    if (text.length < 2) return;
    activeRef.current = el;
    setPopoverOpen(true);
    setLoading(true);
    setError(null);
    setResult(null);
    reposition();
    try {
      const resp = await fetch("/api/proofread", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });
      const data = await resp.json();
      if (!resp.ok || !data?.success) {
        throw new Error(data?.error || "Check failed");
      }
      setResult({
        original: data.original,
        corrected: data.corrected,
        changed: Boolean(data.changed),
        summary: data.summary || (data.changed ? "Suggested fix ready." : "Looks clean!"),
        issues: Array.isArray(data.issues) ? data.issues : [],
      });
    } catch (err: any) {
      setError(err?.message || "Could not check spelling/grammar right now.");
    } finally {
      setLoading(false);
    }
  }, [reposition]);

  const applyCorrection = useCallback(() => {
    const el = activeRef.current;
    if (!el || !result || !result.changed) return;
    setUndoState({ el, text: el.value });
    setReactControlValue(el, result.corrected);
    el.focus();
    setPopoverOpen(false);
    setResult(null);
  }, [result]);

  const handleUndo = useCallback(() => {
    if (!undoState || !undoState.el.isConnected) {
      setUndoState(null);
      return;
    }
    setReactControlValue(undoState.el, undoState.text);
    undoState.el.focus();
    setUndoState(null);
  }, [undoState]);

  useEffect(() => {
    // Enable native browser red-squiggly spellcheck on existing standard text inputs/textareas
    const nodes = document.querySelectorAll("input, textarea");
    nodes.forEach((node) => {
      if (isEditableProofreadTarget(node)) {
        enableNativeSpellCheck(node);
      }
    });

    const onFocusIn = (ev: FocusEvent) => {
      if (!isEditableProofreadTarget(ev.target)) return;
      enableNativeSpellCheck(ev.target);
      if (activeRef.current !== ev.target) {
        setPopoverOpen(false);
        setResult(null);
        setError(null);
        if (undoState && undoState.el !== ev.target) {
          setUndoState(null);
        }
      }
      activeRef.current = ev.target;
      requestAnimationFrame(reposition);
    };

    const onInput = (ev: Event) => {
      if (ev.target === activeRef.current) {
        reposition();
      }
    };

    const onKeyDown = (ev: KeyboardEvent) => {
      if (ev.key === "Escape" && popoverOpen) {
        setPopoverOpen(false);
        return;
      }
      if (ev.altKey && !ev.ctrlKey && !ev.metaKey && ev.key.toLowerCase() === "g") {
        const target = isEditableProofreadTarget(document.activeElement)
          ? document.activeElement
          : activeRef.current;
        if (target && (target.value || "").trim().length >= 2) {
          ev.preventDefault();
          void runProofread(target);
        }
      }
    };

    const onScrollOrResize = () => {
      if (activeRef.current) reposition();
    };

    document.addEventListener("focusin", onFocusIn, true);
    document.addEventListener("input", onInput, true);
    document.addEventListener("keydown", onKeyDown, true);
    window.addEventListener("scroll", onScrollOrResize, true);
    window.addEventListener("resize", onScrollOrResize);
    return () => {
      document.removeEventListener("focusin", onFocusIn, true);
      document.removeEventListener("input", onInput, true);
      document.removeEventListener("keydown", onKeyDown, true);
      window.removeEventListener("scroll", onScrollOrResize, true);
      window.removeEventListener("resize", onScrollOrResize);
    };
  }, [popoverOpen, reposition, runProofread, undoState]);

  if (!btnPos.show && !popoverOpen && !undoState) return null;

  const popoverTop = Math.max(12, btnPos.top - (loading ? 56 : 168));
  const popoverLeft = Math.max(12, Math.min(window.innerWidth - 332, btnPos.left - 250));

  return (
    <div data-proofread-ui="true" className="fixed inset-0 pointer-events-none z-50">
      {(btnPos.show || undoState) && (
        <div
          className="fixed flex items-center gap-1 pointer-events-auto"
          style={{ top: btnPos.top, left: Math.max(8, btnPos.left - (undoState ? 52 : 0)) }}
        >
          {undoState && (
            <button
              type="button"
              onMouseDown={(e) => e.preventDefault()}
              onClick={handleUndo}
              title="Undo last spelling/grammar fix"
              className="flex items-center gap-1 px-2 py-0.5 rounded-md bg-stone-900/95 border border-stone-700 text-stone-300 hover:text-white hover:border-amber-500/60 text-[11px] font-medium shadow-md cursor-pointer transition-colors"
            >
              <Undo2 className="w-3 h-3" />
              <span>Undo</span>
            </button>
          )}
          {btnPos.show && (
            <button
              type="button"
              onMouseDown={(e) => e.preventDefault()}
              onClick={() => void runProofread()}
              title="Check spelling & grammar (Alt+G)"
              className="flex items-center gap-1 px-2 py-0.5 rounded-md bg-stone-900/95 border border-amber-600/50 text-amber-300 hover:bg-amber-600 hover:text-white text-[11px] font-medium shadow-md cursor-pointer transition-colors"
            >
              <SpellCheck2 className="w-3 h-3" />
              <span>Check</span>
            </button>
          )}
        </div>
      )}

      {popoverOpen && (
        <div
          className="fixed w-[320px] max-w-[calc(100vw-24px)] rounded-xl bg-stone-900/98 border border-amber-600/50 shadow-2xl p-3 pointer-events-auto text-xs text-stone-200 backdrop-blur-md"
          style={{ top: popoverTop, left: popoverLeft }}
        >
          <div className="flex items-center justify-between gap-2 mb-2">
            <div className="flex items-center gap-1.5 font-semibold text-amber-300">
              <SpellCheck2 className="w-3.5 h-3.5" />
              <span>Spelling &amp; Grammar</span>
            </div>
            <button
              type="button"
              onMouseDown={(e) => e.preventDefault()}
              onClick={() => setPopoverOpen(false)}
              className="text-stone-400 hover:text-white cursor-pointer"
              aria-label="Close"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>

          {loading ? (
            <div className="flex items-center gap-2 text-stone-400 py-1">
              <Loader2 className="w-3.5 h-3.5 animate-spin text-amber-400" />
              <span>Checking text...</span>
            </div>
          ) : error ? (
            <p className="text-rose-300 text-[11px]">{error}</p>
          ) : result ? (
            <div className="space-y-2">
              <p className={result.changed ? "text-amber-200 text-[11px]" : "text-emerald-300 text-[11px]"}>
                {result.summary}
              </p>

              {result.changed && (
                <>
                  <div className="rounded-lg bg-stone-950/90 border border-stone-800 px-2.5 py-2 text-stone-100 leading-relaxed max-h-24 overflow-y-auto break-words">
                    {result.corrected}
                  </div>
                  {result.issues.length > 0 && (
                    <div className="flex flex-wrap gap-1 max-h-16 overflow-y-auto">
                      {result.issues.slice(0, 6).map((it, idx) => (
                        <span
                          key={`${it.original}-${idx}`}
                          className="text-[10px] px-1.5 py-0.5 rounded bg-stone-800/90 text-stone-300 border border-stone-700/70"
                        >
                          <span className="line-through text-rose-300/90">{it.original}</span>
                          {" → "}
                          <span className="text-emerald-300">{it.suggestion}</span>
                        </span>
                      ))}
                    </div>
                  )}
                  <div className="flex items-center justify-end gap-1.5 pt-1">
                    <button
                      type="button"
                      onMouseDown={(e) => e.preventDefault()}
                      onClick={() => setPopoverOpen(false)}
                      className="px-2.5 py-1 rounded-md text-stone-400 hover:text-white cursor-pointer"
                    >
                      Keep Mine
                    </button>
                    <button
                      type="button"
                      onMouseDown={(e) => e.preventDefault()}
                      onClick={applyCorrection}
                      className="flex items-center gap-1 px-2.5 py-1 rounded-md bg-amber-600 hover:bg-amber-500 text-white font-medium cursor-pointer"
                    >
                      <Check className="w-3 h-3" />
                      <span>Apply</span>
                    </button>
                  </div>
                </>
              )}
            </div>
          ) : null}
        </div>
      )}
    </div>
  );
}
