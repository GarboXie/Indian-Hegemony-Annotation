(function () {
  'use strict';
  document.addEventListener('DOMContentLoaded',function () {
    document.querySelectorAll('[data-hegemony-impact-input]').forEach(area => {
      const prefix = area.name.replace(/_[^_]+_impact$/, '');
      const group = area.name.replace(/_impact$/, '_hegemony');
      const whole = document.getElementById(prefix+'_unintelligible');
      const radios = document.querySelectorAll(`[name="${group}"]`);
      function required() {
        const excluded = whole && whole.checked;
        const selected = [...radios].find(r => r.checked);
        area.required = !excluded && !!selected && selected.value === 'yes';
        radios.forEach(r => {r.required = !excluded && !selected;});
      }
      radios.forEach(r => r.addEventListener('change',required));
      if (whole) whole.addEventListener('change',required);
      area.addEventListener('input',required);
      required();
    });
  });
})();
