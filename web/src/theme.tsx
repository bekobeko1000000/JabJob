import { nativeHaptic } from './native';
import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';

// Light, dark, or follow the phone. Saved on this device.
export type ThemeChoice = 'auto' | 'light' | 'dark';
const KEY = 'jj-theme';

interface ThemeState {
  choice: ThemeChoice;
  dark: boolean;
  setChoice: (c: ThemeChoice) => void;
}

const Ctx = createContext<ThemeState>({ choice: 'auto', dark: false, setChoice: () => {} });
const media = () => window.matchMedia?.('(prefers-color-scheme: dark)');

function resolve(choice: ThemeChoice) {
  return choice === 'dark' || (choice === 'auto' && !!media()?.matches);
}

/** Set the theme before React draws, so the first paint has the right colours. */
export function applySavedTheme() {
  const choice = (localStorage.getItem(KEY) as ThemeChoice) || 'auto';
  document.documentElement.dataset.theme = resolve(choice) ? 'dark' : 'light';
}

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [choice, setChoiceState] = useState<ThemeChoice>(() => (localStorage.getItem(KEY) as ThemeChoice) || 'auto');
  const [dark, setDark] = useState(() => resolve(choice));
  useEffect(() => {
    const update = () => {
      const d = resolve(choice);
      setDark(d);
      document.documentElement.dataset.theme = d ? 'dark' : 'light';
      document.querySelector('meta[name="theme-color"]')?.setAttribute('content', d ? '#11100e' : '#f3eee4');
    };
    update();
    const m = media();
    m?.addEventListener?.('change', update);
    return () => m?.removeEventListener?.('change', update);
  }, [choice]);
  const setChoice = (c: ThemeChoice) => {
    localStorage.setItem(KEY, c);
    setChoiceState(c);
  };
  return <Ctx.Provider value={{ choice, dark, setChoice }}>{children}</Ctx.Provider>;
}

export const useTheme = () => useContext(Ctx);

/** A short buzz: the haptic engine inside the app, vibration on Android browsers. Silent elsewhere. */
export function haptic(ms = 10) {
  try {
    nativeHaptic(ms);
  } catch {
    /* not supported */
  }
}
