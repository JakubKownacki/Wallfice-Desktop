'use strict';

const panel = document.getElementById('paint-fields');
const inputs = [...panel.querySelectorAll('input')];
const csv = document.getElementById('csv');
const copy = document.getElementById('copy');
const command = document.getElementById('command');
const statusText = document.getElementById('copied');
const money = new Intl.NumberFormat('pl-PL', { style: 'currency', currency: 'PLN' });
let rows = [];

// Liczby całkowite w setnych jednostki. Każdą pozycję zaokrąglamy do grosza.
function hundredths(value) {
  const match = /^(\d{1,5})(?:[,.](\d{1,2}))?$/.exec(value.trim());
  if (!match) return null;
  return Number(match[1]) * 100 + Number((match[2] || '').padEnd(2, '0'));
}
function format(value, fixed = false) {
  const text = (value / 100).toFixed(2).replace('.', ',');
  return fixed ? text : text.replace(/,00$/, '').replace(/(,\d)0$/, '$1');
}
function calculate() {
  const values = inputs.map(input => {
    const value = hundredths(input.value);
    input.setAttribute('aria-invalid', String(value === null));
    return value;
  });
  const valid = !values.includes(null);
  document.getElementById('bad-input').hidden = valid;
  copy.disabled = csv.disabled = !valid;
  statusText.textContent = '';
  const [meters, rate, liters, price] = values;
  const labor = Math.round(meters * rate / 100);
  const paint = Math.round(liters * price / 100);
  document.getElementById('labor').textContent = valid ? money.format(labor / 100) : '—';
  document.getElementById('paint').textContent = valid ? money.format(paint / 100) : '—';
  panel.querySelector('output').value = valid ? money.format((labor + paint) / 100) : '—';
  if (!valid) {
    command.textContent = 'Sprawdź zaznaczone pola powyżej.';
    rows = [];
    return;
  }
  command.textContent = 'Kosztorys, malowanie ' + format(meters) + ' m² po ' + format(rate) +
    ' zł, farba ' + format(liters) + ' l po ' + format(price) + ' zł';
  rows = [
    ['Pozycja', 'Jednostka', 'Ilość', 'Cena brutto (zł)', 'Wartość brutto (zł)'],
    ['Malowanie', 'm²', format(meters), format(rate, true), format(labor, true)],
    ['Farba', 'l', format(liters), format(price, true), format(paint, true)],
    ['Razem', '', '', '', format(labor + paint, true)]
  ];
}

inputs.forEach(input => input.addEventListener('input', calculate));
document.getElementById('sample').addEventListener('click', () => {
  inputs.forEach(input => { input.value = input.defaultValue; });
  calculate();
});
csv.addEventListener('click', () => {
  if (!rows.length) return;
  const data = rows.map(row => row.join(';')).join('\r\n') + '\r\n';
  const file = new Blob(['\uFEFF', data], {type: 'text/csv;charset=utf-8'});
  const link = document.createElement('a');
  link.href = URL.createObjectURL(file);
  link.download = 'kosztorys-malowania.csv';
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(link.href), 30000);
});
copy.addEventListener('click', async () => {
  const text = command.textContent;
  try {
    await navigator.clipboard.writeText(text);
    if (text === command.textContent) statusText.textContent = 'Skopiowano. Wklej tekst w polu Ctrl + K w Wallfice.';
  } catch {
    const selection = window.getSelection();
    selection.selectAllChildren(command);
    statusText.textContent = 'Skopiuj zaznaczony tekst ręcznie.';
  }
});
panel.hidden = false;
calculate();
window.addEventListener('pageshow', calculate);
