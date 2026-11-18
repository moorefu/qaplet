// Generated from compat/matrix.json; implemented members only.
declare module "os" {
  export interface OS {
    platform: () => string;
    arch: () => string;
    type: () => string;
    release: () => string;
    endianness: () => string;
    EOL: string;
  }
  export const platform: () => string;
  export const arch: () => string;
  export const type: () => string;
  export const release: () => string;
  export const endianness: () => string;
  export const EOL: string;
  const defaultExport: OS;
  export default defaultExport;
}
declare module "node:os" {
  export interface OS {
    platform: () => string;
    arch: () => string;
    type: () => string;
    release: () => string;
    endianness: () => string;
    EOL: string;
  }
  export const platform: () => string;
  export const arch: () => string;
  export const type: () => string;
  export const release: () => string;
  export const endianness: () => string;
  export const EOL: string;
  const defaultExport: OS;
  export default defaultExport;
}
