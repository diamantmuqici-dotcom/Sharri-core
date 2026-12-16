'use strict';

const DEFAULT_TZ = process.env.SHARRICORE_TZ || 'Europe/Belgrade';

function businessDate(now = new Date(), tz = DEFAULT_TZ) {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: tz, year: 'numeric', month: '2-digit', day: '2-digit'
  }).formatToParts(now);
  const get = type => parts.find(p => p.type === type).value;
  return `${get('year')}-${get('month')}-${get('day')}`;
}

function tzOffsetMs(date, tz) {
  const base = Math.floor(date.getTime() / 1000) * 1000;
  const dtf = new Intl.DateTimeFormat('en-US', {
    timeZone: tz, hourCycle: 'h23',
    year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit', second: '2-digit'
  });
  const p = {};
  for (const part of dtf.formatToParts(new Date(base))) p[part.type] = part.value;
  const asUtc = Date.UTC(+p.year, +p.month - 1, +p.day, +p.hour, +p.minute, +p.second);
  return asUtc - base;
}

function utcForLocal(localMs, tz) {
  let guess = localMs;
  for (let i = 0; i < 2; i++) guess = localMs - tzOffsetMs(new Date(guess), tz);
  return guess;
}

function businessDayRangeUtc(now = new Date(), tz = DEFAULT_TZ) {
  const day = businessDate(now, tz);
  const [y, m, d] = day.split('-').map(Number);
  const start = utcForLocal(Date.UTC(y, m - 1, d), tz);
  const end = utcForLocal(Date.UTC(y, m - 1, d + 1), tz);
  const fmt = ms => new Date(ms).toISOString().slice(0, 19).replace('T', ' ');
  return { start: fmt(start), end: fmt(end) };
}

module.exports = { DEFAULT_TZ, businessDate, businessDayRangeUtc };
