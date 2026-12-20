// Generated from compat/matrix.json; milliseconds since Runtime creation.
declare module "node:perf_hooks" {
  export interface Performance { now(): number; }
  export interface PerfHooks { performance: Performance; }
  export const performance: Performance;
  const hooks: PerfHooks;
  export default hooks;
}
declare module "perf_hooks" { export * from "node:perf_hooks"; export {default} from "node:perf_hooks"; }
declare var performance: import("node:perf_hooks").Performance;
