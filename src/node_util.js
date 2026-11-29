/* SPDX-License-Identifier: MIT */
(function (process, buffer, streamService, textLimit, limitError, isPromise, classId) {
  'use strict';

  const {apply, ownKeys} = Reflect;
  const {defineProperty, defineProperties, getOwnPropertyDescriptor: descriptor,
    getOwnPropertyDescriptors: descriptors, getPrototypeOf, is, keys, seal, setPrototypeOf} = Object;
  const {isArray} = Array;
  const {join, pop, push, sort} = Array.prototype;
  const {charCodeAt, includes, indexOf, repeat, slice, split} = String.prototype;
  const replace = RegExp.prototype[Symbol.replace];
  const test = RegExp.prototype.test;
  const {parseFloat, parseInt, isFinite, MAX_SAFE_INTEGER} = Number;
  const {max, min, trunc} = Math;
  const stringify = JSON.stringify;
  const {nextTick, emitWarning} = process;
  const {measureText} = buffer;
  const {consoleWriteError} = streamService;
  const TypeErrorType = TypeError;
  const ErrorType = Error;
  const PromiseType = Promise;
  const NumberType = Number;
  const StringType = String;
  const booleanValueOf = Boolean.prototype.valueOf;
  const bigintValueOf = BigInt.prototype.valueOf;
  const numberObjectClass = classId(Object(0));
  const stringObjectClass = classId(Object(''));
  const booleanObjectClass = classId(Object(false));
  const bigintObjectClass = classId(Object(0n));
  const objectTag = Object.prototype.toString;
  const customInspect = Symbol.for('nodejs.util.inspect.custom');
  const customPromisified = Symbol.for('nodejs.util.promisify.custom');
  const cycle = Symbol('circular JSON');

  function error(code, message, ErrorClass = TypeErrorType) {
    return defineProperty(new ErrorClass(message), 'code', {
      __proto__: null, value: code, enumerable: true, writable: true, configurable: true
    });
  }
  const invalidType = name => error('ERR_INVALID_ARG_TYPE', 'Invalid ' + name);
  const invalidValue = name => error('ERR_INVALID_ARG_VALUE', 'Invalid ' + name);
  const unsupported = option => error('ERR_QAPLET_UNSUPPORTED', 'Unsupported inspect option ' + option);
  const cut = (value, start, end) => apply(slice, value, [start, end]);
  const contains = (value, part) => apply(includes, value, [part]);
  const matches = (pattern, value) => apply(test, pattern, [value]);
  const substitute = (pattern, value, replacement) => apply(replace, pattern, [value, replacement]);
  const listPush = (list, value) => apply(push, list, [value]);
  const codeAt = (text, index) => apply(charCodeAt, text, [index]);
  const isHigh = code => code >= 0xd800 && code <= 0xdbff;
  const isLow = code => code >= 0xdc00 && code <= 0xdfff;

  function boundedTextSize(text, remaining) {
    if (text.length > remaining) return -1;
    const size = measureText(text, 'utf8');
    return size <= remaining ? size : -1;
  }

  function checkText(text) {
    if (boundedTextSize(text, textLimit) < 0) limitError();
  }

  function textBudget(deferLimit) {
    let remaining = textLimit;
    let high = false;
    return {
      add(text) {
        if (remaining < 0) return false;
        if (!text.length) return true;
        // A surrogate pair split across appends encodes as four bytes instead of six.
        const discount = high && isLow(codeAt(text, 0)) ? 2 : 0;
        const size = boundedTextSize(text, remaining + discount);
        if (size < 0) {
          remaining = -1;
          if (!deferLimit) limitError();
          return false;
        }
        remaining += discount - size;
        high = isHigh(codeAt(text, text.length - 1));
        return true;
      },
      check() {
        if (remaining < 0) limitError();
      }
    };
  }

  // Check encoded size before joining any batch or the complete result.
  function textBuilder(deferLimit = false) {
    const budget = textBudget(deferLimit);
    const chunks = [];
    let batch = [];
    function flush() {
      if (batch.length) listPush(chunks, apply(join, batch, ['']));
      batch = [];
    }
    return {
      add(text) {
        if (!budget.add(text)) return false;
        if (text.length) {
          listPush(batch, text);
          if (batch.length === 128) flush();
        }
        return true;
      },
      finish() {
        budget.check();
        flush();
        return apply(join, chunks, ['']);
      }
    };
  }

  function joinText(...pieces) {
    const budget = textBudget();
    for (const text of pieces) budget.add(text);
    return apply(join, pieces, ['']);
  }

  // OSC and CSI grammar used by Node's ansi-regex integration (Sindre Sorhus, MIT).
  const vt = /\x1b\][\s\S]*?(?:\x07|\x1b\\|\x9c)|[\x1b\x9b][[\]()#;?]*(?:\d{1,4}(?:[;:]\d{0,4})*)?[\dA-PR-TZcf-nq-uy=><~]/g;
  function stripVTControlCharacters(text) {
    if (typeof text !== 'string') throw invalidType('str');
    return substitute(vt, text, '');
  }
  const colors = {__proto__: null, reset: [0, 0], bold: [1, 22], dim: [2, 22],
    italic: [3, 23], underline: [4, 24], blink: [5, 25], inverse: [7, 27],
    hidden: [8, 28], strikethrough: [9, 29], doubleunderline: [21, 24],
    framed: [51, 54], overlined: [53, 55]};
  const palette = ['Black', 'Red', 'Green', 'Yellow', 'Blue', 'Magenta', 'Cyan', 'White'];
  for (let i = 0; i < palette.length; ++i) {
    const name = palette[i];
    const foreground = name.toLowerCase();
    colors[foreground] = [30 + i, 39];
    colors['bg' + name] = [40 + i, 49];
    colors[i ? foreground + 'Bright' : 'gray'] = [90 + i, 39];
    colors[i ? 'bg' + name + 'Bright' : 'bgGray'] = [100 + i, 49];
  }
  for (const [alias, original] of [['grey', 'gray'], ['blackBright', 'gray'],
    ['bgGrey', 'bgGray'], ['bgBlackBright', 'bgGray'], ['faint', 'dim'],
    ['conceal', 'hidden'], ['strikeThrough', 'strikethrough'], ['crossedout', 'strikethrough'],
    ['crossedOut', 'strikethrough'], ['doubleUnderline', 'doubleunderline'],
    ['swapColors', 'inverse'], ['swapcolors', 'inverse']]) {
    defineProperty(colors, alias, {__proto__: null, get: () => colors[original],
      set: value => { colors[original] = value; }, configurable: true});
  }
  const escape = code => '\x1b[' + code + 'm';
  function shouldColorize(stream) {
    const env = process.env;
    const forced = env.FORCE_COLOR;
    if (forced === '' || forced === 'true' || forced === '1' || forced === '2' || forced === '3') return true;
    if (forced === 'false' || forced === '0') return false;
    if (forced !== undefined) return env.NO_COLOR === undefined && env.NODE_DISABLE_COLORS === undefined &&
      env.TERM !== undefined && env.TERM !== 'dumb';
    if (!stream?.isTTY) return false;
    if (typeof stream.getColorDepth === 'function') return stream.getColorDepth() > 2;
    return env.NO_COLOR === undefined && env.NODE_DISABLE_COLORS === undefined && env.TERM !== 'dumb';
  }
  function styleCodes(name) {
    if (typeof name !== 'string') throw invalidValue('format');
    if (name[0] !== '#') {
      if (!colors[name]) throw invalidValue('format');
      return colors[name];
    }
    if (!matches(/^#(?:[0-9a-f]{3}|[0-9a-f]{6})$/i, name)) throw invalidValue('format');
    const components = [];
    for (let i = 1; i < name.length; i += name.length === 4 ? 1 : 2) {
      listPush(components, parseInt(name.length === 4 ? name[i] + name[i] : cut(name, i, i + 2), 16));
    }
    return ['38;2;' + apply(join, components, [';']), 39];
  }
  function reopen(text, close, open, retainClose) {
    let start = 0;
    const parts = [];
    for (;;) {
      const index = apply(indexOf, text, [close, start]);
      if (index === -1 || index + close.length === text.length) break;
      listPush(parts, cut(text, start, retainClose ? index + close.length : index));
      listPush(parts, open);
      start = index + close.length;
    }
    if (start === 0) return text;
    listPush(parts, cut(text, start));
    return apply(join, parts, ['']);
  }
  function styleText(format, text, options) {
    if (typeof text !== 'string') throw invalidType('text');
    if (options !== undefined && (options === null || typeof options !== 'object' || isArray(options)))
      throw invalidType('options');
    const validate = options?.validateStream ?? true;
    if (typeof validate !== 'boolean') throw invalidType('options.validateStream');
    let enabled = true;
    if (validate) {
      const stream = options?.stream ?? process.stdout;
      if (typeof stream?.on !== 'function' ||
          (typeof stream.write !== 'function' && typeof stream.read !== 'function')) throw invalidType('stream');
      enabled = shouldColorize(stream);
    }
    let start = '', end = '';
    for (const name of isArray(format) ? format : [format]) {
      if (name === 'none') continue;
      const [on, off] = styleCodes(name);
      if (!enabled) continue;
      const open = escape(on), close = escape(off);
      start += open;
      end = close + end;
      text = reopen(text, close, open, on === 1 || on === 2);
    }
    return start + text + end;
  }

  const defaults = seal({__proto__: null, showHidden: false, depth: 2, colors: false,
    customInspect: true, showProxy: false, maxArrayLength: 100, maxStringLength: 10000,
    breakLength: 80, compact: true, sorted: false, getters: false, numericSeparator: false});
  const styles = {__proto__: null, special: 'cyan', number: 'yellow', bigint: 'yellow',
    boolean: 'yellow', undefined: 'grey', null: 'bold', string: 'green',
    symbol: 'green', date: 'magenta', regexp: 'red', module: 'underline'};

  function quote(text) {
    checkText(text);
    let mark = "'";
    if (contains(text, mark)) {
      if (!contains(text, '"')) mark = '"';
      else if (!contains(text, '`') && !contains(text, '${')) mark = '`';
    }
    const out = textBuilder();
    out.add(mark);
    let start = 0;
    for (let i = 0; i < text.length; ++i) {
      const character = text[i], code = codeAt(text, i);
      if (isHigh(code) && isLow(codeAt(text, i + 1))) {
        ++i;
        continue;
      }
      if (character !== mark && character !== '\\' && code > 0x1f &&
          (code < 0x7f || code > 0x9f) && !isHigh(code) && !isLow(code)) continue;
      out.add(cut(text, start, i));
      let encoded = escapeCharacter[character];
      if (character === mark || character === '\\') encoded = '\\' + character;
      if (!encoded) {
        const hex = code.toString(16).toUpperCase();
        encoded = code > 255 ? '\\u' + hex.padStart(4, '0').toLowerCase() : '\\x' + hex.padStart(2, '0');
      }
      out.add(encoded);
      start = i + 1;
    }
    out.add(cut(text, start));
    out.add(mark);
    return out.finish();
  }
  const escapeCharacter = {__proto__: null, '\b': '\\b', '\t': '\\t', '\n': '\\n', '\f': '\\f', '\r': '\\r'};

  const number = (value, separator) => {
    if (is(value, -0)) return '-0';
    const text = StringType(value);
    if (!separator || !isFinite(value) || contains(text, 'e')) return text;
    return groupDigits(text);
  };
  function groupDigits(text) {
    const [integer, fraction] = apply(split, text, ['.']);
    const whole = substitute(/\B(?=(\d{3})+(?!\d))/g, integer, '_');
    return fraction === undefined ? whole : whole + '.' + substitute(/(\d{3})(?=\d)/g, fraction, '$1_');
  }
  function bigint(value, separator) {
    const text = StringType(value);
    const digits = text.length - (text[0] === '-' ? 1 : 0);
    if (text.length + (separator ? Math.floor((digits - 1) / 3) : 0) + 1 > textLimit) limitError();
    return joinText(separator ? groupDigits(text) : text, 'n');
  }
  const symbolDescription = descriptor(Symbol.prototype, 'description').get;
  const symbolText = value => joinText('Symbol(', apply(symbolDescription, value, []) ?? '', ')');
  const omitted = (count, kind) => '... ' + count + ' more ' + kind + (count === 1 ? '' : 's');

  function errorText(error) {
    const name = error.name;
    const label = name === undefined ? 'Error' : `${name}`;
    const message = error.message;
    const detail = message === undefined ? '' : `${message}`;
    return label && detail ? joinText(label, ': ', detail) : label || detail;
  }

  function inspectValue(value, options) {
    if (options.showProxy) throw unsupported('showProxy');
    const compactMode = options.compact;
    if (compactMode !== undefined && compactMode !== 0 && typeof compactMode !== 'boolean')
      throw unsupported('compact');
    const seen = new Set();
    const references = new Map();
    const stylize = (text, type) => {
      const codes = colors[styles[type]];
      return options.colors && codes ? joinText('\x1b[', '' + codes[0], 'm', text,
        '\x1b[', '' + codes[1], 'm') : text;
    };
    const maxArray = options.maxArrayLength ?? Infinity;
    const maxString = options.maxStringLength ?? Infinity;
    const maxDepth = options.depth ?? Infinity;
    function render(target, depth) {
      const type = typeof target;
      switch (type) {
        case 'undefined': case 'boolean': return stylize(StringType(target), type);
        case 'symbol': return stylize(symbolText(target), type);
        case 'number': return stylize(number(target, options.numericSeparator), type);
        case 'bigint': return stylize(bigint(target, options.numericSeparator), type);
        case 'string': {
          const size = Math.max(0, maxString);
          if (target.length <= size) return stylize(quote(target), type);
          return joinText(stylize(quote(cut(target, 0, size)), type), omitted(target.length - size, 'character'));
        }
      }
      if (target === null) return stylize('null', 'null');
      const array = isArray(target);
      const tag = apply(objectTag, target, []);
      if (seen.has(target)) {
        if (!references.has(target)) references.set(target, references.size + 1);
        return stylize('[Circular *' + references.get(target) + ']', 'special');
      }
      seen.add(target);
      try {
        if (options.customInspect) {
          const hook = target[customInspect];
          if (typeof hook === 'function' && hook !== inspect && target.constructor?.prototype !== target) {
            const result = apply(hook, target, [maxDepth === Infinity ? null : maxDepth - depth,
              {...options, stylize}, inspect]);
            if (result !== target) {
              if (typeof result !== 'string') return render(result, depth);
              checkText(result);
              return result;
            }
          }
        }

        const parts = [];
        const budget = textBudget();
        let partCount = 0;
        function part(list, ...pieces) {
          if (partCount) budget.add(', ');
          for (const text of pieces) budget.add(text);
          listPush(list, pieces.length === 1 ? pieces[0] : apply(join, pieces, ['']));
          ++partCount;
        }
        let open = array ? '[' : '{', close = array ? ']' : '}';
        let prefix = '';
        let length = 0;
        if (array) length = target.length;
        if (tag === '[object Date]') return stylize(isFinite(Date.prototype.getTime.call(target)) ?
          Date.prototype.toISOString.call(target) : 'Invalid Date', 'date');
        if (tag === '[object RegExp]') return stylize(joinText('/', `${target.source}`, '/', `${target.flags}`), 'regexp');
        const map = tag === '[object Map]', set = tag === '[object Set]';
        const typed = ArrayBuffer.isView(target) && tag !== '[object DataView]';
        const plain = getPrototypeOf(target) === Object.prototype;
        const name = array ? 'Array' : tag.slice(8, -1);
        if (depth > maxDepth) {
          const label = name === 'Object' && !plain ? target.constructor?.name || name : name;
          return stylize(joinText('[', '' + label, ']'), 'special');
        }
        if (map || set) {
          prefix = joinText(name, '(', '' + target.size, ') ');
          let count = 0;
          for (const entry of target) {
            if (count >= maxArray) break;
            if (map) part(parts, render(entry[0], depth + 1), ' => ', render(entry[1], depth + 1));
            else part(parts, render(entry, depth + 1));
            ++count;
          }
          if (options.sorted) apply(sort, parts, [typeof options.sorted === 'function' ? options.sorted : undefined]);
          if (count < target.size) part(parts, omitted(target.size - count, 'item'));
        } else if (array || typed) {
          if (typed) {
            length = target.length;
            prefix = joinText(name, '(', '' + length, ') ');
            open = '[';
            close = ']';
          }
          let index = 0;
          while (index < length && index < maxArray) {
            const desc = descriptor(target, index);
            if (desc) {
              part(parts, property(desc, target, depth + 1));
              ++index;
            } else {
              const start = index++;
              while (index < length && index < maxArray && !descriptor(target, index)) ++index;
              const count = index - start;
              part(parts, stylize('<' + count + ' empty item' + (count === 1 ? '' : 's') + '>', 'undefined'));
            }
          }
          if (index < length) part(parts, omitted(length - index, 'item'));
        } else if (type === 'function') {
          const label = target.name;
          prefix = stylize(label ? joinText('[', name, ': ', '' + label, ']') :
            joinText('[', name, ' (anonymous)]'), 'special');
        } else if (tag === '[object Error]') {
          const stack = target.stack;
          prefix = typeof stack === 'string' ? stack : errorText(target);
        } else if (getPrototypeOf(target) === null) {
          prefix = '[Object: null prototype] ';
        } else if (!plain) {
          const label = target.constructor?.name;
          if (label && label !== 'Object') prefix = joinText('' + label, ' ');
        }

        const properties = [];
        for (const key of ownKeys(target)) {
          if ((array || typed) && typeof key === 'string' && matches(/^(?:0|[1-9]\d*)$/, key) && NumberType(key) < length)
            continue;
          const desc = descriptor(target, key);
          if (!desc || (!options.showHidden && !desc.enumerable)) continue;
          const label = typeof key === 'symbol' ? joinText('[', stylize(symbolText(key), 'symbol'), ']') :
            !desc.enumerable ? joinText('[', key, ']') : matches(/^[$_\p{ID_Start}][$_\u200c\u200d\p{ID_Continue}]*$/u, key) ?
              key : stylize(quote(key), 'string');
          part(properties, label, ': ', property(desc, target, depth + 1));
        }
        if (options.sorted) apply(sort, properties, [typeof options.sorted === 'function' ? options.sorted : undefined]);
        for (const field of properties) listPush(parts, field);
        if (references.has(target)) prefix = joinText(stylize('<ref *' + references.get(target) + '>', 'special'), ' ', prefix);
        if (type === 'function' || tag === '[object Error]') {
          if (!parts.length) return prefix;
          prefix = joinText(prefix, ' ');
        }
        if (!parts.length) return joinText(prefix, open, close);
        if (compactMode !== false && compactMode !== 0) {
          const body = apply(join, parts, [', ']);
          const compact = joinText(prefix, open, ' ', body, ' ', close);
          const width = stripVTControlCharacters(compact).length + depth * 2;
          if (width <= options.breakLength && !contains(body, '\n')) return compact;
        }
        if (depth * 2 > textLimit) limitError();
        const indentation = apply(repeat, '  ', [depth]);
        const multiline = textBuilder();
        multiline.add(prefix);
        multiline.add(open);
        for (let i = 0; i < parts.length; ++i) {
          multiline.add(i ? ',\n' : '\n');
          multiline.add(indentation);
          multiline.add('  ');
          multiline.add(parts[i]);
        }
        multiline.add('\n');
        multiline.add(indentation);
        multiline.add(close);
        return multiline.finish();
      } finally {
        seen.delete(target);
      }
    }
    function property(desc, owner, depth) {
      if ('value' in desc) return render(desc.value, depth);
      const kind = desc.get ? (desc.set ? 'Getter/Setter' : 'Getter') : 'Setter';
      const evaluate = desc.get && (options.getters === true || (options.getters === 'get' && !desc.set) ||
        (options.getters === 'set' && desc.set));
      if (!evaluate) return stylize('[' + kind + ']', 'special');
      let result;
      try { result = apply(desc.get, owner, []); }
      catch (cause) {
        return stylize(joinText('[', kind, ': <Inspection threw (', '' + cause?.message, ')>]'), 'special');
      }
      return joinText(stylize('[' + kind + ':', 'special'), ' ', render(result, depth), stylize(']', 'special'));
    }
    const result = render(value, 0);
    checkText(result);
    return result;
  }
  function inspect(value, options, depth = undefined, colors) {
    const context = {...defaults};
    if (typeof options === 'boolean') context.showHidden = options;
    else if (options) for (const option of keys(options)) {
      if (!(option in defaults)) throw unsupported(option);
      context[option] = options[option];
    }
    if (depth !== undefined) context.depth = depth;
    if (colors !== undefined) context.colors = colors;
    return inspectValue(value, context);
  }
  defineProperties(inspect, {
    custom: {__proto__: null, value: customInspect, enumerable: true, writable: true, configurable: true},
    colors: {__proto__: null, value: colors, enumerable: true, writable: true, configurable: true},
    styles: {__proto__: null, value: styles, enumerable: true, writable: true, configurable: true},
    defaultOptions: {__proto__: null, get: () => defaults, set(options) {
      if (options === null || typeof options !== 'object') throw invalidType('options');
      for (const option of keys(options)) {
        if (!(option in defaults)) throw unsupported(option);
        defaults[option] = options[option];
      }
    }}
  });

  function appendJSONString(out, text) {
    if (!out.add('"')) return;
    let start = 0;
    while (start < text.length) {
      let stop = min(start + 1024, text.length);
      if (isHigh(codeAt(text, stop - 1)) && isLow(codeAt(text, stop))) ++stop;
      if (!out.add(cut(stringify(cut(text, start, stop)), 1, -1))) return;
      start = stop;
    }
    out.add('"');
  }

  function formatJSON(value) {
    // Walk the remaining values after the output budget is spent. A later cycle
    // replaces the tentative text, and an application exception still propagates.
    const out = textBuilder(true), visited = new Set();
    const root = {'': value};
    function serialize(owner, key, separator, array = false) {
      let item = owner[key];
      if ((typeof item === 'object' && item !== null) || typeof item === 'bigint' || typeof item === 'function') {
        const toJSON = item.toJSON;
        if (typeof toJSON === 'function') item = apply(toJSON, item, [key]);
      }
      if (item !== null && typeof item === 'object') {
        const kind = classId(item);
        if (kind === numberObjectClass) item = +item;
        else if (kind === stringObjectClass) item = StringType(item);
        else if (kind === booleanObjectClass) item = apply(booleanValueOf, item, []);
        else if (kind === bigintObjectClass) item = apply(bigintValueOf, item, []);
      }
      const type = typeof item;
      if (type === 'bigint') throw new TypeErrorType('Do not know how to serialize a BigInt');
      if (type === 'undefined' || type === 'symbol' || type === 'function') {
        if (!array) return false;
        item = null;
      }
      out.add(separator);
      if (!array && owner !== root) {
        appendJSONString(out, key);
        out.add(':');
      }
      if (item === null || typeof item !== 'object') {
        if (typeof item === 'string') appendJSONString(out, item);
        else out.add(stringify(item));
        return true;
      }
      if (visited.has(item)) throw cycle;
      visited.add(item);
      if (isArray(item)) {
        out.add('[');
        const length = min(max(trunc(+item.length) || 0, 0), MAX_SAFE_INTEGER);
        for (let i = 0; i < length; ++i) serialize(item, StringType(i), i ? ',' : '', true);
        out.add(']');
      } else {
        out.add('{');
        let comma = '';
        for (const name of keys(item)) if (serialize(item, name, comma)) comma = ',';
        out.add('}');
      }
      visited.delete(item);
      return true;
    }
    try { return serialize(root, '', '') ? out.finish() : 'undefined'; }
    catch (cause) { if (cause === cycle) return '[Circular]'; throw cause; }
  }

  function formatArgs(args, options, output = textBuilder()) {
    const first = args[0];
    let argument = 0;
    if (typeof first === 'string' && args.length > 1) {
      let from = 0;
      argument = 1;
      for (let i = 0; i + 1 < first.length; ++i) {
        if (first[i] !== '%') continue;
        const marker = first[++i];
        let text;
        if (marker === '%') text = '%';
        else {
          if (argument === args.length) continue;
          const value = args[argument];
          const type = typeof value;
          switch (marker) {
            case 's':
              if (type === 'number') text = number(value, options.numericSeparator);
              else if (type === 'bigint') text = bigint(value, options.numericSeparator);
              else if (value !== null && type === 'object' &&
                  (value.toString === objectTag || value.toString === undefined || isArray(value)))
                text = inspectValue(value, {...options, depth: 0, colors: false, compact: true});
              else text = StringType(value);
              break;
            case 'd': case 'i': case 'f': {
              if (type === 'symbol') text = 'NaN';
              else if (type === 'bigint' && marker !== 'f') text = bigint(value, options.numericSeparator);
              else text = number(marker === 'i' ? parseInt(value) : marker === 'f' ? parseFloat(value) :
                NumberType(value), options.numericSeparator);
              break;
            }
            case 'j': text = formatJSON(value); break;
            case 'O': text = inspectValue(value, options); break;
            case 'o': text = inspectValue(value, {...options, showHidden: true, depth: 4}); break;
            case 'c': text = ''; break;
            default: continue;
          }
          ++argument;
        }
        output.add(cut(first, from, i - 1));
        output.add(text);
        from = i + 1;
      }
      output.add(cut(first, from));
    }
    for (; argument < args.length; ++argument) {
      if (argument) output.add(' ');
      const value = args[argument];
      output.add(typeof value === 'string' ? value : inspectValue(value, options));
    }
    return output;
  }
  function format(...args) { return formatArgs(args, defaults).finish(); }

  function inherits(ctor, parent) {
    if (ctor === undefined || ctor === null) throw invalidType('ctor');
    if (parent === undefined || parent === null) throw invalidType('superCtor');
    const prototype = parent.prototype;
    if (prototype === undefined) throw invalidType('superCtor.prototype');
    defineProperty(ctor, 'super_', {__proto__: null, value: parent, writable: true, configurable: true});
    setPrototypeOf(ctor.prototype, prototype);
  }
  const validateFunction = (original, name) => { if (typeof original !== 'function') throw invalidType(name); };
  function copyFunctionProperties(target, source, callback) {
    const props = descriptors(source);
    for (const key of ownKeys(props)) setPrototypeOf(props[key], null);
    if (callback) {
      if (typeof props.length?.value === 'number') ++props.length.value;
      if (typeof props.name?.value === 'string') props.name.value += 'Callbackified';
    }
    return defineProperties(target, props);
  }
  function installCustom(fn) {
    return defineProperty(fn, customPromisified, {__proto__: null, value: fn, configurable: true});
  }
  function promisify(original) {
    validateFunction(original, 'original');
    const custom = original[customPromisified];
    if (custom) {
      validateFunction(custom, 'util.promisify.custom');
      return installCustom(custom);
    }
    function fn(...args) {
      return new PromiseType((resolve, reject) => {
        listPush(args, (err, value) => err ? reject(err) : resolve(value));
        if (isPromise(apply(original, this, args))) {
          apply(emitWarning, process, ['Calling promisify on a function that returns a Promise is likely a mistake.',
            'DeprecationWarning', 'DEP0174']);
        }
      });
    }
    setPrototypeOf(fn, getPrototypeOf(original));
    return copyFunctionProperties(installCustom(fn), original, false);
  }
  promisify.custom = customPromisified;

  function callbackify(original) {
    validateFunction(original, 'original');
    function callbackified(...args) {
      const cb = apply(pop, args, []);
      validateFunction(cb, 'last argument');
      apply(original, this, args).then(
        value => nextTick(() => apply(cb, this, [null, value])),
        reason => nextTick(() => {
          if (!reason) {
            const wrapped = error('ERR_FALSY_VALUE_REJECTION', 'Promise was rejected with a falsy value', ErrorType);
            wrapped.reason = reason;
            reason = wrapped;
          }
          apply(cb, this, [reason]);
        })
      );
    }
    return copyFunctionProperties(callbackified, original, true);
  }

  function logTo(which, args) {
    const stream = process[which];
    const options = shouldColorize(stream) ? {...defaults, colors: true} : defaults;
    const output = formatArgs(args, options);
    output.add('\n');
    const text = output.finish();
    stream.write(text, error => { if (error) consoleWriteError(stream, error); });
  }
  const console = {
    log(...args) { logTo('stdout', args); },
    info(...args) { logTo('stdout', args); },
    debug(...args) { logTo('stdout', args); },
    warn(...args) { logTo('stderr', args); },
    error(...args) { logTo('stderr', args); }
  };
  defineProperty(console, Symbol.toStringTag, {__proto__: null, value: 'console', configurable: true});
  return {util: {styleText, stripVTControlCharacters, format, inspect, inherits, promisify, callbackify}, console};
})
