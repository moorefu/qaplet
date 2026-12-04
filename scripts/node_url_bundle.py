#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Generate the private UTF-8-only parser graph; never an application resolver."""
import argparse,hashlib,json,posixpath,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'third_party/node-url'
GLOBALS=['Object','Array','String','Number','Boolean','Math','Reflect','RegExp','Set','Map','WeakMap','WeakSet','Symbol','Uint8Array','ArrayBuffer','SharedArrayBuffer','DataView','TypeError','RangeError','Error','TextEncoder','TextDecoder','Promise','parseInt','isNaN']
def digest(data):return hashlib.sha256(data).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--oracle',type=Path,required=True);p.add_argument('--work',type=Path,required=True);a=p.parse_args();a.work.mkdir(parents=True,exist_ok=False)
    root=BASE/'upstream';modules={};edges={};inventory={};receipts={}
    shims={
      'whatwg-url/lib/URLSearchParams.js':'exports.createImpl=(global,args,options)=>new (require("./URLSearchParams-impl").implementation)(global,args,options);',
      'whatwg-url/lib/URL.js':'exports.createImpl=(global,args)=>new (require("./URL-impl").implementation)(global,args);',
      '@exodus/bytes/encoding.js':'// Legacy encodings are not part of the selected public UTF-8 URL surface.\n',
      '@exodus/bytes/whatwg.js':r'''const percent=require("whatwg-url/lib/percent-encoding.js");
const needsUTF8Encoding = /[^\x21-\x7E]/;
exports.percentEncodeAfterEncoding = (encoding, input, set) => {
  if (encoding !== "utf-8") throw new TypeError("Private URL encoding is UTF-8 only");
  if (needsUTF8Encoding.exec(input) === null) {
    let needsEscaping = false;
    for (const char of set) {
      if (input.includes(char)) {
        needsEscaping = true;
        break;
      }
    }
    if (!needsEscaping) return input;
  }
  return percent.utf8PercentEncodeString(input, c => c <= 31 || c > 126 || set.includes(String.fromCodePoint(c)));
};'''}
    def resolve(parent,spec):
        if spec in ('@exodus/bytes/encoding.js','@exodus/bytes/whatwg.js'):return spec
        if spec=='punycode/':return 'punycode/punycode.js'
        if spec=='tr46':return 'tr46/index.js'
        if spec.startswith('whatwg-url/'):return spec
        if not spec.startswith('.'):raise ValueError('Unknown private edge '+spec)
        key=posixpath.normpath(posixpath.join(posixpath.dirname(parent),spec))
        if key.split('/')[0]!=parent.split('/')[0]:raise ValueError('Private graph traversal')
        for candidate in (key,key+'.js',key+'.json'):
            if candidate in shims or (root/candidate).is_file():return candidate
        raise ValueError('Missing private edge '+key)
    def visit(key):
        if key in modules:return
        source=shims[key] if key in shims else (root/key).read_text(encoding='utf-8')
        raw=source.encode();inventory[key]={'kind':'explicit-adapter' if key in shims else 'upstream','input_sha256':digest(raw),'input_bytes':len(raw)}
        if key=='whatwg-url/lib/URL-impl.js':
            replacements=[('throw new TypeError(`Invalid base URL: ${base}`);','throw _qInvalidURL(url, base);'),('throw new TypeError(`Invalid URL: ${url}`);','throw _qInvalidURL(url, base);'),('throw new TypeError(`Invalid URL: ${v}`);','throw _qInvalidURL(v);'),('urlencoded.parseUrlencodedString(input);','urlencoded.parseUrlencodedString(url.query);')]
            for old,new in replacements:
                if source.count(old)!=1:raise ValueError('URL adaptation drift '+old)
                source=source.replace(old,new)
        if key=='whatwg-url/lib/url-state-machine.js':
            # Advance only within a path segment. The original delimiter
            # branch still owns dot segments and the query/fragment transitions.
            marker='''    this.validateURLUnit(c);

    this.buffer += utf8PercentEncodeCodePoint(c, isPathPercentEncode);'''
            if source.count(marker)!=1:
                raise ValueError('URL path run adaptation drift')
            source=source.replace(marker,'''    if (this.validationErrors === null) {
      const run = _qPathRun(this.input, this.pointer, isSpecial(this.url), this.stateOverride);
      this.buffer += run.text;
      this.pointer = run.end - 1;
    } else {
      this.validateURLUnit(c);
      this.buffer += utf8PercentEncodeCodePoint(c, isPathPercentEncode);
    }''')
            # Without diagnostic collection, query handling only needs the
            # remaining code points up to the same fragment delimiter.
            marker='''    this.validateURLUnit(c);

    this.buffer += cStr;
  }

  return true;
};

URLStateMachine.prototype["parse fragment"]'''
            if source.count(marker)!=1:
                raise ValueError('URL query run adaptation drift')
            source=source.replace(marker,'''    if (this.validationErrors === null) {
      const run = _qQueryRun(this.input, this.pointer, !this.stateOverride);
      this.buffer += run.text;
      this.pointer = run.end - 1;
    } else {
      this.validateURLUnit(c);
      this.buffer += cStr;
    }
  }

  return true;
};

URLStateMachine.prototype["parse fragment"]''')
        if key=='whatwg-url/lib/urlencoded.js':
            # The two fields are only read by the decoder. Fields without a
            # percent byte already contain the decoded byte sequence.
            for field in ('name','value'):
                marker=f'utf8DecodeWithoutBOM(percentDecodeBytes({field}))'
                if source.count(marker)!=1:
                    raise ValueError('URL encoded-field adaptation drift '+field)
                source=source.replace(marker,
                    f'utf8DecodeWithoutBOM({field}.includes(0x25) ? percentDecodeBytes({field}) : {field})')
        if key=='whatwg-url/lib/encoding.js':
            # Module URL parsing owns temporary byte views within the engine
            # heap. They never escape to application code as managed backing.
            marker='  return utf8Encoder.encode(string);'
            if source.count(marker)!=1:
                raise ValueError('Module URL encoding adaptation drift')
            source=source.replace(marker,'''  if (!useModuleScratch()) return utf8Encoder.encode(string);
  const scratch = new Uint8Array(string.length * 3);
  const { written } = utf8Encoder.encodeInto(string, scratch);
  return scratch.subarray(0, written);''')
        modules[key]=source
        refs=re.findall(r'\brequire\s*\(\s*[\x22\x27]([^\x22\x27]+)[\x22\x27]\s*\)',source) if key.endswith('.js') else []
        if len(refs)!=len(re.findall(r'\brequire\s*\(',source)):raise ValueError('Nonstatic private require '+key)
        edges[key]={spec:resolve(key,spec) for spec in refs}
        for target in edges[key].values():visit(target)
    visit('whatwg-url/lib/URL-impl.js');visit('whatwg-url/lib/URLSearchParams-impl.js')
    parts=[(ROOT/'src/node_url_intrinsics.js').read_text(encoding='utf-8'),
           '  for(const name of ['+','.join(repr(name) for name in GLOBALS)+'])globals[name]=snapshot(globalThis[name]);\n',
           '\nconst factories=create(null);\n']
    for i,(key,source) in enumerate(modules.items()):
        if key.endswith('.json'):source='module.exports = '+source+';'
        inp=a.work/(str(i)+'.js');out=a.work/(str(i)+'.derived.js');inp.write_text(source,encoding='utf-8',newline='\n')
        subprocess.run([str(a.oracle),'--require-module','--no-addons','--unhandled-rejections=throw',str(ROOT/'scripts/node_url_transform.cjs'),str(inp),str(out)],check=True)
        body=out.read_text(encoding='utf-8');receipts[key]=json.loads(Path(str(out)+'.transform.json').read_text())
        body+='\nif(exports.implementation)setProto(exports.implementation.prototype,null);\n'
        if key=='whatwg-url/lib/url-state-machine.js':body+='setProto(URLStateMachine.prototype,null);\n'
        parts.append('factories['+json.dumps(key)+']=function(require,module,exports){\nconst {'+','.join(GLOBALS)+'}=globals;\n'+body+'\n};\n')
    parts.append('const edges='+json.dumps(edges,separators=(',',':'))+';\nconst cache=create(null);\nfunction load(id){if(cache[id])return cache[id].exports;const module=create(null);module.exports=create(null);cache[id]=module;factories[id](spec=>{const next=edges[id][spec];if(!next)throw new IntrinsicTypeError("Unknown private URL dependency");return load(next);},module,module.exports);return module.exports;}\n')
    parts.append((ROOT/'src/node_url_facade.js').read_text(encoding='utf-8'))
    bundle=''.join(parts).encode();(ROOT/'src/node_url_bundle.js').write_bytes(bundle)
    (BASE/'derived-graph.json').write_text(json.dumps({'scope':'private derived WHATWG UTF-8 parser; no application npm resolver','modules':inventory,'edges':edges,'transformations':receipts,'transformer_sha256':digest((ROOT/'scripts/node_url_transform.cjs').read_bytes()),'adapter_sources':{name:digest((ROOT/name).read_bytes()) for name in ('src/node_url_intrinsics.js','src/node_url_facade.js','scripts/node_url_bundle.py')},'bundle_sha256':digest(bundle),'bundle_bytes':len(bundle)},indent=2)+'\n',encoding='utf-8',newline='\n')
if __name__=='__main__':main()
