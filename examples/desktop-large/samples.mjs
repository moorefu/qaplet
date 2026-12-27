// SPDX-License-Identifier: MIT
// Two days at six-second intervals. Use integer units for stable JSON.
export function* series() {
  for (let start = 0; start < 28800; start += 240) {
    const rows = [];
    for (let n = start; n < start + 240; ++n) {
      const hour = (n / 600) % 24;
      const daylight = Math.round(100 * Math.max(0, 1 - Math.abs(hour - 13) / 8));
      rows.push({second: 6 * n, temperature10: 124 + daylight + (n * 13 % 9),
        humidity: 78 - Math.floor(daylight / 3) + (n * 5 % 7), wind10: 20 + (n * 11 % 30)});
    }
    yield (start ? ',' : '[') + rows.map(row => JSON.stringify(row)).join(',') +
      (start === 28560 ? ']' : '');
  }
}
