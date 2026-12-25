const assert = require('node:assert/strict');
const {normalize, fromUtf16} = require('../annotation_app/static/quality_spans.js');
const text = '好😀 bad bad\nمرحبا';
assert.deepEqual(fromUtf16(text, 4, 7), {start:3, end:6, text:'bad'});
assert.deepEqual(fromUtf16(text, 1, 3), {start:1, end:2, text:'😀'});
assert.deepEqual(normalize(text, [
  {start:7, end:10, text:'bad'}, {start:3, end:6, text:'bad'},
  {start:4, end:7, text:'ad '}, {start:3, end:6, text:'bad'}
]), [{start:3, end:10, text:'bad bad'}]);
assert.throws(() => normalize('new answer', [{start:0,end:3,text:'old'}]));
assert.throws(() => normalize(text, [{start:-1,end:3,text:'bad'}]));
assert.deepEqual(normalize(text, []), []);
console.log('Unicode selection offsets, repeated text, overlap merging and stale-span rejection passed.');

// A minimal DOM drives the real UI handlers without external packages or APIs.
const fs = require('node:fs');
const vm = require('node:vm');
class Element extends EventTarget {
  constructor() {
    super(); this.children = []; this.dataset = {}; this.hidden = false;
    const classes = new Set();
    this.classList = {add: s => classes.add(s), remove: s => classes.delete(s), contains: s => classes.has(s)};
  }
  set textContent(s) { this.children = [String(s)]; }
  get textContent() { return this.children.map(c => typeof c === 'string' ? c : c.textContent).join(''); }
  appendChild(child) { if (child.fragment) this.children.push(...child.children); else this.children.push(child); return child; }
  append(...children) { children.forEach(c => this.appendChild(c)); }
  replaceChildren(...children) { this.children = []; this.append(...children); }
  setAttribute() {}
  contains(node) { return node === this || this.children.some(c => c === node || (c.contains && c.contains(node))); }
}
const editor = new Element();
const source = new Element(); source.id = 'gemini_llm_output_base'; source.value = 'a😀 bad bad z';
const preview = new Element();
const controls = {};
for (const name of ['span-field','span-toggle','span-mark','span-list','span-status','whole-output']) controls[name] = new Element();
controls['span-field'].value = '[]';
controls['whole-output'].checked = false;
editor.dataset.qualityEditor = source.id;
editor.querySelector = selector => controls[selector.slice(6,-1)];
const doc = new EventTarget();
doc.getElementById = id => id === source.id ? source : preview;
doc.querySelectorAll = selector => selector === '[data-quality-editor]' ? [editor] : [];
doc.createDocumentFragment = () => Object.assign(new Element(), {fragment:true});
doc.createTextNode = text => {const el = new Element(); el.textContent = text; return el;};
doc.createElement = () => new Element();
let selection = {rangeCount:0, isCollapsed:true};
const win = {getSelection: () => selection, renderMarkdownElement: (el, text) => {el.textContent = text;}};
vm.runInNewContext(fs.readFileSync(require.resolve('../annotation_app/static/quality_spans.js'), 'utf8'), {
  document:doc, window:win, Event, console
});
doc.dispatchEvent(new Event('DOMContentLoaded'));
const click = el => el.dispatchEvent(new Event('click'));
click(controls['span-toggle']);
assert.equal(preview.textContent, source.value);
const start = source.value.lastIndexOf('bad');
selection = {
  rangeCount:1, isCollapsed:false,
  getRangeAt: () => ({startContainer:preview.children[0], endContainer:preview.children[0], startOffset:start,
    toString: () => 'bad',
    cloneRange: () => ({selectNodeContents() {}, setEnd() {}, toString: () => source.value.slice(0,start)})}),
  removeAllRanges() {selection = {rangeCount:0, isCollapsed:true};}
};
doc.dispatchEvent(new Event('selectionchange'));
assert.equal(controls['span-mark'].hidden, false);
click(controls['span-mark']);
assert.deepEqual(JSON.parse(controls['span-field'].value), [{start:7,end:10,text:'bad'}]);
assert.equal(preview.children.find(c => c.className === 'unintelligible-span').textContent, 'bad');
assert.equal(preview.textContent, source.value);
assert.equal(controls['span-list'].children.length, 1);
assert.match(controls['span-status'].textContent, /3 of 12 characters/);
source.dispatchEvent(new Event('quality:render'));
assert.equal(JSON.parse(controls['span-field'].value).length, 1);
controls['whole-output'].checked = true;
controls['whole-output'].dispatchEvent(new Event('change'));
assert.match(controls['span-status'].textContent, /Whole output/);
assert.equal(JSON.parse(controls['span-field'].value).length, 1);
click(controls['span-list'].children[0].children[1]);
assert.equal(controls['span-field'].value, '[]');
source.value = 'New answer';
source.dispatchEvent(new Event('quality:generated'));
assert.equal(controls['span-field'].value, '[]');
assert.equal(preview.textContent, 'New answer');
assert.equal(controls['span-toggle'].textContent, 'Mark passages');
console.log('Selection, safe highlighting, coverage, removal, whole flag and regeneration UI handlers passed.');
