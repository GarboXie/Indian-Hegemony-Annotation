/* Ranges use Unicode code points, not UTF-16 offsets or rendered Markdown. */
(function (root) {
  "use strict";
  function normalize(text, spans) {
    const chars = Array.from(text);
    const ranges = spans.map(s => {
      if (!Number.isInteger(s.start) || !Number.isInteger(s.end) ||
          s.start < 0 || s.start >= s.end || s.end > chars.length ||
          s.text !== chars.slice(s.start, s.end).join("")) {
        throw new Error("A marked span no longer matches its answer.");
      }
      return {start: s.start, end: s.end};
    }).sort((a, b) => a.start - b.start || a.end - b.end);
    const merged = [];
    ranges.forEach(s => {
      const last = merged[merged.length - 1];
      if (last && s.start <= last.end) last.end = Math.max(last.end, s.end);
      else merged.push({...s});
    });
    return merged.map(s => ({...s, text: chars.slice(s.start, s.end).join("")}));
  }
  function fromUtf16(text, start, end) {
    return {start: Array.from(text.slice(0, start)).length,
      end: Array.from(text.slice(0, end)).length, text: text.slice(start, end)};
  }
  function paint(element, text, spans) {
    const chars = Array.from(text);
    const fragment = document.createDocumentFragment();
    let last = 0;
    spans.forEach(s => {
      fragment.appendChild(document.createTextNode(chars.slice(last, s.start).join("")));
      const mark = document.createElement("mark");
      mark.className = "unintelligible-span";
      mark.title = "Marked unintelligible";
      mark.textContent = chars.slice(s.start, s.end).join("");
      fragment.appendChild(mark);
      last = s.end;
    });
    fragment.appendChild(document.createTextNode(chars.slice(last).join("")));
    element.replaceChildren(fragment);
    element.classList.add("quality-plain-text");
  }
  function init(editor) {
    const source = document.getElementById(editor.dataset.qualityEditor);
    const preview = document.getElementById(source.id + "_preview");
    const field = editor.querySelector("[data-span-field]");
    const toggle = editor.querySelector("[data-span-toggle]");
    const mark = editor.querySelector("[data-span-mark]");
    const list = editor.querySelector("[data-span-list]");
    const status = editor.querySelector("[data-span-status]");
    const whole = editor.querySelector("[data-whole-output]");
    let spans = normalize(source.value, JSON.parse(field.value || "[]"));
    let editing = false, selected = null;
    function render() {
      field.value = JSON.stringify(spans);
      selected = null;
      mark.hidden = true;
      if (editing || spans.length) paint(preview, source.value, spans);
      else {
        preview.classList.remove("quality-plain-text");
        window.renderMarkdownElement(preview, source.value);
      }
      toggle.textContent = editing ? "Finish marking" : "Mark passages";
      toggle.setAttribute("aria-pressed", String(editing));
      const total = Array.from(source.value).length;
      const count = spans.reduce((n, s) => n + s.end - s.start, 0);
      status.textContent = whole.checked ? "Whole output marked unintelligible." :
        (spans.length ? `${spans.length} marked passage(s); ${count} of ${total} characters (${(100 * count / total).toFixed(1)}%) marked unintelligible. Annotate the rest as usual.` : "No passages marked.");
      list.replaceChildren();
      spans.forEach((s, index) => {
        const item = document.createElement("li");
        const quote = document.createElement("span");
        quote.textContent = s.text.length > 90 ? s.text.slice(0, 90) + "…" : s.text;
        const remove = document.createElement("button");
        remove.type = "button";
        remove.className = "button is-small is-light ml-2";
        remove.textContent = "Remove mark";
        remove.setAttribute("aria-label", "Remove unintelligible passage " + (index + 1));
        remove.addEventListener("click", () => {spans.splice(index, 1); render();});
        item.append(quote, remove);
        list.appendChild(item);
      });
    }
    toggle.addEventListener("click", () => {editing = !editing; render();});
    function capture() {
      selected = null;
      mark.hidden = true;
      if (!editing || preview.classList.contains("is-loading")) return;
      const selection = window.getSelection();
      if (!selection || !selection.rangeCount || selection.isCollapsed) return;
      const range = selection.getRangeAt(0);
      if (!preview.contains(range.startContainer) || !preview.contains(range.endContainer)) return;
      const prefix = range.cloneRange();
      prefix.selectNodeContents(preview);
      prefix.setEnd(range.startContainer, range.startOffset);
      const start = prefix.toString().length;
      const end = start + range.toString().length;
      selected = fromUtf16(source.value, start, end);
      if (!selected.text.trim()) {selected = null; return;}
      mark.hidden = false;
    }
    document.addEventListener("selectionchange", capture);
    preview.addEventListener("mouseup", capture);
    preview.addEventListener("keyup", capture);
    mark.addEventListener("mousedown", e => e.preventDefault());
    mark.addEventListener("click", () => {
      if (!selected) return;
      spans = normalize(source.value, [...spans, selected]);
      window.getSelection().removeAllRanges();
      render();
    });
    whole.addEventListener("change", render);
    source.addEventListener("quality:generated", () => {spans = []; editing = false; render();});
    source.addEventListener("quality:render", render);
    source.dataset.qualityReady = "true";
    render();
  }
  const api = {normalize, fromUtf16};
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.QualitySpans = api;
  if (typeof document !== "undefined") document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll("[data-quality-editor]").forEach(init);
    document.querySelectorAll("[data-quality-display]").forEach(element => {
      const text = element.textContent;
      paint(element, text, normalize(text, JSON.parse(element.dataset.qualityDisplay)));
    });
  });
})(typeof window !== "undefined" ? window : globalThis);
