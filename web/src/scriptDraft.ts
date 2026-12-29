// The words a candidate wrote for their Vesume, kept until it is published. iPhones close the app
// when camera access is changed in Settings, and phones drop pages in the background.
const KEY = 'jj-script';
const LIFE = 7 * 24 * 3600 * 1000;

export interface ScriptDraft {
  script: string;
  roleId: number | null;
  spoken: string;
  aiUsed: boolean;
}

export function saveScriptDraft(user: number | undefined, d: ScriptDraft) {
  try {
    if (d.script.trim()) localStorage.setItem(KEY, JSON.stringify({ ...d, user, at: Date.now() }));
    else localStorage.removeItem(KEY);
  } catch {
    /* storage full or off: only the draft is lost */
  }
}

/** Only for the person who wrote it: phones are shared. */
export function scriptDraft(user: number | undefined): ScriptDraft | null {
  try {
    const d = JSON.parse(localStorage.getItem(KEY) || 'null');
    return d && d.user === user && Date.now() - d.at < LIFE ? d : null;
  } catch {
    return null;
  }
}

export const clearScriptDraft = () => localStorage.removeItem(KEY);
