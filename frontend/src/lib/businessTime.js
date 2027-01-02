/**
 * The app runs on the business's clock, not on the phone's.
 *
 * An appointment is stored as an instant and was shown in the zone of the
 * device: a phone still on London time showed the 15:00 appointment at 14:00,
 * and one on New York time called Saturday "Friday, nothing planned". Around
 * 80 files format dates and 58 do calendar arithmetic with getHours() and
 * setDate(); giving only the formatters a zone would have put a 15:00 label on
 * a 14:00 row. So `Date` itself works in the business zone when the device is
 * in another one.
 *
 * On a device whose clock agrees with Vienna (Austria, Germany, Switzerland)
 * nothing is changed. AT and DE share one zone, so it is a constant.
 */
export const BUSINESS_TZ = 'Europe/Vienna';

const HOUR = 3600e3;

/** Offset of `tz` at an instant, in ms. Zones change on the hour: cached by it. */
export function zoneOffset(tz, NativeDate = Date) {
  const f = new Intl.DateTimeFormat('en-US', {
    timeZone: tz, hourCycle: 'h23', year: 'numeric', month: 'numeric', day: 'numeric', hour: 'numeric', minute: 'numeric',
  });
  const known = new Map();
  return (ms) => {
    const at = Math.floor(ms / HOUR);
    if (known.has(at)) return known.get(at);
    const p = {};
    f.formatToParts(at * HOUR).forEach((x) => { p[x.type] = Number(x.value); });
    const off = NativeDate.UTC(p.year, p.month - 1, p.day, p.hour, p.minute) - at * HOUR;
    if (known.size > 5000) known.clear();
    known.set(at, off);
    return off;
  };
}

/** Does this device's clock show something else than `tz` in the years around now? */
export function deviceDiffers(tz = BUSINESS_TZ, now = Date.now()) {
  const off = zoneOffset(tz);
  for (let i = -24; i <= 24; i += 1) {
    const d = new Date(now + i * 30 * 24 * HOUR);
    if (-d.getTimezoneOffset() * 60e3 !== off(d.getTime())) return true;
  }
  return false;
}

// "2027-01-02T15:00" has no zone and means the clock on the wall.
const WALL = /^(\d{4})-(\d\d)-(\d\d)[T ](\d\d):(\d\d)(?::(\d\d)(?:\.(\d{1,3})\d*)?)?$/;
const HAS_ZONE = /(Z|[+-]\d\d:?\d\d|GMT|UTC)\s*(\([^)]*\))?$/i;
const ISO_DAY = /^\d{4}(-\d\d(-\d\d)?)?$/;

/** `target` is the global object; tests hand in one of their own. */
export function installZone(target, tz = BUSINESS_TZ) {
  const Native = target.Date;
  const proto = Native.prototype;
  const off = zoneOffset(tz, Native);
  const own = {};
  for (const k of Object.getOwnPropertyNames(proto)) if (typeof proto[k] === 'function') own[k] = proto[k];

  const wallOf = (d) => { const ms = own.getTime.call(d); return new Native(ms + off(ms)); };
  /* Wall clock to instant. In the hour that does not exist, and the one that
     exists twice, the offset before the change counts, as in JavaScript. */
  const instant = (wall) => {
    if (Number.isNaN(wall)) return NaN;
    const first = off(wall - 24 * HOUR);
    if (off(wall - first) === first) return wall - first;
    const second = off(wall + 24 * HOUR);
    return off(wall - second) === second ? wall - second : wall - first;
  };
  const parse = (s) => {
    const m = WALL.exec(s.trim());
    if (m) {
      return instant(Native.UTC(+m[1], m[2] - 1, +m[3], +m[4], +m[5], +(m[6] || 0), +(m[7] || '0').padEnd(3, '0')));
    }
    const ms = Native.parse(s);
    if (Number.isNaN(ms) || HAS_ZONE.test(s) || ISO_DAY.test(s.trim())) return ms;
    return instant(ms - own.getTimezoneOffset.call(new Native(ms)) * 60e3);
  };

  for (const part of ['FullYear', 'Month', 'Date', 'Day', 'Hours', 'Minutes', 'Seconds', 'Milliseconds']) {
    proto[`get${part}`] = function get() { return own[`getUTC${part}`].call(wallOf(this)); };
    if (part === 'Day') continue;
    proto[`set${part}`] = function set(...a) {
      const w = part === 'FullYear' && Number.isNaN(own.getTime.call(this)) ? new Native(0) : wallOf(this);
      own[`setUTC${part}`].apply(w, a);
      return own.setTime.call(this, instant(own.getTime.call(w)));
    };
  }
  proto.getTimezoneOffset = function getTimezoneOffset() { return -off(own.getTime.call(this)) / 60e3; };
  for (const k of ['toLocaleString', 'toLocaleDateString', 'toLocaleTimeString']) {
    proto[k] = function local(loc, opts) { return own[k].call(this, loc, { timeZone: tz, ...opts }); };
  }
  const two = (n) => String(n).padStart(2, '0');
  const zoneName = (d) => { const o = off(own.getTime.call(d)) / 60e3; return `GMT${o < 0 ? '-' : '+'}${two(Math.floor(Math.abs(o) / 60))}${two(Math.abs(o) % 60)}`; };
  proto.toDateString = function toDateString() { return own.toUTCString.call(wallOf(this)).replace(/^(\w+), (\d+) (\w+) (\d+).*$/, '$1 $3 $2 $4'); };
  proto.toTimeString = function toTimeString() { return `${own.toISOString.call(wallOf(this)).slice(11, 19)} ${zoneName(this)}`; };
  proto.toString = function toString() {
    return Number.isNaN(own.getTime.call(this)) ? 'Invalid Date' : `${this.toDateString()} ${this.toTimeString()}`;
  };

  const ms = (a) => {
    if (a.length === 0) return Native.now();
    if (a.length > 1) {
      const y = Number(a[0]);
      return instant(Native.UTC(y, ...a.slice(1)));
    }
    return typeof a[0] === 'string' ? parse(a[0]) : a[0];
  };
  const Zoned = new Proxy(Native, {
    construct: (T, a, self) => Reflect.construct(T, [ms(a)], self === Zoned ? T : self),
    apply: () => new Zoned().toString(),
    get: (T, k) => (k === 'parse' ? (s) => parse(String(s)) : T[k]),
  });
  proto.constructor = Zoned;
  target.Date = Zoned;

  const Fmt = target.Intl.DateTimeFormat;
  const zoned = (loc, opts) => new Fmt(loc, { timeZone: tz, ...opts });
  target.Intl.DateTimeFormat = new Proxy(Fmt, {
    construct: (T, a) => zoned(...a), apply: (T, self, a) => zoned(...a),
  });
}

if (typeof window !== 'undefined' && deviceDiffers()) installZone(window);
