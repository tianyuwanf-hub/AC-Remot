/* Pure validation shared by editing, preview, local execution and the sync bridge.
 * Inputs are schema-validated Beijing civil dates, ISO days 1 (Mon) ... 7 (Sun).
 * A paired plan reserves both endpoint minutes. A standalone action reserves
 * exactly one minute, including when it lands inside somebody else's window.
 */
const R6Conflicts = (() => {
  'use strict';
  const ALL_DAYS = 127;
  const minute = hhmm => Number(hhmm.slice(0,2)) * 60 + Number(hhmm.slice(3));
  const singleDay = d => 1 << (d - 1);
  const dayMask = p => p.repeat === 'once'
    ? singleDay(new Date(p.date+'T00:00:00Z').getUTCDay() || 7)
    : p.repeat === 'daily' ? ALL_DAYS
    : p.weekdays.reduce((mask,d) => mask | singleDay(d),0);

  function segments(p) {
    if (!p.enabled) return [];
    const first = minute(p.onTime || p.offTime);
    const last = minute(p.offTime || p.onTime);
    const mask = dayMask(p), date = p.repeat === 'once' ? p.date : null;
    if (last >= first) return [{ mask,date,lo:first,hi:last }];
    const nextDate = date && new Date(Date.parse(date+'T00:00:00Z') + 86400000)
      .toISOString().slice(0,10);
    return [
      { mask,date,lo:first,hi:1439 },
      { mask:((mask << 1) & ALL_DAYS) | (mask >> 6),date:nextDate,lo:0,hi:last }
    ];
  }

  function intersection(a,b) {
    const mask = a.mask & b.mask;
    if (!mask || (a.date && b.date && a.date !== b.date)) return null;
    const lo = Math.max(a.lo,b.lo), hi = Math.min(a.hi,b.hi);
    return lo <= hi ? {mask,date:a.date || b.date,lo,hi} : null;
  }

  function plans(list) {
    const windows = list.map(segments), issues = [];
    for (let i = 0; i < list.length; i++) {
      for (let j = i+1; j < list.length; j++) {
        const overlaps = [];
        for (const a of windows[i]) for (const b of windows[j]) {
          const hit = intersection(a,b);
          if (hit) overlaps.push(hit);
        }
        if (overlaps.length) issues.push({i,j,overlaps});
      }
    }
    return issues;
  }

  // Use tenths for comparisons so e.g. 21.8 and 22.8 give exactly 1.0.
  const tenths = t => Math.round(t * 10);
  const hysteresis = 5, minGap = 2 * hysteresis;
  // No target is supplied by the interval-only oracle. OFF and other
  // non-thermal operations have no setpoint, but their triggers still count.
  function thermal(r) {
    return r.target && r.target.power && ['heat','cool'].includes(r.target.mode)
      ? r.target.mode : null;
  }
  function invalidRule(r) {
    const mode=thermal(r);
    if (!mode) return null;
    if ((mode==='heat') !== (r.condition==='below')) return 'direction';
    const aim=tenths(r.target.tempC), threshold=tenths(r.threshold);
    return (mode==='heat' ? aim<threshold : aim>threshold) ? 'setpoint' : null;
  }
  function rules(list) {
    const issues=[];
    // Aggregate all defects for each pair. A legacy 22 / 23 → 26 / 26
    // must explain both early cooling and the impossible cooling setpoint.
    for (let i=0;i<list.length;i++) {
      const a=list[i];
      if (!a.enabled) continue;
      for (let j=i+1;j<list.length;j++) {
        const b=list[j];
        if (!b.enabled) continue;
        if (a.condition===b.condition) {
          issues.push({i,j,reason:'same'});
          continue;
        }
        const [lo,hi]=a.condition==='below'?[i,j]:[j,i];
        const low=list[lo],high=list[hi],L=tenths(low.threshold),H=tenths(high.threshold);
        const gap=H-L;
        if (gap<minGap) {
          issues.push({i,j,reason:gap<0?'overlap':'gap',gap});
          continue;
        }
        const heat=thermal(low)==='heat',cool=thermal(high)==='cool';
        const sh=heat?tenths(low.target.tempC):null, sc=cool?tenths(high.target.tempC):null;
        const faults=[];
        if (heat && sh>H-hysteresis) faults.push('heatGuard');
        if (cool && sc<L+hysteresis) faults.push('coolGuard');
        if (heat && cool && sh>sc) faults.push('inverted');
        if (faults.length) issues.push({i,j,lo,hi,reason:faults[0],faults});
      }
    }
    for (let i=0;i<list.length;i++) {
      if (!list[i].enabled) continue;
      const reason=invalidRule(list[i]);
      if (reason && !issues.some(h=>h.i===i||h.j===i)) issues.push({i,j:i,reason});
    }
    return issues;
  }

  // Callers must still validate the whole active rule set. A latch extends
  // the hold band only: it is not permission to command a reversed target.
  function canDrive(r,value) {
    if (!r.enabled || !Number.isFinite(value) || invalidRule(r)) return false;
    const mode=thermal(r);
    if (!mode) return true;
    const distance=tenths(r.target.tempC)-tenths(value);
    return mode==='heat'?distance>=1:distance<=-1;
  }

  function matches(rule,value,latched) {
    const delta = rule.id === latched ? hysteresis : 0;
    const v = tenths(value), t = tenths(rule.threshold);
    return rule.enabled && (rule.condition === 'below' ? v < t+delta : v > t-delta);
  }

  const blocked = issues => new Set(issues.flatMap(hit => [hit.i,hit.j]));
  return Object.freeze({segments,plans,rules,matches,blocked,invalidRule,canDrive});
})();
if (typeof module !== 'undefined' && module.exports) module.exports = R6Conflicts;
