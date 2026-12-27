  // Private fields keep the whole associated graph visible to the engine's
  // ordinary cycle collector, without relying on cyclic WeakMap ephemerons.
  let readURLState,readParamState;
  const privateParams=create(null);
  const stringCode=String.prototype.charCodeAt,stringSlice=String.prototype.slice,fromCode=String.fromCharCode;
  const objectKeys=Reflect.ownKeys,ownDescriptor=Object.getOwnPropertyDescriptor;
  const push=Array.prototype.push;
  function field(object,key,value){define(object,key,{value,writable:true,configurable:true,enumerable:true});}
  function error(code){const e=new IntrinsicTypeError('Invalid URL operation');if(code)field(e,'code',code);return e;}
  function _qInvalidURL(input,base){const e=error('ERR_INVALID_URL');field(e,'input',input);if(base!==undefined)field(e,'base',base);return e;}
  function usv(value){
    if(typeof value==='symbol')throw error();
    const s=toString(value);let out='',start=0;
    for(let i=0;i<s.length;i++){
      const c=apply(stringCode,s,[i]);
      if(c<0xd800||c>0xdfff)continue;
      if(c<=0xdbff && i+1<s.length){const d=apply(stringCode,s,[i+1]);if(d>=0xdc00&&d<=0xdfff){i++;continue;}}
      out+=apply(stringSlice,s,[start,i])+'\ufffd';start=i+1;
    }
    return start ? out+apply(stringSlice,s,[start]) : s;
  }
  function urlState(self){try{return readURLState(self).impl;}catch{throw error();}}
  function paramState(self){try{return readParamState(self);}catch{throw error('ERR_INVALID_THIS');}}
  const URLImpl=load('whatwg-url/lib/URL-impl.js').implementation;
  const ParamsImpl=load('whatwg-url/lib/URLSearchParams-impl.js').implementation;
  const urlDescriptors=descriptors(URLImpl.prototype),paramDescriptors=descriptors(ParamsImpl.prototype);
  function makeParams(impl){return new URLSearchParams(privateParams,impl);}
  class URL {
    #state;
    static {readURLState=self=>self.#state;}
    constructor(input,base=undefined){
      if(arguments.length===0)throw error('ERR_MISSING_ARGS');
      const url=usv(input),actualBase=base===undefined?undefined:usv(base);
      this.#state=_qObject({impl:new URLImpl(_qObject({}),_qArray([url,actualBase])),params:undefined});
    }
    toString(){return apply(urlDescriptors.href.get,urlState(this),[]);}
    toJSON(){return apply(urlDescriptors.href.get,urlState(this),[]);}
  }
  for(const name of ['href','origin','protocol','username','password','host','hostname','port','pathname','search','hash']){
    const d=urlDescriptors[name];
    const accessor={get(){return apply(d.get,urlState(this),[]);},...(d.set?{set(value){if(name==='href'){const input=usv(value);apply(d.set,urlState(this),[input]);}else{const state=urlState(this);apply(d.set,state,[usv(value)]);}}}:{}),enumerable:true,configurable:true};
    define(accessor.get,'name',{value:'get '+name,configurable:true});if(d.set)define(accessor.set,'name',{value:'set '+name,configurable:true});
    define(URL.prototype,name,accessor);
  }
  const searchParamsGetter=function(){let state;try{state=readURLState(this);}catch{throw error();}if(state.params===undefined)state.params=makeParams(state.impl._query);return state.params;};define(searchParamsGetter,'name',{value:'get searchParams',configurable:true});
  define(URL.prototype,'searchParams',{get:searchParamsGetter,enumerable:true,configurable:true});
  define(URL.prototype,tagSymbol,{value:'URL',configurable:true});
  function tuple(value){
    if(value===null || typeof value!=='object' && typeof value!=='function')throw error('ERR_INVALID_TUPLE');
    if(arrayIsArray(value)){if(value.length!==2)throw error('ERR_INVALID_TUPLE');return _qArray([usv(value[0]),usv(value[1])]);}
    if(typeof value[iteratorSymbol]!=='function')throw error('ERR_INVALID_TUPLE');
    const values=_qArray([]);
    // Application iteration is deliberately ordinary: getters, next/return and
    // conversion effects retain their specified order and IteratorClose.
    for(const item of value)apply(push,values,[usv(item)]);
    if(values.length!==2)throw error('ERR_INVALID_TUPLE');return values;
  }
  class URLSearchParams {
    #state;
    static {readParamState=self=>self.#state;}
    constructor(init=undefined,implementation=undefined){
      if(init===privateParams){this.#state=implementation;return;}
      let value;
      if(init===undefined)value='';
      else if(init!==null && (typeof init==='object' || typeof init==='function')){
        const method=init[iteratorSymbol];
        let existing;try{existing=readParamState(init);}catch{}
        if(method===this[iteratorSymbol] && existing){
          value=_qArray([]);for(let i=0;i<existing._list.length;i++)apply(push,value,[_qArray([existing._list[i][0],existing._list[i][1]])]);
        }else if(method!=null){
          if(typeof method!=='function')throw error('ERR_ARG_NOT_ITERABLE');
          value=_qArray([]);
          for(const pair of init)apply(push,value,[tuple(pair)]);
        }else{
          value=create(null);
          const keys=objectKeys(init);for(let i=0;i<keys.length;i++){const key=keys[i];
            const desc=ownDescriptor(init,key);
            if(desc && desc.enumerable){const name=usv(key),entry=usv(init[key]);field(value,name,entry);}
          }
        }
      }else value=usv(init);
      this.#state=new ParamsImpl(_qObject({}),_qArray([value]),_qObject({}));
    }
    get size(){return paramState(this)._list.length;}
    append(name,value){const state=paramState(this);if(arguments.length<2)throw error('ERR_MISSING_ARGS');apply(paramDescriptors.append.value,state,[usv(name),usv(value)]);}
    set(name,value){const state=paramState(this);if(arguments.length<2)throw error('ERR_MISSING_ARGS');apply(paramDescriptors.set.value,state,[usv(name),usv(value)]);}
    delete(name,value=undefined){const state=paramState(this);if(!arguments.length)throw error('ERR_MISSING_ARGS');apply(paramDescriptors.delete.value,state,[usv(name),value===undefined?undefined:usv(value)]);}
    has(name,value=undefined){const state=paramState(this);if(!arguments.length)throw error('ERR_MISSING_ARGS');return apply(paramDescriptors.has.value,state,[usv(name),value===undefined?undefined:usv(value)]);}
    get(name){const state=paramState(this);if(!arguments.length)throw error('ERR_MISSING_ARGS');return apply(paramDescriptors.get.value,state,[usv(name)]);}
    getAll(name){const state=paramState(this);if(!arguments.length)throw error('ERR_MISSING_ARGS');const result=apply(paramDescriptors.getAll.value,state,[usv(name)]);return setProto(result,arrayProto);}
    sort(){apply(paramDescriptors.sort.value,paramState(this),[]);}
    toString(){return apply(paramDescriptors.toString.value,paramState(this),[]);}
    forEach(callback,thisArg=undefined){
      const state=paramState(this);if(typeof callback!=='function')throw error('ERR_INVALID_ARG_TYPE');
      for(let i=0;i<state._list.length;i++){const pair=state._list[i];apply(callback,thisArg,[pair[1],pair[0],this]);}
    }
    entries(){return makeIterator(this,'entry');}
    keys(){return makeIterator(this,'key');}
    values(){return makeIterator(this,'value');}
  }
  define(URLSearchParams.prototype,iteratorSymbol,{value:URLSearchParams.prototype.entries,writable:true,configurable:true});
  define(URLSearchParams.prototype,tagSymbol,{value:'URLSearchParams',configurable:true});
  define(URLSearchParams.prototype,'size',{...ownDescriptor(URLSearchParams.prototype,'size'),enumerable:true});
  class ParamsIterator {
    #state;
    constructor(target,kind){this.#state=_qObject({target,kind,index:0});}
    next(){
      let state;try{state=this.#state;}catch{throw error('ERR_INVALID_THIS');}
      const list=paramState(state.target)._list;
      if(state.index>=list.length)return {value:undefined,done:true};
      const pair=list[state.index++];return {value:state.kind==='key'?pair[0]:state.kind==='value'?pair[1]:[pair[0],pair[1]],done:false};
    }
  }
  const iteratorPrototype=ParamsIterator.prototype;
  setProto(iteratorPrototype,getProto(getProto([][iteratorSymbol]())));
  Reflect.deleteProperty(iteratorPrototype,'constructor');
  define(iteratorPrototype,'next',{value:iteratorPrototype.next,writable:true,enumerable:true,configurable:true});
  define(iteratorPrototype,tagSymbol,{value:'URLSearchParams Iterator',configurable:true});
  function makeIterator(target,kind){paramState(target);return new ParamsIterator(target,kind);}
  for(const proto of [URL.prototype,URLSearchParams.prototype])for(const name of objectKeys(proto)){
    const d=ownDescriptor(proto,name);if(typeof name==='string' && name!=='constructor' && d.value)define(proto,name,{...d,enumerable:true});
  }
  const decode=decodeURIComponent,encode=encodeURIComponent,startsWith=String.prototype.startsWith,indexOf=String.prototype.indexOf;
  const posixResolve=path.posix.resolve,winResolve=path.win32.resolve;
  const toUnicode=load('tr46/index.js').toUnicode;
  const stateMachine=load('whatwg-url/lib/url-state-machine.js'),parseRecord=stateMachine.basicURLParse,serializeHost=stateMachine.serializeHost;
  function unicodeHost(value){
    const host=usv(value);
    if(host[0]==='[' ? host[host.length-1]!==']' : apply(indexOf,host,[':'])!==-1)return '';
    const record=parseRecord('http://'+host+'/');
    if(!record||record.username!==''||record.password!==''||record.port!==null||record.query!==null||record.fragment!==null||record.path.length!==1||record.path[0]!=='')return '';
    const ascii=serializeHost(record.host),result=toUnicode(ascii,_qObject({checkHyphens:false,checkBidi:true,checkJoiners:true,useSTD3ASCIIRules:false,transitionalProcessing:false,verifyDNSLength:false,ignoreInvalidPunycode:false}));
    // The fixed Oracle preserves accepted ASCII ACE fallback hosts as well as
    // canonical IPv4/IPv6 spellings, even when strict TR46 decoding fails.
    return result.error?ascii:result.domain;
  }
  function fileURLToPath(input,options=undefined){
    const windows=options?.windows ?? isWindows;
    const url=typeof input==='string'?new URL(input):input;
    if(!(url?.href && url.protocol && url.auth===undefined && url.path===undefined))throw error('ERR_INVALID_ARG_TYPE');
    if(url.protocol!=='file:')throw error('ERR_INVALID_URL_SCHEME');
    const hostname=url.hostname;
    if(!windows && hostname!=='')throw error('ERR_INVALID_FILE_URL_HOST');
    let pathname=url.pathname;
    for(let i=0;i<pathname.length;i++)if(pathname[i]==='%'){
      const code=apply(stringCode,pathname,[i+2])|32;
      if(pathname[i+1]==='2'&&code===102 || windows&&pathname[i+1]==='5'&&code===99)throw error('ERR_INVALID_FILE_URL_PATH');
    }
    if(windows){let converted='';for(let i=0;i<pathname.length;i++)converted+=pathname[i]==='/'?'\\':pathname[i];pathname=converted;}
    if(apply(indexOf,pathname,['%'])!==-1)pathname=decode(pathname);
    if(windows){
      if(hostname!==''){
        pathname='\\\\'+unicodeHost(hostname)+pathname;
      }else{
        const letter=apply(stringCode,pathname,[1])|32;
        if(letter<97||letter>122||pathname[2]!==':')throw error('ERR_INVALID_FILE_URL_PATH');
        pathname=apply(stringSlice,pathname,[1]);
      }
    }
    bounded(pathname);return pathname;
  }
  function encodePath(value,windows){
    let out='';
    for(let i=0;i<value.length;i++){
      const c=apply(stringCode,value,[i]),ch=value[i];
      if(windows&&ch==='\\')out+='/';
      else if(c<=32||c>126||ch==='%'||ch==='#'||ch==='?'||ch==='\\'){
        if(c>=0xd800&&c<=0xdbff){out+=encode(apply(stringSlice,value,[i,i+2]));i++;}else out+=encode(ch);
      }else out+=ch;
    }
    return out;
  }
  function pathToFileURL(filepath,options){
    if(typeof filepath!=='string')throw error('ERR_INVALID_ARG_TYPE');
    const windows=options?.windows ?? isWindows;
    const isUNC=windows && apply(startsWith,filepath,['\\\\']);
    bounded(filepath);
    let resolved=isUNC?filepath:apply(windows?winResolve:posixResolve,undefined,[filepath]);
    bounded(resolved);
    if(isUNC || windows&&apply(startsWith,resolved,['\\\\'])){
      const extended=apply(startsWith,resolved,['\\\\?\\UNC\\']),prefix=extended?8:2;
      const end=apply(indexOf,resolved,['\\',prefix]);
      if(end===-1||end===2)throw error('ERR_INVALID_ARG_VALUE');
      const hostname=apply(stringSlice,resolved,[prefix,end]),tail=apply(stringSlice,resolved,[end]);
      return new URL('file://'+hostname+encodePath(tail,true));
    }
    const last=filepath[filepath.length-1];
    if((last==='/'||windows&&last==='\\')&&resolved[resolved.length-1]!==path.sep)resolved+='/';
    const encoded=encodePath(resolved,windows);
    return new URL('file://'+(encoded[0]==='/'?'':'/')+encoded);
  }
  function legacyParse(input,parseQueryString=false,slashesDenoteHost=false){
    const text=usv(input);bounded(text);const result=_qObject({protocol:null,slashes:null,auth:null,host:null,port:null,hostname:null,hash:null,search:null,query:null,pathname:null,path:null,href:text});
    const hashAt=apply(indexOf,text,['#']),withoutHash=hashAt===-1?text:apply(stringSlice,text,[0,hashAt]);
    const queryAt=apply(indexOf,withoutHash,['?']),withoutQuery=queryAt===-1?withoutHash:apply(stringSlice,withoutHash,[0,queryAt]);
    const hasHash=hashAt!==-1,hasQuery=queryAt!==-1;
    // Colons in a path segment or authority do not introduce a scheme.
    const scheme=apply(regexpDescriptors.exec.value,/^[A-Za-z][A-Za-z0-9+.-]*:/,[withoutQuery]);
    const protocolEnd=scheme ? scheme[0].length-1 : -1;
    let parsed;
    if(scheme)try{parsed=new URL(text);}catch{}
    if(parsed && protocolEnd!==-1 && !apply(startsWith,text,[apply(stringSlice,text,[0,protocolEnd+1])+'//']) && parsed.hostname==='')parsed=undefined;
    if(apply(startsWith,text,['//'])){
      if(!slashesDenoteHost){parsed=undefined;}
      else{try{parsed=new URL('http:'+text);}catch{}}
    }
    if(parsed){
      const protocol=parsed.protocol,host=parsed.host,search=parsed.search,hash=parsed.hash,pathname=parsed.pathname;
      result.protocol=protocol||null;
      result.slashes=apply(startsWith, text, ['//']) || protocolEnd!==-1 && apply(startsWith,text,[apply(stringSlice,text,[0,protocolEnd+1])+'//']) ? true : null;
      if(apply(startsWith,text,['//']))result.slashes=true;
      const authorityStart=apply(startsWith,text,['//'])?2:(protocolEnd!==-1?protocolEnd+1:-1);
      const authorityEnd=authorityStart<0?-1:(()=>{const slash=apply(indexOf,text,['/',authorityStart]),q=apply(indexOf,text,['?',authorityStart]),h=apply(indexOf,text,['#',authorityStart]);let end=text.length;if(slash!==-1&&slash<end)end=slash;if(q!==-1&&q<end)end=q;if(h!==-1&&h<end)end=h;return end;})();
      const authority=authorityStart<0||authorityEnd<0?'':apply(stringSlice,text,[authorityStart,authorityEnd]);
      const at=apply(indexOf,authority,['@']);
      if(at!==-1){const rawAuth=apply(stringSlice,authority,[0,at]);result.auth=decode(rawAuth);}
      else if(parsed.username||parsed.password!=='')result.auth=decode(parsed.username)+(parsed.password!==''?':'+decode(parsed.password):'');
      result.host=host||null;result.hostname=parsed.hostname||null;result.port=parsed.port||null;
      result.hash=hasHash?(hash||apply(stringSlice,text,[hashAt])):null;
      result.search=hasQuery?(search||'?'):null;result.query=hasQuery?(search?apply(stringSlice,search,[1]):''):null;
      result.pathname=pathname||null;result.path=(pathname||'')+(result.search||'')||null;
      result.href=apply(startsWith,text,['//'])?text:parsed.href;
      if(apply(startsWith,text,['//'])){result.protocol=null;result.href=text;}
      return result;
    }
    if(protocolEnd>0){
      result.protocol=apply(stringSlice,text,[0,protocolEnd+1]);
      const opaque=apply(stringSlice,withoutQuery,[protocolEnd+1]),at=apply(indexOf,opaque,['@']);
      if(at!==-1){result.auth=decode(apply(stringSlice,opaque,[0,at]));const host=apply(stringSlice,opaque,[at+1]);result.host=host||null;result.hostname=host||null;}
      else if(opaque && opaque[0]!=='/'){result.host=opaque;result.hostname=opaque;}
      else result.pathname=opaque||null;
      result.hash=hasHash?apply(stringSlice,text,[hashAt]):null;result.search=hasQuery?'?'+apply(stringSlice,withoutHash,[queryAt+1]):null;result.query=hasQuery?apply(stringSlice,withoutHash,[queryAt+1]):null;
      result.path=result.pathname||null;return result;
    }
    const pathname=queryAt===-1?withoutHash:apply(stringSlice,withoutHash,[0,queryAt]),query=queryAt===-1?null:apply(stringSlice,withoutHash,[queryAt+1]);
    result.hash=hashAt===-1?null:apply(stringSlice,text,[hashAt]);result.search=queryAt===-1?null:'?'+query;result.query=query;
    result.pathname=pathname||null;result.path=(pathname||'')+(result.search||'')||null;return result;
  }
  function escapeDelimiters(text, path) {
    let output = '', start = 0;
    for (let i = 0; i < text.length; i++) {
      if (text[i] !== '#' && !(path && text[i] === '?')) continue;
      output += apply(stringSlice, text, [start, i]) + (text[i] === '#' ? '%23' : '%3F');
      start = i + 1;
    }
    return start ? output + apply(stringSlice, text, [start]) : text;
  }

  function formatField(value) {
    const text = usv(value || '');
    // Bound expansion before encoding. The whole result is checked again.
    bounded(text);
    return text;
  }

  function urlFormat(input, options) {
    if (typeof input === 'string') input = legacyParse(input);
    if (input === null || typeof input !== 'object') throw error('ERR_INVALID_ARG_TYPE');
    if (input instanceof URL) {
      if (options !== undefined) throw error('ERR_QAPLET_UNSUPPORTED');
      const href = apply(urlDescriptors.href.get, urlState(input), []);
      bounded(href);
      return href;
    }
    // A legacy request object serializes pathname and search separately.
    // Its path, href and query string are not substitutes for those fields.
    const auth = formatField(input.auth);
    let protocol = formatField(input.protocol);
    let pathname = formatField(input.pathname);
    let hash = formatField(input.hash);
    let host = formatField(input.host);
    if (!host) {
      host = formatField(input.hostname);
      if (host) {
        if (host[0] !== '[' && apply(indexOf, host, [':']) !== -1) host = '[' + host + ']';
        const port = formatField(input.port);
        if (port) host += ':' + port;
      }
    }
    if (host && auth) {
      let encoded = '', start = 0;
      for (let i = 0; i < auth.length; i++) {
        if (auth[i] !== ':') continue;
        encoded += encode(apply(stringSlice, auth, [start, i])) + ':';
        start = i + 1;
      }
      host = encoded + encode(apply(stringSlice, auth, [start])) + '@' + host;
    }
    let search = formatField(input.search);
    const query = input.query;
    if (!search && query != null && typeof query === 'object')
      throw error('ERR_QAPLET_UNSUPPORTED');
    if (protocol && protocol[protocol.length - 1] !== ':') protocol += ':';
    pathname = escapeDelimiters(pathname, true);
    if (input.slashes || (host && (protocol === 'http:' || protocol === 'https:' ||
        protocol === 'ws:' || protocol === 'wss:' || protocol === 'file:' ||
        protocol === 'ftp:' || protocol === 'gopher:'))) {
      host = '//' + host;
      if (pathname && pathname[0] !== '/') pathname = '/' + pathname;
    } else if (protocol === 'file:') host = '//' + host;
    if (search && search[0] !== '?') search = '?' + search;
    if (hash && hash[0] !== '#') hash = '#' + hash;
    const result = protocol + host + pathname + escapeDelimiters(search, false) + hash;
    bounded(result);
    return result;
  }
  setModuleService(input=>URLImpl.canParse(usv(input)));
  return {URL,URLSearchParams,fileURLToPath,pathToFileURL,parse:legacyParse,format:urlFormat};
})
