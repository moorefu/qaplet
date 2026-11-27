/* SPDX-License-Identifier: MIT */
const tick = () => process.nextTick(tick);
process.nextTick(tick);
