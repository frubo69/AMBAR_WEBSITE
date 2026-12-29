// Support staff only. The inner circle is already rendered by the caller.
const asAvatarStatus = (() => {
  const seal = 'M9.89 1.14C10.92 -0.37 13.08 -0.37 14.11 1.14Q15.14 2.35 16.67 1.98C18.4 1.35 20.15 2.63 20.09 4.46Q20.21 6.03 21.67 6.64C23.43 7.15 24.1 9.21 22.98 10.65Q22.15 12 22.98 13.35C24.1 14.79 23.43 16.85 21.67 17.36Q20.21 17.97 20.09 19.54C20.15 21.37 18.4 22.65 16.67 22.02Q15.14 21.65 14.11 22.86C13.08 24.37 10.92 24.37 9.89 22.86Q8.86 21.65 7.33 22.02C5.6 22.65 3.85 21.37 3.91 19.54Q3.79 17.97 2.33 17.36C0.57 16.85 -0.1 14.79 1.02 13.35Q1.85 12 1.02 10.65C-0.1 9.21 0.57 7.15 2.33 6.64Q3.79 6.03 3.91 4.46C3.85 2.63 5.6 1.35 7.33 1.98Q8.86 2.35 9.89 1.14Z'
  function state(p) {
    if (p?.banned === true || p?.is_banned === true) return 'banned'
    return p?.verified === true ? 'verified' : ''
  }
  function label(p) {
    const s = state(p)
    return s === 'banned' ? 'Клиент заблокирован' : s === 'verified' ? 'Клиент проверен' : ''
  }
  function wrap(circle, p) {
    const s = state(p)
    if (!s) return circle
    const blocked = s === 'banned'
    const bg = blocked ? '<circle cx="12" cy="12" r="11.75" fill="#F34651"/>' :
      '<path d="' + seal + '" fill="#1D96FA"/>'
    const ink = blocked ? 'M8 8L16 16M16 8L8 16' : 'M6.7 12.2L10.3 15.8L17.6 8.5'
    return '<span class="as-status-anchor">' + circle +
      '<svg class="as-status-seal" data-status="' + s + '" viewBox="-2 -2 28 28" role="img" aria-label="' + label(p) + '" focusable="false">' +
      '<g stroke="var(--as-status-rim,#181724)" stroke-width="4" paint-order="stroke fill" stroke-linejoin="round">' + bg + '</g>' +
      '<path d="' + ink + '" stroke="#fff" fill="none" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/></svg></span>'
  }
  return {state, label, wrap}
})()
