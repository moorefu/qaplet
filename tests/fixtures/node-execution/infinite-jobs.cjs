/* SPDX-License-Identifier: MIT */
function again() { Promise.resolve().then(again); }
Promise.resolve().then(again);
