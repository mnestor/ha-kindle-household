const test = require('node:test');
const assert = require('node:assert/strict');
const css = require('node:fs').readFileSync(require('node:path').join(__dirname, '../kindle_household/shelves/page/tracker.css'), 'utf8');

const palette = block => Object.fromEntries([...block.matchAll(/--([\w-]+): (#[0-9A-F]{6})/gi)].map(m => [m[1], m[2]]));
const light = palette(css.slice(css.indexOf(':root {'), css.indexOf('@media')));
const dark = { ...light, ...palette(css.slice(css.indexOf(':root[data-theme="dark"]'), css.indexOf('* {'))) };
const lum = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255).map(v => v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4).reduce((a, v, i) => a + v * [.2126, .7152, .0722][i], 0);
const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + .05) / (y + .05); };

test('small text can be read in light and dark (WCAG AA, 4.5 to 1)', () => {
  for (const [name, p] of Object.entries({ light, dark })) {
    for (const [text, on] of [['muted', 'surface'], ['muted', 'ground'], ['muted', 'surface-2'], ['amber', 'amber-soft'], ['amber', 'surface'], ['accent', 'accent-soft'], ['accent-ink', 'borrow'], ['gap', 'surface']]) {
      assert.ok(ratio(p[text], p[on]) >= 4.5, `${name}: ${text} on ${on} is ${ratio(p[text], p[on]).toFixed(2)}`);
    }
  }
});
