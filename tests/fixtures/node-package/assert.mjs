export function check(value,label){if(!value)throw Error(label)}
export async function rejected(fn,code,kind=Error){let e;try{await fn()}catch(error){e=error}check(e instanceof kind&&e.code===code,'error '+code);for(const k of ['errno','syscall','path','dest'])check(e[k]===undefined,'absent '+k);return e}
