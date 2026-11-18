const assert=(ok,message)=>{if(!ok)throw new Error(message);};
function error(fn,kind,code){let caught;try{fn();}catch(e){caught=e;}assert(caught instanceof kind&&caught.code===code,'error class/code');}
function filled(value,rest,expected){const b=Buffer.alloc(4,9);assert(b.fill(value,...rest)===b,'return receiver');assert(b.join(',')===expected,'fill encoding bytes');}
// Literals distinguish JS normalization/shortcuts from native string parsing.
const cases=[
  ['utf8','195,169,195,169','97,98,97,98'],
  ['hex',null,'171,171,171,171'],
  ['latin1','233,233,233,233','97,98,97,98'],
  ['utf16le','233,0,233,0','97,0,98,0'],
  ['base64',null,'105,105,105,105'],
  ['ascii','233,233,233,233','97,98,97,98'],
];
for(const [label,single,multiple] of cases){
  for(const value of ['é','ab']){
    const primitive=value==='é'?single:multiple;
    if(primitive===null)error(()=>Buffer.alloc(4).fill(value,0,undefined,label),TypeError,'ERR_INVALID_ARG_VALUE');
    else filled(value,[0,undefined,label],primitive);
    for(const kind of ['boxed','object','function']){
      const events=[];
      let enc;
      if(kind==='boxed')enc=new String(label);
      else{
        enc=kind==='function'?function(){}:{};
        Object.defineProperty(enc,'length',{get(){events.push('length');return label.length;}});
      }
      enc.toString=()=>{events.push('string');assert(events.filter(x=>x==='string').length===1,'no second encoding conversion');return label;};
      const expected=value==='ab'?'97,98,97,98':label==='latin1'?'233,233,233,233':'195,169,195,169';
      filled(value,[0,undefined,enc],expected);
      assert(events.join(',')===(kind==='boxed'?'string':'length,string'),'encoding normalization sequence');
    }
  }
}
for(const label of ['latin1','binary']){
  filled('ā',[0,undefined,{length:label.length,toString(){return label;}}],'1,1,1,1');
}
filled('a',[0,undefined,{length:5,toString(){return 'ascii';}}],'97,97,97,97');
filled('ab',[],'97,98,97,98');
for(const end of [-1,0,undefined]){
  const enc={get length(){throw new Error('ignored encoding');}};
  filled('ab',[undefined,end,enc],'97,98,97,98');
}
const ignored={get length(){throw new Error('ignored fourth encoding');}};
filled('ab',['hex',-1,ignored],'171,171,171,171');
filled('ab',[0,'hex',ignored],'171,171,171,171');
for(const rest of [[0,0],[3,1]]){
  const events=[];const enc={get length(){events.push('length');return 3;},toString(){events.push('string');return 'hex';}};
  filled('zz',[...rest,enc],'9,9,9,9');
  assert(events.join(',')==='length,string','empty range still normalizes encoding');
}
for(const rest of [[-1,0],[0,5],[0,0]]){
  const sentinel={};let calls=0;
  const enc={get length(){calls++;throw sentinel;}};
  let caught;try{Buffer.alloc(4).fill('ab',...rest,enc);}catch(e){caught=e;}
  assert(caught===sentinel&&calls===1,'encoding throw precedes bounds');
}
for(const enc of [{length:3,toString(){return 'utf8';}},{length:'3',toString(){throw new Error('must not convert');}},12,true,Symbol('hex')]){
  error(()=>Buffer.alloc(4).fill('ab',0,0,enc),TypeError,'ERR_INVALID_ARG_TYPE');
}
let hints=[];
filled('ab',[1,4,{length:3,[Symbol.toPrimitive](hint){hints.push(hint);return 'hex';}}],'9,97,98,97');
assert(hints.join(',')==='string','single string-hint conversion');
let calls=0;const sentinel={};
const throwing={length:3,toString(){calls++;throw sentinel;}};
let caught;try{Buffer.alloc(4).fill('ab',0,undefined,throwing);}catch(e){caught=e;}
assert(caught===sentinel&&calls===1,'original conversion throw');
