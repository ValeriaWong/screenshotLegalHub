import { useSyncExternalStore } from "react";
import type { User } from "../../api/client";

// Admin-only read-only preview of the external (public workbench) experience.
// Stored per tab session so a refresh keeps the preview, a new tab does not.
const KEY = "sl-preview-external";
let preview = false;
try {
  preview = sessionStorage.getItem(KEY) === "1";
} catch {
  preview = false;
}
const listeners = new Set<() => void>();

export function setPreviewExternal(value: boolean) {
  preview = value;
  try {
    if (value) sessionStorage.setItem(KEY, "1");
    else sessionStorage.removeItem(KEY);
  } catch {
    // sessionStorage unavailable; preview still applies to this page.
  }
  listeners.forEach((listener) => listener());
}

export function usePreviewExternal(): boolean {
  return useSyncExternalStore(
    (callback) => {
      listeners.add(callback);
      return () => listeners.delete(callback);
    },
    () => preview,
    () => false,
  );
}

export type Audience = "internal" | "external";

export function effectiveAudience(user: User | null, previewExternal: boolean): Audience {
  if (user?.role === "admin" && previewExternal) return "external";
  return user?.audience ?? "internal";
}
