import { useEffect } from "react";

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

function isSpellCheckTarget(el: EventTarget | null): el is HTMLInputElement | HTMLTextAreaElement {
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

function applyAlwaysOnSpellCheck(el: HTMLInputElement | HTMLTextAreaElement) {
  el.setAttribute("spellcheck", "true");
  el.spellcheck = true;
  if (!el.hasAttribute("lang")) {
    el.setAttribute("lang", "en");
  }
  if (!el.hasAttribute("autocorrect")) {
    el.setAttribute("autocorrect", "on");
  }
}

export default function SpellGrammarAssistant({ viewKey }: { viewKey?: string }) {
  useEffect(() => {
    const markAll = () => {
      document.querySelectorAll("input, textarea").forEach((node) => {
        if (isSpellCheckTarget(node)) {
          applyAlwaysOnSpellCheck(node);
        }
      });
    };

    markAll();
    const rafId = requestAnimationFrame(markAll);

    const onInteract = (ev: Event) => {
      if (isSpellCheckTarget(ev.target)) {
        applyAlwaysOnSpellCheck(ev.target);
      }
    };

    document.addEventListener("focusin", onInteract, true);
    document.addEventListener("mousedown", onInteract, true);
    return () => {
      cancelAnimationFrame(rafId);
      document.removeEventListener("focusin", onInteract, true);
      document.removeEventListener("mousedown", onInteract, true);
    };
  }, [viewKey]);

  return null;
}
