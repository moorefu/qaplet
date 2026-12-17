// SPDX-License-Identifier: MIT
globalThis.eruns=(globalThis.eruns||0)+1;
export const singleton={runs:globalThis.eruns};
export default singleton;
