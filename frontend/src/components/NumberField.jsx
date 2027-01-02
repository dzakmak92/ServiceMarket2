import React, { useEffect, useState } from 'react';
import { parseDecimal } from '../utils/number';
import { moneyLocale } from '../utils/money';

/**
 * A money/quantity field that accepts the number the pro actually types.
 *
 * `<input type="number">` looks like the right tool and is not. Chromium
 * refuses the comma keystroke and hands back the digits either side of it, so
 * a German tradesperson typing "2,5" produced **25** — ten times the quantity,
 * with `validity.badInput` false, no error, and the wrong figure saved through
 * to the customer's invoice. "0,5" became "05". There is no browser
 * configuration in which the comma parses.
 *
 * So: a text input with `inputMode="decimal"`, which still raises the numeric
 * keypad on a phone, and `parseDecimal` doing the reading.
 *
 * The raw text is kept in state while the field has focus, because a
 * half-typed "12," must not be normalised out from under the cursor. It is
 * reconciled with the value on blur.
 *
 * @param value   number | null
 * @param onChange (number | null) => void — null means the field is empty or
 *                 unreadable, which the caller must distinguish from 0.
 * @param money   show "14.501,60" instead of "14501,6" (euro amounts)
 * @param min/max  clamped on blur, and announced to assistive tech.
 */
/* Shown in the reader's convention, accepted in either. The display was
   hardcoded to a comma, so an English or Spanish interface put "37,5" in the
   field directly under a price reading "€2,114" — two different meanings for
   the same mark, three centimetres apart. `parseDecimal` still reads both,
   which is the half that matters for typing.

   Outside the component so it is stable across renders and can sit in an
   effect's dependency list without re-running it on every keystroke. */
function show(v, money) {
  if (v == null) return '';
  if (money && Number.isFinite(Number(v))) {
    // de-AT groups a plain number with a space; amounts read 14.501,60.
    const loc = moneyLocale() === 'de-AT' ? 'de-DE' : moneyLocale();
    return Number(v).toLocaleString(loc, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }
  return moneyLocale().startsWith('en') ? String(v) : String(v).replace('.', ',');
}

export default function NumberField({
  value, onChange, min, max, className = '', onBlur, money = false, ...rest
}) {
  const [text, setText] = useState(() => show(value, money));
  const [focused, setFocused] = useState(false);

  /* Follow the value when it changes from outside — a recalculation, a
     template being applied — but never while the pro is mid-word. */
  useEffect(() => {
    if (focused) return;
    setText(show(value, money));
  }, [value, focused, money]);

  const commit = (raw) => {
    const n = parseDecimal(raw);
    if (n == null) { onChange(raw.trim() === '' ? null : null); return; }
    let out = n;
    if (min != null && out < Number(min)) out = Number(min);
    if (max != null && out > Number(max)) out = Number(max);
    onChange(out);
    return out;
  };

  return (
    <input
      type="text"
      inputMode="decimal"
      autoComplete="off"
      value={text}
      onFocus={() => setFocused(true)}
      onChange={(e) => { setText(e.target.value); commit(e.target.value); }}
      onBlur={(e) => {
        setFocused(false);
        const out = commit(e.target.value);
        /* Show what was understood. If "1.234,50" was read as 1234.5, the
           field says so rather than leaving the pro to wonder. */
        setText(show(out, money));
        onBlur?.(e);
      }}
      aria-valuemin={min}
      aria-valuemax={max}
      className={className}
      {...rest}
    />
  );
}
