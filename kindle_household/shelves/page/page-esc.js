// Text from a book, an account or a person, as it can stand in the page.
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

if (typeof module !== 'undefined') module.exports = { esc };
