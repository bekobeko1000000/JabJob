/** Job descriptions are stored as HTML by Odoo; the app shows and edits them as plain text with line breaks. */
export const htmlToText = (html?: string | null) => {
  if (!html) return '';
  const marked = html.replace(/<li[^>]*>/gi, '- ').replace(/<br\s*\/?>\s*|<\/(p|div|li|h\d)>\s*/gi, '\n');
  const text = new DOMParser().parseFromString(marked, 'text/html').body.textContent || '';
  return text.replace(/[ \t]+/g, ' ').replace(/ ?\n ?/g, '\n').replace(/\n{3,}/g, '\n\n').trim();
};
export const textToHtml = (text: string) => {
  const safe = text.trim().replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  return safe ? `<p>${safe.replace(/\n/g, '<br/>')}</p>` : '';
};

/** Copy to the clipboard; false when the browser refuses. */
export function copyText(text: string): Promise<boolean> {
  return Promise.resolve().then(() => navigator.clipboard.writeText(text)).then(() => true, () => false);
}
