📦
392816 /src/assist/index.js
✄
var __defProp = Object.defineProperty;
var __export = (target, all) => {
  for (var name in all)
    __defProp(target, name, { get: all[name], enumerable: true });
};

// src/common/file_log.ts
var SOURCE_PATTERN = /^[a-z0-9]+$/;
var CAPS = { resident: 262144, assist: 524288, gamecrash: 524288 };
var DEFAULT_CAP = 524288;
var PUBLIC_DIR = "/sdcard/Download/OpenBachelorC/logs";
var DEFAULT_PACKAGE = "anime.pvz.online";
var MAX_SETS = 100;
var MAX_LINE_CHARS = 4e3;
var MAX_RECORD_LINES = 256;
var BUFFER_RECORDS = 2e3;
var FLUSH_BYTES = 16384;
var CHUNK_BYTES = 65536;
var FLUSH_MS = 1e3;
var FAILURE_WINDOW_MS = 3e4;
var COLLAPSE_MAX = 1e4;
var MAX_FLUSH_ROUNDS = 8;
var EEXIST = 17;
var ENOENT = 2;
function utf8Length(text5) {
  let bytes = 0;
  for (let i = 0; i < text5.length; i++) {
    const code = text5.charCodeAt(i);
    if (code < 128)
      bytes += 1;
    else if (code < 2048)
      bytes += 2;
    else if (code >= 55296 && code < 56320 && i + 1 < text5.length && (text5.charCodeAt(i + 1) & 64512) === 56320) {
      bytes += 4;
      i++;
    } else
      bytes += 3;
  }
  return bytes;
}
function pad(value, width) {
  return String(value).padStart(width, "0");
}
function stamp(ms, offsetMinutes) {
  const shifted = new Date(ms + offsetMinutes * 6e4);
  const zone = Math.abs(offsetMinutes);
  return `${pad(shifted.getUTCFullYear(), 4)}-${pad(shifted.getUTCMonth() + 1, 2)}-${pad(shifted.getUTCDate(), 2)} ${pad(shifted.getUTCHours(), 2)}:${pad(shifted.getUTCMinutes(), 2)}:${pad(shifted.getUTCSeconds(), 2)}.${pad(shifted.getUTCMilliseconds(), 3)}${offsetMinutes < 0 ? "-" : "+"}${pad(Math.floor(zone / 60), 2)}${pad(zone % 60, 2)}`;
}
function describe(error) {
  try {
    const text5 = error instanceof Error ? `${error.name}: ${error.message}` : `Error: ${String(error)}`;
    return text5.replace(/[\r\n]+/g, " ");
  } catch {
    return "Error: unknown";
  }
}
function normalizePackage(raw) {
  if (typeof raw !== "string")
    return DEFAULT_PACKAGE;
  const name = raw.split("\0")[0].split(":")[0];
  return name === "" ? DEFAULT_PACKAGE : name;
}
function readPackage() {
  const bytes = new Uint8Array(File.readAllBytes("/proc/self/cmdline"));
  let text5 = "";
  for (let i = 0; i < bytes.length && bytes[i] !== 0; i++)
    text5 += String.fromCharCode(bytes[i]);
  return text5;
}
function errnoOf(result) {
  return result.errno;
}
function toNumber(value) {
  return typeof value === "number" ? value : value.toNumber();
}
var libcState;
function libc() {
  if (libcState !== void 0)
    return libcState;
  try {
    const module = Process.getModuleByName("libc.so");
    const at = (name) => module.getExportByName(name);
    libcState = {
      fopen: new NativeFunction(at("fopen"), "pointer", ["pointer", "pointer"]),
      fputs: new NativeFunction(at("fputs"), "int", ["pointer", "pointer"]),
      fflush: new NativeFunction(at("fflush"), "int", ["pointer"]),
      fclose: new NativeFunction(at("fclose"), "int", ["pointer"]),
      fseek: new NativeFunction(at("fseek"), "int", ["pointer", "long", "int"]),
      ftell: new NativeFunction(at("ftell"), "long", ["pointer"]),
      mkdir: new SystemFunction(at("mkdir"), "int", ["pointer", "int"]),
      rename: new NativeFunction(at("rename"), "int", ["pointer", "pointer"]),
      unlink: new SystemFunction(at("unlink"), "int", ["pointer"])
    };
  } catch {
    libcState = null;
  }
  return libcState;
}
var libcOs = {
  mkdirs(path) {
    try {
      const lib = libc();
      if (lib === null)
        return false;
      let prefix = path.startsWith("/") ? "" : null;
      let ok2 = false;
      for (const part of path.split("/")) {
        if (part === "")
          continue;
        prefix = prefix === null ? part : `${prefix}/${part}`;
        const result = lib.mkdir(Memory.allocUtf8String(prefix), 511);
        ok2 = result.value === 0 || errnoOf(result) === EEXIST;
      }
      return ok2;
    } catch {
      return false;
    }
  },
  open(path) {
    const lib = libc();
    if (lib === null)
      throw new Error("libc unavailable");
    const fp = lib.fopen(Memory.allocUtf8String(path), Memory.allocUtf8String("a"));
    if (fp.isNull())
      throw new Error(`fopen failed: ${path}`);
    let base;
    try {
      if (lib.fseek(fp, 0, 2) !== 0)
        throw new Error(`fseek failed: ${path}`);
      base = toNumber(lib.ftell(fp));
      if (!(base >= 0))
        throw new Error(`ftell failed: ${path}`);
    } catch (error) {
      lib.fclose(fp);
      throw error;
    }
    let written = 0;
    let closed = false;
    return {
      size: () => base + written,
      write(text5) {
        if (lib.fputs(Memory.allocUtf8String(text5), fp) < 0)
          throw new Error(`fputs failed: ${path}`);
        written += utf8Length(text5);
      },
      flush() {
        if (lib.fflush(fp) !== 0)
          throw new Error(`fflush failed: ${path}`);
      },
      close() {
        if (closed)
          return;
        closed = true;
        try {
          lib.fclose(fp);
        } catch {
        }
      }
    };
  },
  rename(from, to) {
    try {
      const lib = libc();
      return lib !== null && lib.rename(Memory.allocUtf8String(from), Memory.allocUtf8String(to)) === 0;
    } catch {
      return false;
    }
  },
  remove(path) {
    try {
      const lib = libc();
      if (lib === null)
        return false;
      const result = lib.unlink(Memory.allocUtf8String(path));
      return result.value === 0 || errnoOf(result) === ENOENT;
    } catch {
      return false;
    }
  }
};
var unloadAnchors = [];
function bindUnload(flush) {
  const anchor = {};
  unloadAnchors.push(anchor);
  Script.bindWeak(anchor, flush);
}
var NOOP = { add() {
}, flush() {
  return false;
} };
function createFileLog(source, env) {
  try {
    if (typeof source !== "string" || !SOURCE_PATTERN.test(source))
      return NOOP;
    return build(source, env ?? {});
  } catch {
    return NOOP;
  }
}
function build(source, given) {
  const os = given.os ?? libcOs;
  const now = given.now ?? (() => Date.now());
  const zoneOffsetMinutes = given.zoneOffsetMinutes ?? (() => -(/* @__PURE__ */ new Date()).getTimezoneOffset());
  const tid = given.tid ?? (() => Process.getCurrentThreadId());
  const timer = given.setInterval ?? ((fn, ms) => setInterval(fn, ms));
  const packageName2 = given.packageName ?? readPackage;
  const cap = CAPS[source] ?? DEFAULT_CAP;
  let buffer = [];
  let bufferedBytes = 0;
  let started2 = false;
  let flushing = false;
  let target = null;
  let startPending = true;
  let failedAt = null;
  let dropped = 0;
  let reason = null;
  let keyLevel = null;
  let keyText = null;
  let repeats = 0;
  let lastTime = 0;
  let lastOffset = 0;
  let lastPid = 0;
  let lastTid = 0;
  const pidNow = () => given.pid ?? Process.id;
  const setName = (k) => k === 0 ? source : `${source}-${k}`;
  const filePath = (dir, k) => `${dir}/${setName(k)}.log`;
  function render(level, tag, text5, time, offset, pid, thread, user) {
    const prefix = `${stamp(time, offset)} ${pid} ${thread} ${level} ${tag}: `;
    let lines = text5.split(/\r\n|\n|\r/);
    if (lines.length > MAX_RECORD_LINES) {
      const extra = lines.length - MAX_RECORD_LINES;
      lines = lines.slice(0, MAX_RECORD_LINES);
      lines.push(`\u2026[+${extra} lines]`);
    }
    let bytes = 0;
    const out = lines.map((line) => {
      const cut3 = line.length > MAX_LINE_CHARS ? `${line.slice(0, MAX_LINE_CHARS)} \u2026[+${line.length - MAX_LINE_CHARS} chars]` : line;
      const full = prefix + cut3;
      bytes += utf8Length(full) + 1;
      return full;
    });
    return { lines: out, bytes, user };
  }
  function push(entry) {
    if (buffer.length >= BUFFER_RECORDS) {
      dropped++;
      return false;
    }
    buffer.push(entry);
    bufferedBytes += entry.bytes;
    return true;
  }
  function pushSummary() {
    if (repeats < 1 || keyLevel === null)
      return;
    const text5 = `(previous line repeated ${repeats} more times, last at ${stamp(lastTime, lastOffset)})`;
    push(render(keyLevel, `OBC-${source}`, text5, lastTime, lastOffset, lastPid, lastTid, true));
    repeats = 0;
  }
  function closeTarget() {
    if (target !== null)
      target.handle.close();
    target = null;
  }
  function fail2(error, count) {
    try {
      closeTarget();
    } catch {
      target = null;
    }
    failedAt = now();
    dropped += count;
    reason = describe(error);
  }
  function openFrom(dir, from) {
    for (let k = from; k < MAX_SETS; k++) {
      try {
        return { dir, k, handle: os.open(filePath(dir, k)) };
      } catch {
      }
    }
    return null;
  }
  function selectTarget() {
    let pkg = DEFAULT_PACKAGE;
    try {
      pkg = normalizePackage(packageName2());
    } catch {
    }
    const gameFiles = `/sdcard/Android/data/${pkg}/files`;
    for (const dir of [PUBLIC_DIR, `${gameFiles}/obc-logs`]) {
      let usable = false;
      try {
        usable = (dir === PUBLIC_DIR || os.rename(gameFiles, gameFiles)) && os.mkdirs(dir);
      } catch {
        usable = false;
      }
      if (!usable)
        continue;
      const opened = openFrom(dir, 0);
      if (opened !== null)
        return opened;
    }
    throw new Error("no writable log directory");
  }
  function emptyOrAbsent(path) {
    const probe = os.open(path);
    try {
      return probe.size() === 0;
    } finally {
      probe.close();
    }
  }
  function rotate(t) {
    const base = filePath(t.dir, t.k);
    t.handle.close();
    if (!os.remove(`${base}.2`))
      throw new Error(`cannot delete ${base}.2`);
    if (!emptyOrAbsent(`${base}.1`)) {
      if (!os.rename(`${base}.1`, `${base}.2`))
        throw new Error(`cannot rename ${base}.1`);
    } else if (!os.remove(`${base}.1`)) {
      throw new Error(`cannot delete ${base}.1`);
    }
    if (!os.rename(base, `${base}.1`))
      throw new Error(`cannot rename ${base}`);
    t.handle = os.open(base);
  }
  function advanceSet(t) {
    const next = openFrom(t.dir, t.k + 1);
    if (next === null)
      throw new Error("no writable name set");
    t.k = next.k;
    t.handle = next.handle;
  }
  function flushBatch() {
    const batch = buffer;
    buffer = [];
    bufferedBytes = 0;
    let written = 0;
    try {
      const time = now();
      if (failedAt !== null && time - failedAt < FAILURE_WINDOW_MS) {
        dropped += batch.length;
        return false;
      }
      if (target === null)
        target = selectTarget();
      const t = target;
      const offset = zoneOffsetMinutes();
      const pid = pidNow();
      const thread = tid();
      const entries = [];
      const startEntry = startPending ? render("I", "OBC-Log", `start source=${source} pid=${pid} dir=${t.dir}`, time, offset, pid, thread, false) : null;
      if (startEntry !== null)
        entries.push(startEntry);
      const carried = dropped;
      const droppedEntry = carried > 0 ? render("W", "OBC-Log", `dropped ${carried} records (${reason ?? "queue full"})`, time, offset, pid, thread, false) : null;
      if (droppedEntry !== null)
        entries.push(droppedEntry);
      entries.push(...batch);
      let chunk = [];
      let chunkBytes = 0;
      let chunkUser = 0;
      let chunkEntries = [];
      const emit = () => {
        if (chunk.length === 0)
          return;
        t.handle.write(`${chunk.join("\n")}
`);
        written += chunkUser;
        if (chunkEntries.includes(startEntry))
          startPending = false;
        if (droppedEntry !== null && chunkEntries.includes(droppedEntry)) {
          dropped -= carried;
          if (dropped === 0)
            reason = null;
        }
        chunk = [];
        chunkBytes = 0;
        chunkUser = 0;
        chunkEntries = [];
      };
      for (const entry of entries) {
        const size = t.handle.size() + chunkBytes;
        if (size > 0 && size + entry.bytes > cap) {
          emit();
          t.handle.flush();
          try {
            rotate(t);
          } catch {
            t.handle.close();
            advanceSet(t);
          }
        }
        for (const line of entry.lines) {
          const lineBytes2 = utf8Length(line) + 1;
          if (chunk.length > 0 && chunkBytes + lineBytes2 > CHUNK_BYTES)
            emit();
          chunk.push(line);
          chunkBytes += lineBytes2;
        }
        chunkEntries.push(entry);
        if (entry.user)
          chunkUser++;
      }
      emit();
      t.handle.flush();
      failedAt = null;
      return true;
    } catch (error) {
      fail2(error, batch.length - written);
      return false;
    }
  }
  function flushNow() {
    if (flushing)
      return;
    flushing = true;
    try {
      for (let round = 0; round < MAX_FLUSH_ROUNDS && buffer.length > 0; round++) {
        if (!flushBatch())
          break;
      }
    } finally {
      flushing = false;
    }
  }
  function begin() {
    started2 = true;
    try {
      timer(() => flushNow(), FLUSH_MS);
    } catch {
    }
    try {
      bindUnload(() => flushNow());
    } catch {
    }
  }
  function add(level, text5) {
    try {
      if (!started2)
        begin();
      const letter = level === "W" || level === "E" ? level : "I";
      let body;
      try {
        body = String(text5);
      } catch {
        body = "[unprintable]";
      }
      body = body.replace(/\0/g, "\\0");
      const time = now();
      if (failedAt !== null && time - failedAt < FAILURE_WINDOW_MS) {
        dropped++;
        return;
      }
      const offset = zoneOffsetMinutes();
      const pid = pidNow();
      const thread = tid();
      if (keyText !== null && letter === keyLevel && body === keyText) {
        repeats++;
        lastTime = time;
        lastOffset = offset;
        lastPid = pid;
        lastTid = thread;
        if (repeats >= COLLAPSE_MAX)
          pushSummary();
      } else {
        pushSummary();
        if (push(render(letter, `OBC-${source}`, body, time, offset, pid, thread, true))) {
          keyLevel = letter;
          keyText = body;
        }
      }
      if (letter !== "I" || bufferedBytes >= FLUSH_BYTES)
        flushNow();
    } catch {
      dropped++;
    }
  }
  return {
    add,
    flush() {
      try {
        flushNow();
        return buffer.length === 0 && failedAt === null && dropped === 0;
      } catch {
        return false;
      }
    }
  };
}

// src/assist/console_file.ts
var fileLog = createFileLog("assist");
function text(args) {
  return args.map((value) => {
    try {
      return String(value);
    } catch {
      return "[unprintable]";
    }
  }).join(" ");
}
function wrap(level, original) {
  return (...args) => {
    original(...args);
    fileLog.add(level, text(args));
  };
}
console.log = wrap("I", console.log.bind(console));
console.warn = wrap("W", console.warn.bind(console));
console.error = wrap("E", console.error.bind(console));

// node_modules/frida-il2cpp-bridge/dist/index.js
var __decorate = function(decorators, target, key, desc) {
  var c = arguments.length, r = c < 3 ? target : desc === null ? desc = Object.getOwnPropertyDescriptor(target, key) : desc, d;
  if (typeof Reflect === "object" && typeof Reflect.decorate === "function") r = Reflect.decorate(decorators, target, key, desc);
  else for (var i = decorators.length - 1; i >= 0; i--) if (d = decorators[i]) r = (c < 3 ? d(r) : c > 3 ? d(target, key, r) : d(target, key)) || r;
  return c > 3 && r && Object.defineProperty(target, key, r), r;
};
var Il2Cpp2;
(function(Il2Cpp3) {
  Il2Cpp3.application = {
    /**
     * Gets the data path name of the current application, e.g.
     * `/data/emulated/0/Android/data/com.example.application/files`
     * on Android.
     *
     * **This information is not guaranteed to exist.**
     *
     * ```ts
     * Il2Cpp.perform(() => {
     *     // prints /data/emulated/0/Android/data/com.example.application/files
     *     console.log(Il2Cpp.application.dataPath);
     * });
     * ```
     */
    get dataPath() {
      return unityEngineCall("get_persistentDataPath");
    },
    /**
     * Gets the identifier name of the current application, e.g.
     * `com.example.application` on Android.
     *
     * In case the identifier cannot be retrieved, the main module name is
     * returned instead, which typically is the process name.
     *
     * ```ts
     * Il2Cpp.perform(() => {
     *     // prints com.example.application
     *     console.log(Il2Cpp.application.identifier);
     * });
     * ```
     */
    get identifier() {
      return unityEngineCall("get_identifier") ?? unityEngineCall("get_bundleIdentifier") ?? Process.mainModule.name;
    },
    /**
     * Gets the version name of the current application, e.g. `4.12.8`.
     *
     * In case the version cannot be retrieved, an hash of the IL2CPP
     * module is returned instead.
     *
     * ```ts
     * Il2Cpp.perform(() => {
     *     // prints 4.12.8
     *     console.log(Il2Cpp.application.version);
     * });
     * ```
     */
    get version() {
      return unityEngineCall("get_version") ?? exportsHash(Il2Cpp3.module).toString(16);
    }
  };
  getter(Il2Cpp3, "unityVersion", () => {
    try {
      const unityVersion = Il2Cpp3.$config.unityVersion ?? unityEngineCall("get_unityVersion");
      if (unityVersion != null) {
        return unityVersion;
      }
    } catch (_) {
    }
    const searchPattern = "69 6c 32 63 70 70";
    for (const range of Il2Cpp3.module.enumerateRanges("r--").concat(Process.getRangeByAddress(Il2Cpp3.module.base))) {
      for (let { address } of Memory.scanSync(range.base, range.size, searchPattern)) {
        while (address.readU8() != 0) {
          address = address.sub(1);
        }
        const match = UnityVersion.find(address.add(1).readCString());
        if (match != void 0) {
          return match;
        }
      }
    }
    raise("couldn't determine the Unity version, please specify it manually");
  }, lazy);
  getter(Il2Cpp3, "unityVersionIsBelow201830", () => {
    return UnityVersion.lt(Il2Cpp3.unityVersion, "2018.3.0");
  }, lazy);
  getter(Il2Cpp3, "unityVersionIsBelow202120", () => {
    return UnityVersion.lt(Il2Cpp3.unityVersion, "2021.2.0");
  }, lazy);
  function unityEngineCall(method5) {
    const handle = Il2Cpp3.exports.resolveInternalCall(Memory.allocUtf8String("UnityEngine.Application::" + method5));
    const nativeFunction = new NativeFunction(handle, "pointer", []);
    return nativeFunction.isNull() ? null : new Il2Cpp3.String(nativeFunction()).asNullable()?.content ?? null;
  }
})(Il2Cpp2 || (Il2Cpp2 = {}));
var Il2Cpp2;
(function(Il2Cpp3) {
  function boxed(value, type) {
    const mapping = {
      int8: "System.SByte",
      uint8: "System.Byte",
      int16: "System.Int16",
      uint16: "System.UInt16",
      int32: "System.Int32",
      uint32: "System.UInt32",
      int64: "System.Int64",
      uint64: "System.UInt64",
      char: "System.Char",
      intptr: "System.IntPtr",
      uintptr: "System.UIntPtr"
    };
    const className = typeof value == "boolean" ? "System.Boolean" : typeof value == "number" ? mapping[type ?? "int32"] : value instanceof Int64 ? "System.Int64" : value instanceof UInt64 ? "System.UInt64" : value instanceof NativePointer ? mapping[type ?? "intptr"] : raise(`Cannot create boxed primitive using value of type '${typeof value}'`);
    const object = Il2Cpp3.corlib.class(className ?? raise(`Unknown primitive type name '${type}'`)).alloc();
    (object.tryField("m_value") ?? object.tryField("_pointer") ?? raise(`Could not find primitive field in class '${className}'`)).value = value;
    return object;
  }
  Il2Cpp3.boxed = boxed;
})(Il2Cpp2 || (Il2Cpp2 = {}));
var Il2Cpp2;
(function(Il2Cpp3) {
  Il2Cpp3.$config = {
    moduleName: void 0,
    unityVersion: void 0,
    exports: void 0
  };
})(Il2Cpp2 || (Il2Cpp2 = {}));
var Il2Cpp2;
(function(Il2Cpp3) {
  function dump(fileName, path) {
    fileName = fileName ?? `${Il2Cpp3.application.identifier}_${Il2Cpp3.application.version}.cs`;
    path = path ?? Il2Cpp3.application.dataPath ?? Process.getCurrentDir();
    createDirectoryRecursively(path);
    const destination = `${path}/${fileName}`;
    const file = new File(destination, "w");
    for (const assembly of Il2Cpp3.domain.assemblies) {
      inform(`dumping ${assembly.name}...`);
      for (const klass of assembly.image.classes) {
        file.write(`${klass}

`);
      }
    }
    file.flush();
    file.close();
    ok(`dump saved to ${destination}`);
    showDeprecationNotice();
  }
  Il2Cpp3.dump = dump;
  function dumpTree(path, ignoreAlreadyExistingDirectory = false) {
    path = path ?? `${Il2Cpp3.application.dataPath ?? Process.getCurrentDir()}/${Il2Cpp3.application.identifier}_${Il2Cpp3.application.version}`;
    if (!ignoreAlreadyExistingDirectory && directoryExists(path)) {
      raise(`directory ${path} already exists - pass ignoreAlreadyExistingDirectory = true to skip this check`);
    }
    for (const assembly of Il2Cpp3.domain.assemblies) {
      inform(`dumping ${assembly.name}...`);
      const destination = `${path}/${assembly.name.replaceAll(".", "/")}.cs`;
      createDirectoryRecursively(destination.substring(0, destination.lastIndexOf("/")));
      const file = new File(destination, "w");
      for (const klass of assembly.image.classes) {
        file.write(`${klass}

`);
      }
      file.flush();
      file.close();
    }
    ok(`dump saved to ${path}`);
    showDeprecationNotice();
  }
  Il2Cpp3.dumpTree = dumpTree;
  function directoryExists(path) {
    return Il2Cpp3.corlib.class("System.IO.Directory").method("Exists").invoke(Il2Cpp3.string(path));
  }
  function createDirectoryRecursively(path) {
    Il2Cpp3.corlib.class("System.IO.Directory").method("CreateDirectory").invoke(Il2Cpp3.string(path));
  }
  function showDeprecationNotice() {
    warn("this api will be removed in a future release, please use `npx frida-il2cpp-bridge dump` instead");
  }
})(Il2Cpp2 || (Il2Cpp2 = {}));
var Il2Cpp2;
(function(Il2Cpp3) {
  function installExceptionListener(targetThread = "current") {
    const currentThread = Il2Cpp3.exports.threadGetCurrent();
    return Interceptor.attach(Il2Cpp3.module.getExportByName("__cxa_throw"), function(args) {
      if (targetThread == "current" && !Il2Cpp3.exports.threadGetCurrent().equals(currentThread)) {
        return;
      }
      inform(new Il2Cpp3.Object(args[0].readPointer()));
    });
  }
  Il2Cpp3.installExceptionListener = installExceptionListener;
})(Il2Cpp2 || (Il2Cpp2 = {}));
var Il2Cpp2;
(function(Il2Cpp3) {
  Il2Cpp3.exports = {
    get alloc() {
      return r("il2cpp_alloc", "pointer", ["size_t"]);
    },
    get arrayGetLength() {
      return r("il2cpp_array_length", "uint32", ["pointer"]);
    },
    get arrayNew() {
      return r("il2cpp_array_new", "pointer", ["pointer", "uint32"]);
    },
    get assemblyGetImage() {
      return r("il2cpp_assembly_get_image", "pointer", ["pointer"]);
    },
    get classForEach() {
      return r("il2cpp_class_for_each", "void", ["pointer", "pointer"]);
    },
    get classFromName() {
      return r("il2cpp_class_from_name", "pointer", ["pointer", "pointer", "pointer"]);
    },
    get classFromObject() {
      return r("il2cpp_class_from_system_type", "pointer", ["pointer"]);
    },
    get classGetArrayClass() {
      return r("il2cpp_array_class_get", "pointer", ["pointer", "uint32"]);
    },
    get classGetArrayElementSize() {
      return r("il2cpp_class_array_element_size", "int", ["pointer"]);
    },
    get classGetAssemblyName() {
      return r("il2cpp_class_get_assemblyname", "pointer", ["pointer"]);
    },
    get classGetBaseType() {
      return r("il2cpp_class_enum_basetype", "pointer", ["pointer"]);
    },
    get classGetDeclaringType() {
      return r("il2cpp_class_get_declaring_type", "pointer", ["pointer"]);
    },
    get classGetElementClass() {
      return r("il2cpp_class_get_element_class", "pointer", ["pointer"]);
    },
    get classGetFieldFromName() {
      return r("il2cpp_class_get_field_from_name", "pointer", ["pointer", "pointer"]);
    },
    get classGetFields() {
      return r("il2cpp_class_get_fields", "pointer", ["pointer", "pointer"]);
    },
    get classGetFlags() {
      return r("il2cpp_class_get_flags", "int", ["pointer"]);
    },
    get classGetImage() {
      return r("il2cpp_class_get_image", "pointer", ["pointer"]);
    },
    get classGetInstanceSize() {
      return r("il2cpp_class_instance_size", "int32", ["pointer"]);
    },
    get classGetInterfaces() {
      return r("il2cpp_class_get_interfaces", "pointer", ["pointer", "pointer"]);
    },
    get classGetMethodFromName() {
      return r("il2cpp_class_get_method_from_name", "pointer", ["pointer", "pointer", "int"]);
    },
    get classGetMethods() {
      return r("il2cpp_class_get_methods", "pointer", ["pointer", "pointer"]);
    },
    get classGetName() {
      return r("il2cpp_class_get_name", "pointer", ["pointer"]);
    },
    get classGetNamespace() {
      return r("il2cpp_class_get_namespace", "pointer", ["pointer"]);
    },
    get classGetNestedClasses() {
      return r("il2cpp_class_get_nested_types", "pointer", ["pointer", "pointer"]);
    },
    get classGetParent() {
      return r("il2cpp_class_get_parent", "pointer", ["pointer"]);
    },
    get classGetStaticFieldData() {
      return r("il2cpp_class_get_static_field_data", "pointer", ["pointer"]);
    },
    get classGetValueTypeSize() {
      return r("il2cpp_class_value_size", "int32", ["pointer", "pointer"]);
    },
    get classGetType() {
      return r("il2cpp_class_get_type", "pointer", ["pointer"]);
    },
    get classHasReferences() {
      return r("il2cpp_class_has_references", "bool", ["pointer"]);
    },
    get classInitialize() {
      return r("il2cpp_runtime_class_init", "void", ["pointer"]);
    },
    get classIsAbstract() {
      return r("il2cpp_class_is_abstract", "bool", ["pointer"]);
    },
    get classIsAssignableFrom() {
      return r("il2cpp_class_is_assignable_from", "bool", ["pointer", "pointer"]);
    },
    get classIsBlittable() {
      return r("il2cpp_class_is_blittable", "bool", ["pointer"]);
    },
    get classIsEnum() {
      return r("il2cpp_class_is_enum", "bool", ["pointer"]);
    },
    get classIsGeneric() {
      return r("il2cpp_class_is_generic", "bool", ["pointer"]);
    },
    get classIsInflated() {
      return r("il2cpp_class_is_inflated", "bool", ["pointer"]);
    },
    get classIsInterface() {
      return r("il2cpp_class_is_interface", "bool", ["pointer"]);
    },
    get classIsSubclassOf() {
      return r("il2cpp_class_is_subclass_of", "bool", ["pointer", "pointer", "bool"]);
    },
    get classIsValueType() {
      return r("il2cpp_class_is_valuetype", "bool", ["pointer"]);
    },
    get domainGetAssemblyFromName() {
      return r("il2cpp_domain_assembly_open", "pointer", ["pointer", "pointer"]);
    },
    get domainGet() {
      return r("il2cpp_domain_get", "pointer", []);
    },
    get domainGetAssemblies() {
      return r("il2cpp_domain_get_assemblies", "pointer", ["pointer", "pointer"]);
    },
    get fieldGetClass() {
      return r("il2cpp_field_get_parent", "pointer", ["pointer"]);
    },
    get fieldGetFlags() {
      return r("il2cpp_field_get_flags", "int", ["pointer"]);
    },
    get fieldGetName() {
      return r("il2cpp_field_get_name", "pointer", ["pointer"]);
    },
    get fieldGetOffset() {
      return r("il2cpp_field_get_offset", "int32", ["pointer"]);
    },
    get fieldGetStaticValue() {
      return r("il2cpp_field_static_get_value", "void", ["pointer", "pointer"]);
    },
    get fieldGetType() {
      return r("il2cpp_field_get_type", "pointer", ["pointer"]);
    },
    get fieldSetStaticValue() {
      return r("il2cpp_field_static_set_value", "void", ["pointer", "pointer"]);
    },
    get free() {
      return r("il2cpp_free", "void", ["pointer"]);
    },
    get gcCollect() {
      return r("il2cpp_gc_collect", "void", ["int"]);
    },
    get gcCollectALittle() {
      return r("il2cpp_gc_collect_a_little", "void", []);
    },
    get gcDisable() {
      return r("il2cpp_gc_disable", "void", []);
    },
    get gcEnable() {
      return r("il2cpp_gc_enable", "void", []);
    },
    get gcGetHeapSize() {
      return r("il2cpp_gc_get_heap_size", "int64", []);
    },
    get gcGetMaxTimeSlice() {
      return r("il2cpp_gc_get_max_time_slice_ns", "int64", []);
    },
    get gcGetUsedSize() {
      return r("il2cpp_gc_get_used_size", "int64", []);
    },
    get gcHandleGetTarget() {
      return r("il2cpp_gchandle_get_target", "pointer", ["uint32"]);
    },
    get gcHandleFree() {
      return r("il2cpp_gchandle_free", "void", ["uint32"]);
    },
    get gcHandleNew() {
      return r("il2cpp_gchandle_new", "uint32", ["pointer", "bool"]);
    },
    get gcHandleNewWeakRef() {
      return r("il2cpp_gchandle_new_weakref", "uint32", ["pointer", "bool"]);
    },
    get gcIsDisabled() {
      return r("il2cpp_gc_is_disabled", "bool", []);
    },
    get gcIsIncremental() {
      return r("il2cpp_gc_is_incremental", "bool", []);
    },
    get gcSetMaxTimeSlice() {
      return r("il2cpp_gc_set_max_time_slice_ns", "void", ["int64"]);
    },
    get gcStartIncrementalCollection() {
      return r("il2cpp_gc_start_incremental_collection", "void", []);
    },
    get gcStartWorld() {
      return r("il2cpp_start_gc_world", "void", []);
    },
    get gcStopWorld() {
      return r("il2cpp_stop_gc_world", "void", []);
    },
    get getCorlib() {
      return r("il2cpp_get_corlib", "pointer", []);
    },
    get imageGetAssembly() {
      return r("il2cpp_image_get_assembly", "pointer", ["pointer"]);
    },
    get imageGetClass() {
      return r("il2cpp_image_get_class", "pointer", ["pointer", "uint"]);
    },
    get imageGetClassCount() {
      return r("il2cpp_image_get_class_count", "uint32", ["pointer"]);
    },
    get imageGetName() {
      return r("il2cpp_image_get_name", "pointer", ["pointer"]);
    },
    get initialize() {
      return r("il2cpp_init", "void", ["pointer"]);
    },
    get livenessAllocateStruct() {
      return r("il2cpp_unity_liveness_allocate_struct", "pointer", ["pointer", "int", "pointer", "pointer", "pointer"]);
    },
    get livenessCalculationBegin() {
      return r("il2cpp_unity_liveness_calculation_begin", "pointer", ["pointer", "int", "pointer", "pointer", "pointer", "pointer"]);
    },
    get livenessCalculationEnd() {
      return r("il2cpp_unity_liveness_calculation_end", "void", ["pointer"]);
    },
    get livenessCalculationFromStatics() {
      return r("il2cpp_unity_liveness_calculation_from_statics", "void", ["pointer"]);
    },
    get livenessFinalize() {
      return r("il2cpp_unity_liveness_finalize", "void", ["pointer"]);
    },
    get livenessFreeStruct() {
      return r("il2cpp_unity_liveness_free_struct", "void", ["pointer"]);
    },
    get memorySnapshotCapture() {
      return r("il2cpp_capture_memory_snapshot", "pointer", []);
    },
    get memorySnapshotFree() {
      return r("il2cpp_free_captured_memory_snapshot", "void", ["pointer"]);
    },
    get memorySnapshotGetClasses() {
      return r("il2cpp_memory_snapshot_get_classes", "pointer", ["pointer", "pointer"]);
    },
    get memorySnapshotGetObjects() {
      return r("il2cpp_memory_snapshot_get_objects", "pointer", ["pointer", "pointer"]);
    },
    get methodGetClass() {
      return r("il2cpp_method_get_class", "pointer", ["pointer"]);
    },
    get methodGetFlags() {
      return r("il2cpp_method_get_flags", "uint32", ["pointer", "pointer"]);
    },
    get methodGetName() {
      return r("il2cpp_method_get_name", "pointer", ["pointer"]);
    },
    get methodGetObject() {
      return r("il2cpp_method_get_object", "pointer", ["pointer", "pointer"]);
    },
    get methodGetParameterCount() {
      return r("il2cpp_method_get_param_count", "uint8", ["pointer"]);
    },
    get methodGetParameterName() {
      return r("il2cpp_method_get_param_name", "pointer", ["pointer", "uint32"]);
    },
    get methodGetParameters() {
      return r("il2cpp_method_get_parameters", "pointer", ["pointer", "pointer"]);
    },
    get methodGetParameterType() {
      return r("il2cpp_method_get_param", "pointer", ["pointer", "uint32"]);
    },
    get methodGetReturnType() {
      return r("il2cpp_method_get_return_type", "pointer", ["pointer"]);
    },
    get methodIsGeneric() {
      return r("il2cpp_method_is_generic", "bool", ["pointer"]);
    },
    get methodIsInflated() {
      return r("il2cpp_method_is_inflated", "bool", ["pointer"]);
    },
    get methodIsInstance() {
      return r("il2cpp_method_is_instance", "bool", ["pointer"]);
    },
    get monitorEnter() {
      return r("il2cpp_monitor_enter", "void", ["pointer"]);
    },
    get monitorExit() {
      return r("il2cpp_monitor_exit", "void", ["pointer"]);
    },
    get monitorPulse() {
      return r("il2cpp_monitor_pulse", "void", ["pointer"]);
    },
    get monitorPulseAll() {
      return r("il2cpp_monitor_pulse_all", "void", ["pointer"]);
    },
    get monitorTryEnter() {
      return r("il2cpp_monitor_try_enter", "bool", ["pointer", "uint32"]);
    },
    get monitorTryWait() {
      return r("il2cpp_monitor_try_wait", "bool", ["pointer", "uint32"]);
    },
    get monitorWait() {
      return r("il2cpp_monitor_wait", "void", ["pointer"]);
    },
    get objectGetClass() {
      return r("il2cpp_object_get_class", "pointer", ["pointer"]);
    },
    get objectGetVirtualMethod() {
      return r("il2cpp_object_get_virtual_method", "pointer", ["pointer", "pointer"]);
    },
    get objectInitialize() {
      return r("il2cpp_runtime_object_init_exception", "void", ["pointer", "pointer"]);
    },
    get objectNew() {
      return r("il2cpp_object_new", "pointer", ["pointer"]);
    },
    get objectGetSize() {
      return r("il2cpp_object_get_size", "uint32", ["pointer"]);
    },
    get objectUnbox() {
      return r("il2cpp_object_unbox", "pointer", ["pointer"]);
    },
    get resolveInternalCall() {
      return r("il2cpp_resolve_icall", "pointer", ["pointer"]);
    },
    get stringGetChars() {
      return r("il2cpp_string_chars", "pointer", ["pointer"]);
    },
    get stringGetLength() {
      return r("il2cpp_string_length", "int32", ["pointer"]);
    },
    get stringNew() {
      return r("il2cpp_string_new", "pointer", ["pointer"]);
    },
    get valueTypeBox() {
      return r("il2cpp_value_box", "pointer", ["pointer", "pointer"]);
    },
    get threadAttach() {
      return r("il2cpp_thread_attach", "pointer", ["pointer"]);
    },
    get threadDetach() {
      return r("il2cpp_thread_detach", "void", ["pointer"]);
    },
    get threadGetAttachedThreads() {
      return r("il2cpp_thread_get_all_attached_threads", "pointer", ["pointer"]);
    },
    get threadGetCurrent() {
      return r("il2cpp_thread_current", "pointer", []);
    },
    get threadIsVm() {
      return r("il2cpp_is_vm_thread", "bool", ["pointer"]);
    },
    get typeEquals() {
      return r("il2cpp_type_equals", "bool", ["pointer", "pointer"]);
    },
    get typeGetClass() {
      return r("il2cpp_class_from_type", "pointer", ["pointer"]);
    },
    get typeGetName() {
      return r("il2cpp_type_get_name", "pointer", ["pointer"]);
    },
    get typeGetObject() {
      return r("il2cpp_type_get_object", "pointer", ["pointer"]);
    },
    get typeGetTypeEnum() {
      return r("il2cpp_type_get_type", "int", ["pointer"]);
    }
  };
  decorate(Il2Cpp3.exports, lazy);
  getter(Il2Cpp3, "memorySnapshotExports", () => new CModule("#include <stdint.h>\n#include <string.h>\n\ntypedef struct Il2CppManagedMemorySnapshot Il2CppManagedMemorySnapshot;\ntypedef struct Il2CppMetadataType Il2CppMetadataType;\n\nstruct Il2CppManagedMemorySnapshot\n{\n  struct Il2CppManagedHeap\n  {\n    uint32_t section_count;\n    void * sections;\n  } heap;\n  struct Il2CppStacks\n  {\n    uint32_t stack_count;\n    void * stacks;\n  } stacks;\n  struct Il2CppMetadataSnapshot\n  {\n    uint32_t type_count;\n    Il2CppMetadataType * types;\n  } metadata_snapshot;\n  struct Il2CppGCHandles\n  {\n    uint32_t tracked_object_count;\n    void ** pointers_to_objects;\n  } gc_handles;\n  struct Il2CppRuntimeInformation\n  {\n    uint32_t pointer_size;\n    uint32_t object_header_size;\n    uint32_t array_header_size;\n    uint32_t array_bounds_offset_in_header;\n    uint32_t array_size_offset_in_header;\n    uint32_t allocation_granularity;\n  } runtime_information;\n  void * additional_user_information;\n};\n\nstruct Il2CppMetadataType\n{\n  uint32_t flags;\n  void * fields;\n  uint32_t field_count;\n  uint32_t statics_size;\n  uint8_t * statics;\n  uint32_t base_or_element_type_index;\n  char * name;\n  const char * assembly_name;\n  uint64_t type_info_address;\n  uint32_t size;\n};\n\nuintptr_t\nil2cpp_memory_snapshot_get_classes (\n    const Il2CppManagedMemorySnapshot * snapshot, Il2CppMetadataType ** iter)\n{\n  const int zero = 0;\n  const void * null = 0;\n\n  if (iter != NULL && snapshot->metadata_snapshot.type_count > zero)\n  {\n    if (*iter == null)\n    {\n      *iter = snapshot->metadata_snapshot.types;\n      return (uintptr_t) (*iter)->type_info_address;\n    }\n    else\n    {\n      Il2CppMetadataType * metadata_type = *iter + 1;\n\n      if (metadata_type < snapshot->metadata_snapshot.types +\n                              snapshot->metadata_snapshot.type_count)\n      {\n        *iter = metadata_type;\n        return (uintptr_t) (*iter)->type_info_address;\n      }\n    }\n  }\n  return 0;\n}\n\nvoid **\nil2cpp_memory_snapshot_get_objects (\n    const Il2CppManagedMemorySnapshot * snapshot, uint32_t * size)\n{\n  *size = snapshot->gc_handles.tracked_object_count;\n  return snapshot->gc_handles.pointers_to_objects;\n}\n"), lazy);
  function r(exportName, retType, argTypes) {
    const handle = Il2Cpp3.$config.exports?.[exportName]?.() ?? Il2Cpp3.module.findExportByName(exportName) ?? Il2Cpp3.memorySnapshotExports[exportName];
    const target = new NativeFunction(handle ?? NULL, retType, argTypes);
    return target.isNull() ? new Proxy(target, {
      get(value, name) {
        const property = value[name];
        return typeof property === "function" ? property.bind(value) : property;
      },
      apply() {
        if (handle == null) {
          raise(`couldn't resolve export ${exportName}`);
        } else if (handle.isNull()) {
          raise(`export ${exportName} points to NULL IL2CPP library has likely been stripped, obfuscated, or customized`);
        }
      }
    }) : target;
  }
})(Il2Cpp2 || (Il2Cpp2 = {}));
var Il2Cpp2;
(function(Il2Cpp3) {
  function is(klass) {
    return (element) => {
      if (element instanceof Il2Cpp3.Class) {
        return klass.isAssignableFrom(element);
      } else {
        return klass.isAssignableFrom(element.class);
      }
    };
  }
  Il2Cpp3.is = is;
  function isExactly(klass) {
    return (element) => {
      if (element instanceof Il2Cpp3.Class) {
        return element.equals(klass);
      } else {
        return element.class.equals(klass);
      }
    };
  }
  Il2Cpp3.isExactly = isExactly;
})(Il2Cpp2 || (Il2Cpp2 = {}));
var Il2Cpp2;
(function(Il2Cpp3) {
  Il2Cpp3.gc = {
    /**
     * Gets the heap size in bytes.
     */
    get heapSize() {
      return Il2Cpp3.exports.gcGetHeapSize();
    },
    /**
     * Determines whether the garbage collector is enabled.
     */
    get isEnabled() {
      return !Il2Cpp3.exports.gcIsDisabled();
    },
    /**
     * Determines whether the garbage collector is incremental
     * ([source](https://docs.unity3d.com/Manual/performance-incremental-garbage-collection.html)).
     */
    get isIncremental() {
      return !!Il2Cpp3.exports.gcIsIncremental();
    },
    /**
     * Gets the number of nanoseconds the garbage collector can spend in a
     * collection step.
     */
    get maxTimeSlice() {
      return Il2Cpp3.exports.gcGetMaxTimeSlice();
    },
    /**
     * Gets the used heap size in bytes.
     */
    get usedHeapSize() {
      return Il2Cpp3.exports.gcGetUsedSize();
    },
    /**
     * Enables or disables the garbage collector.
     */
    set isEnabled(value) {
      value ? Il2Cpp3.exports.gcEnable() : Il2Cpp3.exports.gcDisable();
    },
    /**
     *  Sets the number of nanoseconds the garbage collector can spend in
     * a collection step.
     */
    set maxTimeSlice(nanoseconds) {
      Il2Cpp3.exports.gcSetMaxTimeSlice(nanoseconds);
    },
    /**
     * Returns the heap allocated objects of the specified class. \
     * This variant reads GC descriptors.
     */
    choose(klass) {
      const matches = [];
      const callback = (objects, size) => {
        for (let i = 0; i < size; i++) {
          matches.push(new Il2Cpp3.Object(objects.add(i * Process.pointerSize).readPointer()));
        }
      };
      const chooseCallback = new NativeCallback(callback, "void", ["pointer", "int", "pointer"]);
      if (Il2Cpp3.unityVersionIsBelow202120) {
        const onWorld = new NativeCallback(() => {
        }, "void", []);
        const state3 = Il2Cpp3.exports.livenessCalculationBegin(klass, 0, chooseCallback, NULL, onWorld, onWorld);
        Il2Cpp3.exports.livenessCalculationFromStatics(state3);
        Il2Cpp3.exports.livenessCalculationEnd(state3);
      } else {
        const realloc = (handle, size) => {
          if (!handle.isNull() && size.compare(0) == 0) {
            Il2Cpp3.free(handle);
            return NULL;
          } else {
            return Il2Cpp3.alloc(size);
          }
        };
        const reallocCallback = new NativeCallback(realloc, "pointer", ["pointer", "size_t", "pointer"]);
        this.stopWorld();
        const state3 = Il2Cpp3.exports.livenessAllocateStruct(klass, 0, chooseCallback, NULL, reallocCallback);
        Il2Cpp3.exports.livenessCalculationFromStatics(state3);
        Il2Cpp3.exports.livenessFinalize(state3);
        this.startWorld();
        Il2Cpp3.exports.livenessFreeStruct(state3);
      }
      return matches;
    },
    /**
     * Forces a garbage collection of the specified generation.
     */
    collect(generation) {
      Il2Cpp3.exports.gcCollect(generation < 0 ? 0 : generation > 2 ? 2 : generation);
    },
    /**
     * Forces a garbage collection.
     */
    collectALittle() {
      Il2Cpp3.exports.gcCollectALittle();
    },
    /**
     *  Resumes all the previously stopped threads.
     */
    startWorld() {
      return Il2Cpp3.exports.gcStartWorld();
    },
    /**
     * Performs an incremental garbage collection.
     */
    startIncrementalCollection() {
      return Il2Cpp3.exports.gcStartIncrementalCollection();
    },
    /**
     * Stops all threads which may access the garbage collected heap, other
     * than the caller.
     */
    stopWorld() {
      return Il2Cpp3.exports.gcStopWorld();
    }
  };
})(Il2Cpp2 || (Il2Cpp2 = {}));
var Android;
(function(Android2) {
  getter(Android2, "apiLevel", () => {
    const value = getProperty("ro.build.version.sdk");
    return value ? parseInt(value) : null;
  }, lazy);
  function getProperty(name) {
    const handle = Process.findModuleByName("libc.so")?.findExportByName("__system_property_get");
    if (handle) {
      const __system_property_get = new NativeFunction(handle, "void", ["pointer", "pointer"]);
      const value = Memory.alloc(92).writePointer(NULL);
      __system_property_get(Memory.allocUtf8String(name), value);
      return value.readCString() ?? void 0;
    }
  }
})(Android || (Android = {}));
function raise(message2) {
  const error = new Error(message2);
  error.name = "Il2CppError";
  error.stack = error.stack?.replace(/^(Il2Cpp)?Error/, "\x1B[0m\x1B[38;5;9mil2cpp\x1B[0m")?.replace(/\n    at (.+) \((.+):(.+)\)/, "\x1B[3m\x1B[2m")?.concat("\x1B[0m");
  throw error;
}
function warn(message2) {
  globalThis.console.log(`\x1B[38;5;11mil2cpp\x1B[0m: ${message2}`);
}
function ok(message2) {
  globalThis.console.log(`\x1B[38;5;10mil2cpp\x1B[0m: ${message2}`);
}
function inform(message2) {
  globalThis.console.log(`\x1B[38;5;12mil2cpp\x1B[0m: ${message2}`);
}
function decorate(target, decorator, descriptors = Object.getOwnPropertyDescriptors(target)) {
  for (const key in descriptors) {
    descriptors[key] = decorator(target, key, descriptors[key]);
  }
  Object.defineProperties(target, descriptors);
  return target;
}
function getter(target, key, get, decorator) {
  globalThis.Object.defineProperty(target, key, decorator?.(target, key, { get, configurable: true }) ?? { get, configurable: true });
}
function cyrb53(str4) {
  let h1 = 3735928559;
  let h2 = 1103547991;
  for (let i = 0, ch; i < str4.length; i++) {
    ch = str4.charCodeAt(i);
    h1 = Math.imul(h1 ^ ch, 2654435761);
    h2 = Math.imul(h2 ^ ch, 1597334677);
  }
  h1 = Math.imul(h1 ^ h1 >>> 16, 2246822507);
  h1 ^= Math.imul(h2 ^ h2 >>> 13, 3266489909);
  h2 = Math.imul(h2 ^ h2 >>> 16, 2246822507);
  h2 ^= Math.imul(h1 ^ h1 >>> 13, 3266489909);
  return 4294967296 * (2097151 & h2) + (h1 >>> 0);
}
function exportsHash(module) {
  return cyrb53(module.enumerateExports().sort((a, b2) => a.name.localeCompare(b2.name)).map((_) => _.name + _.address.sub(module.base)).join(""));
}
function lazy(_, propertyKey, descriptor) {
  const getter2 = descriptor.get;
  if (!getter2) {
    throw new Error("@lazy can only be applied to getter accessors");
  }
  descriptor.get = function() {
    const value = getter2.call(this);
    Object.defineProperty(this, propertyKey, {
      value,
      configurable: descriptor.configurable,
      enumerable: descriptor.enumerable,
      writable: false
    });
    return value;
  };
  return descriptor;
}
var NativeStruct = class {
  handle;
  constructor(handleOrWrapper) {
    if (handleOrWrapper instanceof NativePointer) {
      this.handle = handleOrWrapper;
    } else {
      this.handle = handleOrWrapper.handle;
    }
  }
  equals(other) {
    return this.handle.equals(other.handle);
  }
  isNull() {
    return this.handle.isNull();
  }
  asNullable() {
    return this.isNull() ? null : this;
  }
};
function addFlippedEntries(obj) {
  return Object.keys(obj).reduce((obj2, key) => (obj2[obj2[key]] = key, obj2), obj);
}
NativePointer.prototype.offsetOf = function(condition, depth) {
  depth ??= 512;
  for (let i = 0; depth > 0 ? i < depth : i < -depth; i++) {
    if (condition(depth > 0 ? this.add(i) : this.sub(i))) {
      return i;
    }
  }
  return null;
};
function readNativeIterator(block) {
  const array = [];
  const iterator = Memory.alloc(Process.pointerSize);
  let handle = block(iterator);
  while (!handle.isNull()) {
    array.push(handle);
    handle = block(iterator);
  }
  return array;
}
function readNativeList(block) {
  const lengthPointer = Memory.alloc(Process.pointerSize);
  const startPointer = block(lengthPointer);
  if (startPointer.isNull()) {
    return [];
  }
  const array = new Array(lengthPointer.readInt());
  for (let i = 0; i < array.length; i++) {
    array[i] = startPointer.add(i * Process.pointerSize).readPointer();
  }
  return array;
}
function recycle(Class) {
  return new Proxy(Class, {
    cache: /* @__PURE__ */ new Map(),
    construct(Target, argArray) {
      const handle = argArray[0].toUInt32();
      if (!this.cache.has(handle)) {
        this.cache.set(handle, new Target(argArray[0]));
      }
      return this.cache.get(handle);
    }
  });
}
var UnityVersion;
(function(UnityVersion2) {
  const pattern = /(6\d{3}|20\d{2}|\d)\.(\d)\.(\d{1,2})(?:[abcfp]|rc){0,2}\d?/;
  function find(string) {
    return string?.match(pattern)?.[0];
  }
  UnityVersion2.find = find;
  function gte(a, b2) {
    return compare(a, b2) >= 0;
  }
  UnityVersion2.gte = gte;
  function lt(a, b2) {
    return compare(a, b2) < 0;
  }
  UnityVersion2.lt = lt;
  function compare(a, b2) {
    const aMatches = a.match(pattern);
    const bMatches = b2.match(pattern);
    for (let i = 1; i <= 3; i++) {
      const a2 = Number(aMatches?.[i] ?? -1);
      const b3 = Number(bMatches?.[i] ?? -1);
      if (a2 > b3)
        return 1;
      else if (a2 < b3)
        return -1;
    }
    return 0;
  }
})(UnityVersion || (UnityVersion = {}));
var Il2Cpp2;
(function(Il2Cpp3) {
  function alloc(size = Process.pointerSize) {
    return Il2Cpp3.exports.alloc(size);
  }
  Il2Cpp3.alloc = alloc;
  function free(pointer) {
    return Il2Cpp3.exports.free(pointer);
  }
  Il2Cpp3.free = free;
  function read2(pointer, type) {
    switch (type.enumValue) {
      case Il2Cpp3.Type.Enum.BOOLEAN:
        return !!pointer.readS8();
      case Il2Cpp3.Type.Enum.BYTE:
        return pointer.readS8();
      case Il2Cpp3.Type.Enum.UBYTE:
        return pointer.readU8();
      case Il2Cpp3.Type.Enum.SHORT:
        return pointer.readS16();
      case Il2Cpp3.Type.Enum.USHORT:
        return pointer.readU16();
      case Il2Cpp3.Type.Enum.INT:
        return pointer.readS32();
      case Il2Cpp3.Type.Enum.UINT:
        return pointer.readU32();
      case Il2Cpp3.Type.Enum.CHAR:
        return pointer.readU16();
      case Il2Cpp3.Type.Enum.LONG:
        return pointer.readS64();
      case Il2Cpp3.Type.Enum.ULONG:
        return pointer.readU64();
      case Il2Cpp3.Type.Enum.FLOAT:
        return pointer.readFloat();
      case Il2Cpp3.Type.Enum.DOUBLE:
        return pointer.readDouble();
      case Il2Cpp3.Type.Enum.NINT:
      case Il2Cpp3.Type.Enum.NUINT:
        return pointer.readPointer();
      case Il2Cpp3.Type.Enum.POINTER:
        return new Il2Cpp3.Pointer(pointer.readPointer(), type.class.baseType);
      case Il2Cpp3.Type.Enum.VALUE_TYPE:
        return new Il2Cpp3.ValueType(pointer, type);
      case Il2Cpp3.Type.Enum.OBJECT:
      case Il2Cpp3.Type.Enum.CLASS:
        return new Il2Cpp3.Object(pointer.readPointer());
      case Il2Cpp3.Type.Enum.GENERIC_INSTANCE:
        return type.class.isValueType ? new Il2Cpp3.ValueType(pointer, type) : new Il2Cpp3.Object(pointer.readPointer());
      case Il2Cpp3.Type.Enum.STRING:
        return new Il2Cpp3.String(pointer.readPointer());
      case Il2Cpp3.Type.Enum.ARRAY:
      case Il2Cpp3.Type.Enum.NARRAY:
        return new Il2Cpp3.Array(pointer.readPointer());
    }
    raise(`couldn't read the value from ${pointer} using an unhandled or unknown type ${type.name} (${type.enumValue}), please file an issue`);
  }
  Il2Cpp3.read = read2;
  function write(pointer, value, type) {
    switch (type.enumValue) {
      case Il2Cpp3.Type.Enum.BOOLEAN:
        return pointer.writeS8(+value);
      case Il2Cpp3.Type.Enum.BYTE:
        return pointer.writeS8(value);
      case Il2Cpp3.Type.Enum.UBYTE:
        return pointer.writeU8(value);
      case Il2Cpp3.Type.Enum.SHORT:
        return pointer.writeS16(value);
      case Il2Cpp3.Type.Enum.USHORT:
        return pointer.writeU16(value);
      case Il2Cpp3.Type.Enum.INT:
        return pointer.writeS32(value);
      case Il2Cpp3.Type.Enum.UINT:
        return pointer.writeU32(value);
      case Il2Cpp3.Type.Enum.CHAR:
        return pointer.writeU16(value);
      case Il2Cpp3.Type.Enum.LONG:
        return pointer.writeS64(value);
      case Il2Cpp3.Type.Enum.ULONG:
        return pointer.writeU64(value);
      case Il2Cpp3.Type.Enum.FLOAT:
        return pointer.writeFloat(value);
      case Il2Cpp3.Type.Enum.DOUBLE:
        return pointer.writeDouble(value);
      case Il2Cpp3.Type.Enum.NINT:
      case Il2Cpp3.Type.Enum.NUINT:
      case Il2Cpp3.Type.Enum.POINTER:
      case Il2Cpp3.Type.Enum.STRING:
      case Il2Cpp3.Type.Enum.ARRAY:
      case Il2Cpp3.Type.Enum.NARRAY:
        return pointer.writePointer(value);
      case Il2Cpp3.Type.Enum.VALUE_TYPE:
        return Memory.copy(pointer, value, type.class.valueTypeSize), pointer;
      case Il2Cpp3.Type.Enum.OBJECT:
      case Il2Cpp3.Type.Enum.CLASS:
      case Il2Cpp3.Type.Enum.GENERIC_INSTANCE:
        return value instanceof Il2Cpp3.ValueType ? (Memory.copy(pointer, value, type.class.valueTypeSize), pointer) : pointer.writePointer(value);
    }
    raise(`couldn't write value ${value} to ${pointer} using an unhandled or unknown type ${type.name} (${type.enumValue}), please file an issue`);
  }
  Il2Cpp3.write = write;
  function fromFridaValue(value, type) {
    if (globalThis.Array.isArray(value)) {
      const handle = Memory.alloc(type.class.valueTypeSize);
      const fields = type.class.fields.filter((_) => !_.isStatic);
      for (let i = 0; i < fields.length; i++) {
        const convertedValue = fromFridaValue(value[i], fields[i].type);
        write(handle.add(fields[i].offset).sub(Il2Cpp3.Object.headerSize), convertedValue, fields[i].type);
      }
      return new Il2Cpp3.ValueType(handle, type);
    } else if (value instanceof NativePointer) {
      if (type.isByReference) {
        return new Il2Cpp3.Reference(value, type);
      }
      switch (type.enumValue) {
        case Il2Cpp3.Type.Enum.POINTER:
          return new Il2Cpp3.Pointer(value, type.class.baseType);
        case Il2Cpp3.Type.Enum.STRING:
          return new Il2Cpp3.String(value);
        case Il2Cpp3.Type.Enum.CLASS:
        case Il2Cpp3.Type.Enum.GENERIC_INSTANCE:
        case Il2Cpp3.Type.Enum.OBJECT:
          return new Il2Cpp3.Object(value);
        case Il2Cpp3.Type.Enum.ARRAY:
        case Il2Cpp3.Type.Enum.NARRAY:
          return new Il2Cpp3.Array(value);
        default:
          return value;
      }
    } else if (type.enumValue == Il2Cpp3.Type.Enum.BOOLEAN) {
      return !!value;
    } else if (type.enumValue == Il2Cpp3.Type.Enum.VALUE_TYPE && type.class.isEnum) {
      return fromFridaValue([value], type);
    } else {
      return value;
    }
  }
  Il2Cpp3.fromFridaValue = fromFridaValue;
  function toFridaValue(value) {
    if (typeof value == "boolean") {
      return +value;
    } else if (value instanceof Il2Cpp3.ValueType) {
      if (value.type.class.isEnum) {
        return value.field("value__").value;
      } else {
        const _ = value.type.class.fields.filter((_2) => !_2.isStatic).map((_2) => toFridaValue(_2.bind(value).value));
        return _.length == 0 ? [0] : _;
      }
    } else {
      return value;
    }
  }
  Il2Cpp3.toFridaValue = toFridaValue;
})(Il2Cpp2 || (Il2Cpp2 = {}));
var Il2Cpp2;
(function(Il2Cpp3) {
  getter(Il2Cpp3, "module", () => {
    return tryModule() ?? raise("Could not find IL2CPP module");
  });
  async function initialize(blocking = false) {
    const module = tryModule() ?? await new Promise((resolve2) => {
      const [moduleName, fallbackModuleName] = getExpectedModuleNames();
      const timeout = setTimeout(() => {
        warn(`after 10 seconds, IL2CPP module '${moduleName}' has not been loaded yet, is the app running?`);
      }, 1e4);
      const moduleObserver = Process.attachModuleObserver({
        onAdded(module2) {
          if (module2.name == moduleName || fallbackModuleName && module2.name == fallbackModuleName) {
            clearTimeout(timeout);
            setImmediate(() => {
              resolve2(module2);
              moduleObserver.detach();
            });
          }
        }
      });
    });
    Reflect.defineProperty(Il2Cpp3, "module", { value: module });
    if (Il2Cpp3.exports.getCorlib().isNull()) {
      return await new Promise((resolve2) => {
        const timeout = setTimeout(() => {
          if (!Il2Cpp3.exports.getCorlib().isNull()) {
            warn(`resuming execution despite IL2CPP initialization not being captured in time, please open an issue as this is suboptimal`);
            interceptor.detach();
            resolve2(false);
          }
        }, 1e3);
        const interceptor = Interceptor.attach(Il2Cpp3.exports.initialize, {
          onEnter() {
            clearTimeout(timeout);
          },
          onLeave() {
            interceptor.detach();
            blocking ? resolve2(true) : setImmediate(() => resolve2(false));
          }
        });
      });
    }
    return false;
  }
  Il2Cpp3.initialize = initialize;
  function tryModule() {
    const [moduleName, fallback] = getExpectedModuleNames();
    return Process.findModuleByName(moduleName) ?? Process.findModuleByName(fallback ?? moduleName) ?? (Process.platform == "darwin" ? Process.findModuleByAddress(DebugSymbol.fromName("il2cpp_init").address) : void 0) ?? void 0;
  }
  function getExpectedModuleNames() {
    if (Il2Cpp3.$config.moduleName) {
      return [Il2Cpp3.$config.moduleName];
    }
    switch (Process.platform) {
      case "linux":
        return [Android.apiLevel ? "libil2cpp.so" : "GameAssembly.so"];
      case "windows":
        return ["GameAssembly.dll"];
      case "darwin":
        return ["UnityFramework", "GameAssembly.dylib"];
    }
    raise(`${Process.platform} is not supported yet`);
  }
})(Il2Cpp2 || (Il2Cpp2 = {}));
var Il2Cpp2;
(function(Il2Cpp3) {
  function nullable(valueOrNull, klass) {
    const actualClass = typeof valueOrNull == "boolean" ? Il2Cpp3.corlib.class("System.Boolean") : typeof valueOrNull == "number" ? klass ?? Il2Cpp3.corlib.class("System.Int32") : valueOrNull instanceof Int64 ? Il2Cpp3.corlib.class("System.Int64") : valueOrNull instanceof UInt64 ? Il2Cpp3.corlib.class("System.UInt64") : valueOrNull instanceof NativePointer ? klass ?? Il2Cpp3.corlib.class("System.IntPtr") : valueOrNull instanceof Il2Cpp3.ValueType ? valueOrNull.type.class : klass ?? raise(`A class must be specified when constructing a nullable for value '${valueOrNull}'`);
    if (actualClass.isValueType == false) {
      raise(`Cannot create nullable value type out of a reference type '${actualClass.type.name}'`);
    }
    const inflatedClass = Il2Cpp3.corlib.class("System.Nullable`1").inflate(actualClass);
    const struct = new Il2Cpp3.ValueType(Memory.alloc(inflatedClass.valueTypeSize), inflatedClass.type);
    (struct.tryField("hasValue") ?? struct.field("has_value")).value = valueOrNull != null;
    if (valueOrNull != null) {
      struct.field("value").value = valueOrNull;
    }
    return struct;
  }
  Il2Cpp3.nullable = nullable;
})(Il2Cpp2 || (Il2Cpp2 = {}));
var Il2Cpp2;
(function(Il2Cpp3) {
  async function perform(block, flag = "bind") {
    let attachedThread = null;
    try {
      const isInMainThread = await Il2Cpp3.initialize(flag == "main");
      if (flag == "main" && !isInMainThread) {
        return perform(() => Il2Cpp3.mainThread.schedule(block), "free");
      }
      if (Il2Cpp3.currentThread == null) {
        attachedThread = Il2Cpp3.domain.attach();
      }
      if (flag == "bind" && attachedThread != null) {
        Script.bindWeak(globalThis, () => attachedThread?.detach());
      }
      const result = block();
      return result instanceof Promise ? await result : result;
    } catch (error) {
      Script.nextTick((_) => {
        throw _;
      }, error);
      return Promise.reject(error);
    } finally {
      if (flag == "free" && attachedThread != null) {
        attachedThread.detach();
      }
    }
  }
  Il2Cpp3.perform = perform;
})(Il2Cpp2 || (Il2Cpp2 = {}));
var Il2Cpp2;
(function(Il2Cpp3) {
  class Tracer {
    /** @internal */
    #state = {
      depth: 0,
      buffer: [],
      history: /* @__PURE__ */ new Set(),
      flush: () => {
        if (this.#state.depth == 0) {
          const message2 = `
${this.#state.buffer.join("\n")}
`;
          if (this.#verbose) {
            inform(message2);
          } else {
            const hash = cyrb53(message2);
            if (!this.#state.history.has(hash)) {
              this.#state.history.add(hash);
              inform(message2);
            }
          }
          this.#state.buffer.length = 0;
        }
      }
    };
    /** @internal */
    #threadId = Il2Cpp3.mainThread.id;
    /** @internal */
    #verbose = false;
    /** @internal */
    #applier;
    /** @internal */
    #targets = [];
    /** @internal */
    #domain;
    /** @internal */
    #assemblies;
    /** @internal */
    #classes;
    /** @internal */
    #methods;
    /** @internal */
    #assemblyFilter;
    /** @internal */
    #classFilter;
    /** @internal */
    #methodFilter;
    /** @internal */
    #parameterFilter;
    constructor(applier) {
      this.#applier = applier;
    }
    /** */
    thread(thread) {
      this.#threadId = thread.id;
      return this;
    }
    /** Determines whether print duplicate logs. */
    verbose(value) {
      this.#verbose = value;
      return this;
    }
    /** Sets the application domain as the place where to find the target methods. */
    domain() {
      this.#domain = Il2Cpp3.domain;
      return this;
    }
    /** Sets the passed `assemblies` as the place where to find the target methods. */
    assemblies(...assemblies) {
      this.#assemblies = assemblies;
      return this;
    }
    /** Sets the passed `classes` as the place where to find the target methods. */
    classes(...classes5) {
      this.#classes = classes5;
      return this;
    }
    /** Sets the passed `methods` as the target methods. */
    methods(...methods5) {
      this.#methods = methods5;
      return this;
    }
    /** Filters the assemblies where to find the target methods. */
    filterAssemblies(filter) {
      this.#assemblyFilter = filter;
      return this;
    }
    /** Filters the classes where to find the target methods. */
    filterClasses(filter) {
      this.#classFilter = filter;
      return this;
    }
    /** Filters the target methods. */
    filterMethods(filter) {
      this.#methodFilter = filter;
      return this;
    }
    /** Filters the target methods. */
    filterParameters(filter) {
      this.#parameterFilter = filter;
      return this;
    }
    /** Commits the current changes by finding the target methods. */
    and() {
      const filterMethod = (method5) => {
        if (this.#parameterFilter == void 0) {
          this.#targets.push(method5);
          return;
        }
        for (const parameter of method5.parameters) {
          if (this.#parameterFilter(parameter)) {
            this.#targets.push(method5);
            break;
          }
        }
      };
      const filterMethods = (values) => {
        for (const method5 of values) {
          filterMethod(method5);
        }
      };
      const filterClass = (klass) => {
        if (this.#methodFilter == void 0) {
          filterMethods(klass.methods);
          return;
        }
        for (const method5 of klass.methods) {
          if (this.#methodFilter(method5)) {
            filterMethod(method5);
          }
        }
      };
      const filterClasses = (values) => {
        for (const klass of values) {
          filterClass(klass);
        }
      };
      const filterAssembly = (assembly) => {
        if (this.#classFilter == void 0) {
          filterClasses(assembly.image.classes);
          return;
        }
        for (const klass of assembly.image.classes) {
          if (this.#classFilter(klass)) {
            filterClass(klass);
          }
        }
      };
      const filterAssemblies = (assemblies) => {
        for (const assembly of assemblies) {
          filterAssembly(assembly);
        }
      };
      const filterDomain = (domain2) => {
        if (this.#assemblyFilter == void 0) {
          filterAssemblies(domain2.assemblies);
          return;
        }
        for (const assembly of domain2.assemblies) {
          if (this.#assemblyFilter(assembly)) {
            filterAssembly(assembly);
          }
        }
      };
      this.#methods ? filterMethods(this.#methods) : this.#classes ? filterClasses(this.#classes) : this.#assemblies ? filterAssemblies(this.#assemblies) : this.#domain ? filterDomain(this.#domain) : void 0;
      this.#assemblies = void 0;
      this.#classes = void 0;
      this.#methods = void 0;
      this.#assemblyFilter = void 0;
      this.#classFilter = void 0;
      this.#methodFilter = void 0;
      this.#parameterFilter = void 0;
      return this;
    }
    /** Starts tracing. */
    attach() {
      for (const target of this.#targets) {
        if (!target.virtualAddress.isNull()) {
          try {
            this.#applier(target, this.#state, this.#threadId);
          } catch (e) {
            switch (e.message) {
              case /unable to intercept function at \w+; please file a bug/.exec(e.message)?.input:
              case "already replaced this function":
                break;
              default:
                throw e;
            }
          }
        }
      }
    }
  }
  Il2Cpp3.Tracer = Tracer;
  function trace(parameters = false) {
    const applier = () => (method5, state3, threadId) => {
      const paddedVirtualAddress = method5.relativeVirtualAddress.toString(16).padStart(8, "0");
      Interceptor.attach(method5.virtualAddress, {
        onEnter() {
          if (this.threadId == threadId) {
            state3.buffer.push(`\x1B[2m0x${paddedVirtualAddress}\x1B[0m ${`\u2502 `.repeat(state3.depth++)}\u250C\u2500\x1B[35m${method5.class.type.name}::\x1B[1m${method5.name}\x1B[0m\x1B[0m`);
          }
        },
        onLeave() {
          if (this.threadId == threadId) {
            state3.buffer.push(`\x1B[2m0x${paddedVirtualAddress}\x1B[0m ${`\u2502 `.repeat(--state3.depth)}\u2514\u2500\x1B[33m${method5.class.type.name}::\x1B[1m${method5.name}\x1B[0m\x1B[0m`);
            state3.flush();
          }
        }
      });
    };
    const applierWithParameters = () => (method5, state3, threadId) => {
      const paddedVirtualAddress = method5.relativeVirtualAddress.toString(16).padStart(8, "0");
      const startIndex = +!method5.isStatic | +Il2Cpp3.unityVersionIsBelow201830;
      const callback = function(...args) {
        if (this.threadId == threadId) {
          const thisParameter = method5.isStatic ? void 0 : new Il2Cpp3.Parameter("this", -1, method5.class.type);
          const parameters2 = thisParameter ? [thisParameter].concat(method5.parameters) : method5.parameters;
          state3.buffer.push(`\x1B[2m0x${paddedVirtualAddress}\x1B[0m ${`\u2502 `.repeat(state3.depth++)}\u250C\u2500\x1B[35m${method5.class.type.name}::\x1B[1m${method5.name}\x1B[0m\x1B[0m(${parameters2.map((e) => `\x1B[32m${e.name}\x1B[0m = \x1B[31m${Il2Cpp3.fromFridaValue(args[e.position + startIndex], e.type)}\x1B[0m`).join(", ")})`);
        }
        const returnValue = method5.nativeFunction(...args);
        if (this.threadId == threadId) {
          state3.buffer.push(`\x1B[2m0x${paddedVirtualAddress}\x1B[0m ${`\u2502 `.repeat(--state3.depth)}\u2514\u2500\x1B[33m${method5.class.type.name}::\x1B[1m${method5.name}\x1B[0m\x1B[0m${returnValue == void 0 ? "" : ` = \x1B[36m${Il2Cpp3.fromFridaValue(returnValue, method5.returnType)}`}\x1B[0m`);
          state3.flush();
        }
        return returnValue;
      };
      method5.revert();
      const nativeCallback = new NativeCallback(callback, method5.returnType.fridaAlias, method5.fridaSignature);
      Interceptor.replace(method5.virtualAddress, nativeCallback);
    };
    return new Il2Cpp3.Tracer(parameters ? applierWithParameters() : applier());
  }
  Il2Cpp3.trace = trace;
  function backtrace(mode) {
    const methods5 = Il2Cpp3.domain.assemblies.flatMap((_) => _.image.classes.flatMap((_2) => _2.methods.filter((_3) => !_3.virtualAddress.isNull()))).sort((_, __) => _.virtualAddress.compare(__.virtualAddress));
    const searchInsert = (target) => {
      let left = 0;
      let right = methods5.length - 1;
      while (left <= right) {
        const pivot = Math.floor((left + right) / 2);
        const comparison = methods5[pivot].virtualAddress.compare(target);
        if (comparison == 0) {
          return methods5[pivot];
        } else if (comparison > 0) {
          right = pivot - 1;
        } else {
          left = pivot + 1;
        }
      }
      return methods5[right];
    };
    const applier = () => (method5, state3, threadId) => {
      Interceptor.attach(method5.virtualAddress, function() {
        if (this.threadId == threadId) {
          const handles = globalThis.Thread.backtrace(this.context, mode);
          handles.unshift(method5.virtualAddress);
          for (const handle of handles) {
            if (handle.compare(Il2Cpp3.module.base) > 0 && handle.compare(Il2Cpp3.module.base.add(Il2Cpp3.module.size)) < 0) {
              const method6 = searchInsert(handle);
              if (method6) {
                const offset = handle.sub(method6.virtualAddress);
                if (offset.compare(4095) < 0) {
                  state3.buffer.push(`\x1B[2m0x${method6.relativeVirtualAddress.toString(16).padStart(8, "0")}\x1B[0m\x1B[2m+0x${offset.toString(16).padStart(3, `0`)}\x1B[0m ${method6.class.type.name}::\x1B[1m${method6.name}\x1B[0m`);
                }
              }
            }
          }
          state3.flush();
        }
      });
    };
    return new Il2Cpp3.Tracer(applier());
  }
  Il2Cpp3.backtrace = backtrace;
})(Il2Cpp2 || (Il2Cpp2 = {}));
var Il2Cpp2;
(function(Il2Cpp3) {
  class Array2 extends NativeStruct {
    /** Gets the Il2CppArray struct size, possibly equal to `Process.pointerSize * 4`. */
    static get headerSize() {
      return Il2Cpp3.corlib.class("System.Array").instanceSize;
    }
    /** @internal Gets a pointer to the first element of the current array. */
    get elements() {
      const array2 = Il2Cpp3.string("vfsfitvnm").object.method("ToCharArray", 0).invoke();
      const offset = Memory.scanSync(array2.handle, 255, "76 00 66 00 73 00 66 00 69 00 74 00 76 00 6e 00 6d 00")[0]?.address?.sub(array2.handle) ?? raise("couldn't find the elements offset in the native array struct");
      getter(Il2Cpp3.Array.prototype, "elements", function() {
        return new Il2Cpp3.Pointer(this.handle.add(offset), this.elementType);
      }, lazy);
      return this.elements;
    }
    /** Gets the size of the object encompassed by the current array. */
    get elementSize() {
      return this.elementType.class.arrayElementSize;
    }
    /** Gets the type of the object encompassed by the current array. */
    get elementType() {
      return this.object.class.type.class.baseType;
    }
    /** Gets the total number of elements in all the dimensions of the current array. */
    get length() {
      return Il2Cpp3.exports.arrayGetLength(this);
    }
    /** Gets the encompassing object of the current array. */
    get object() {
      return new Il2Cpp3.Object(this);
    }
    /** Gets the element at the specified index of the current array. */
    get(index) {
      if (index < 0 || index >= this.length) {
        raise(`cannot get element at index ${index} as the array length is ${this.length}`);
      }
      return this.elements.get(index);
    }
    /** Sets the element at the specified index of the current array. */
    set(index, value) {
      if (index < 0 || index >= this.length) {
        raise(`cannot set element at index ${index} as the array length is ${this.length}`);
      }
      this.elements.set(index, value);
    }
    /** */
    toString() {
      return this.isNull() ? "null" : `[${this.elements.read(this.length, 0)}]`;
    }
    /** Iterable. */
    *[Symbol.iterator]() {
      for (let i = 0; i < this.length; i++) {
        yield this.elements.get(i);
      }
    }
  }
  __decorate([
    lazy
  ], Array2.prototype, "elementSize", null);
  __decorate([
    lazy
  ], Array2.prototype, "elementType", null);
  __decorate([
    lazy
  ], Array2.prototype, "length", null);
  __decorate([
    lazy
  ], Array2.prototype, "object", null);
  __decorate([
    lazy
  ], Array2, "headerSize", null);
  Il2Cpp3.Array = Array2;
  function array(klass, lengthOrElements) {
    const length = typeof lengthOrElements == "number" ? lengthOrElements : lengthOrElements.length;
    const array2 = new Il2Cpp3.Array(Il2Cpp3.exports.arrayNew(klass, length));
    if (globalThis.Array.isArray(lengthOrElements)) {
      array2.elements.write(lengthOrElements);
    }
    return array2;
  }
  Il2Cpp3.array = array;
})(Il2Cpp2 || (Il2Cpp2 = {}));
var Il2Cpp2;
(function(Il2Cpp3) {
  let Assembly = class Assembly extends NativeStruct {
    /** Gets the image of this assembly. */
    get image() {
      if (Il2Cpp3.exports.assemblyGetImage.isNull()) {
        const runtimeModule = this.object.tryMethod("GetType", 1)?.invoke(Il2Cpp3.string("<Module>"))?.asNullable()?.tryMethod("get_Module")?.invoke() ?? this.object.tryMethod("GetModules", 1)?.invoke(false)?.get(0) ?? raise(`couldn't find the runtime module object of assembly ${this.name}`);
        return new Il2Cpp3.Image(runtimeModule.field("_impl").value);
      }
      return new Il2Cpp3.Image(Il2Cpp3.exports.assemblyGetImage(this));
    }
    /** Gets the name of this assembly. */
    get name() {
      return this.image.name.replace(".dll", "");
    }
    /** Gets the encompassing object of the current assembly. */
    get object() {
      for (const _ of Il2Cpp3.domain.object.method("GetAssemblies", 1).invoke(false)) {
        if (_.field("_mono_assembly").value.equals(this)) {
          return _;
        }
      }
      raise("couldn't find the object of the native assembly struct");
    }
  };
  __decorate([
    lazy
  ], Assembly.prototype, "name", null);
  __decorate([
    lazy
  ], Assembly.prototype, "object", null);
  Assembly = __decorate([
    recycle
  ], Assembly);
  Il2Cpp3.Assembly = Assembly;
})(Il2Cpp2 || (Il2Cpp2 = {}));
var Il2Cpp2;
(function(Il2Cpp3) {
  let Class = class Class extends NativeStruct {
    /** Gets the actual size of the instance of the current class. */
    get actualInstanceSize() {
      const SystemString = Il2Cpp3.corlib.class("System.String");
      const offset = SystemString.handle.offsetOf((_) => _.readInt() == SystemString.instanceSize - 2) ?? raise("couldn't find the actual instance size offset in the native class struct");
      getter(Il2Cpp3.Class.prototype, "actualInstanceSize", function() {
        return this.handle.add(offset).readS32();
      }, lazy);
      return this.actualInstanceSize;
    }
    /** Gets the array class which encompass the current class. */
    get arrayClass() {
      return new Il2Cpp3.Class(Il2Cpp3.exports.classGetArrayClass(this, 1));
    }
    /** Gets the size of the object encompassed by the current array class. */
    get arrayElementSize() {
      return Il2Cpp3.exports.classGetArrayElementSize(this);
    }
    /** Gets the name of the assembly in which the current class is defined. */
    get assemblyName() {
      return Il2Cpp3.exports.classGetAssemblyName(this).readUtf8String().replace(".dll", "");
    }
    /** Gets the class that declares the current nested class. */
    get declaringClass() {
      return new Il2Cpp3.Class(Il2Cpp3.exports.classGetDeclaringType(this)).asNullable();
    }
    /** Gets the encompassed type of this array, reference, pointer or enum type. */
    get baseType() {
      return new Il2Cpp3.Type(Il2Cpp3.exports.classGetBaseType(this)).asNullable();
    }
    /** Gets the class of the object encompassed or referred to by the current array, pointer or reference class. */
    get elementClass() {
      return new Il2Cpp3.Class(Il2Cpp3.exports.classGetElementClass(this)).asNullable();
    }
    /** Gets the fields of the current class. */
    get fields() {
      return readNativeIterator((_) => Il2Cpp3.exports.classGetFields(this, _)).map((_) => new Il2Cpp3.Field(_));
    }
    /** Gets the flags of the current class. */
    get flags() {
      return Il2Cpp3.exports.classGetFlags(this);
    }
    /** Gets the full name (namespace + name) of the current class. */
    get fullName() {
      return this.namespace ? `${this.namespace}.${this.name}` : this.name;
    }
    /** Gets the generic class of the current class if the current class is inflated. */
    get genericClass() {
      const klass = this.image.tryClass(this.fullName)?.asNullable();
      return klass?.equals(this) ? null : klass ?? null;
    }
    /** Gets the generics parameters of this generic class. */
    get generics() {
      if (!this.isGeneric && !this.isInflated) {
        return [];
      }
      const types = this.type.object.method("GetGenericArguments").invoke();
      return globalThis.Array.from(types).map((_) => new Il2Cpp3.Class(Il2Cpp3.exports.classFromObject(_)));
    }
    /** Determines whether the GC has tracking references to the current class instances. */
    get hasReferences() {
      return !!Il2Cpp3.exports.classHasReferences(this);
    }
    /** Determines whether ther current class has a valid static constructor. */
    get hasStaticConstructor() {
      const staticConstructor = this.tryMethod(".cctor");
      return staticConstructor != null && !staticConstructor.virtualAddress.isNull();
    }
    /** Gets the image in which the current class is defined. */
    get image() {
      return new Il2Cpp3.Image(Il2Cpp3.exports.classGetImage(this));
    }
    /** Gets the size of the instance of the current class. */
    get instanceSize() {
      return Il2Cpp3.exports.classGetInstanceSize(this);
    }
    /** Determines whether the current class is abstract. */
    get isAbstract() {
      return !!Il2Cpp3.exports.classIsAbstract(this);
    }
    /** Determines whether the current class is blittable. */
    get isBlittable() {
      return !!Il2Cpp3.exports.classIsBlittable(this);
    }
    /** Determines whether the current class is an enumeration. */
    get isEnum() {
      return !!Il2Cpp3.exports.classIsEnum(this);
    }
    /** Determines whether the current class is a generic one. */
    get isGeneric() {
      return !!Il2Cpp3.exports.classIsGeneric(this);
    }
    /** Determines whether the current class is inflated. */
    get isInflated() {
      return !!Il2Cpp3.exports.classIsInflated(this);
    }
    /** Determines whether the current class is an interface. */
    get isInterface() {
      return !!Il2Cpp3.exports.classIsInterface(this);
    }
    /** Determines whether the current class is a struct. */
    get isStruct() {
      return this.isValueType && !this.isEnum;
    }
    /** Determines whether the current class is a value type. */
    get isValueType() {
      return !!Il2Cpp3.exports.classIsValueType(this);
    }
    /** Gets the interfaces implemented or inherited by the current class. */
    get interfaces() {
      return readNativeIterator((_) => Il2Cpp3.exports.classGetInterfaces(this, _)).map((_) => new Il2Cpp3.Class(_));
    }
    /** Gets the methods implemented by the current class. */
    get methods() {
      return readNativeIterator((_) => Il2Cpp3.exports.classGetMethods(this, _)).map((_) => new Il2Cpp3.Method(_));
    }
    /** Gets the name of the current class. */
    get name() {
      return Il2Cpp3.exports.classGetName(this).readUtf8String();
    }
    /** Gets the namespace of the current class. */
    get namespace() {
      return Il2Cpp3.exports.classGetNamespace(this).readUtf8String() || void 0;
    }
    /** Gets the classes nested inside the current class. */
    get nestedClasses() {
      return readNativeIterator((_) => Il2Cpp3.exports.classGetNestedClasses(this, _)).map((_) => new Il2Cpp3.Class(_));
    }
    /** Gets the class from which the current class directly inherits. */
    get parent() {
      return new Il2Cpp3.Class(Il2Cpp3.exports.classGetParent(this)).asNullable();
    }
    /** Gets the pointer class of the current class. */
    get pointerClass() {
      return new Il2Cpp3.Class(Il2Cpp3.exports.classFromObject(this.type.object.method("MakePointerType").invoke()));
    }
    /** Gets the rank (number of dimensions) of the current array class. */
    get rank() {
      let rank = 0;
      const name = this.name;
      for (let i = this.name.length - 1; i > 0; i--) {
        const c = name[i];
        if (c == "]")
          rank++;
        else if (c == "[" || rank == 0)
          break;
        else if (c == ",")
          rank++;
        else
          break;
      }
      return rank;
    }
    /** Gets a pointer to the static fields of the current class. */
    get staticFieldsData() {
      return Il2Cpp3.exports.classGetStaticFieldData(this);
    }
    /** Gets the size of the instance - as a value type - of the current class. */
    get valueTypeSize() {
      return Il2Cpp3.exports.classGetValueTypeSize(this, NULL);
    }
    /** Gets the type of the current class. */
    get type() {
      return new Il2Cpp3.Type(Il2Cpp3.exports.classGetType(this));
    }
    /** Allocates a new object of the current class. */
    alloc() {
      return new Il2Cpp3.Object(Il2Cpp3.exports.objectNew(this));
    }
    /** Gets the field identified by the given name. */
    field(name) {
      return this.tryField(name) ?? raise(`couldn't find field ${name} in class ${this.type.name}`);
    }
    /** Gets the hierarchy of the current class. */
    *hierarchy(options2) {
      let klass = options2?.includeCurrent ?? true ? this : this.parent;
      while (klass) {
        yield klass;
        klass = klass.parent;
      }
    }
    /** Builds a generic instance of the current generic class. */
    inflate(...classes5) {
      if (!this.isGeneric) {
        raise(`cannot inflate class ${this.type.name} as it has no generic parameters`);
      }
      if (this.generics.length != classes5.length) {
        raise(`cannot inflate class ${this.type.name} as it needs ${this.generics.length} generic parameter(s), not ${classes5.length}`);
      }
      const types = classes5.map((_) => _.type.object);
      const typeArray = Il2Cpp3.array(Il2Cpp3.corlib.class("System.Type"), types);
      const inflatedType = this.type.object.method("MakeGenericType", 1).invoke(typeArray);
      return new Il2Cpp3.Class(Il2Cpp3.exports.classFromObject(inflatedType));
    }
    /** Calls the static constructor of the current class. */
    initialize() {
      Il2Cpp3.exports.classInitialize(this);
      return this;
    }
    /** Determines whether an instance of `other` class can be assigned to a variable of the current type. */
    isAssignableFrom(other) {
      return !!Il2Cpp3.exports.classIsAssignableFrom(this, other);
    }
    /** Determines whether the current class derives from `other` class. */
    isSubclassOf(other, checkInterfaces) {
      return !!Il2Cpp3.exports.classIsSubclassOf(this, other, +checkInterfaces);
    }
    /** Gets the method identified by the given name and parameter count. */
    method(name, parameterCount = -1) {
      return this.tryMethod(name, parameterCount) ?? raise(`couldn't find method ${name} in class ${this.type.name}`);
    }
    /** Gets the nested class with the given name. */
    nested(name) {
      return this.tryNested(name) ?? raise(`couldn't find nested class ${name} in class ${this.type.name}`);
    }
    /** Allocates a new object of the current class and calls its default constructor. */
    new() {
      const object = this.alloc();
      const exceptionArray = Memory.alloc(Process.pointerSize);
      Il2Cpp3.exports.objectInitialize(object, exceptionArray);
      const exception = exceptionArray.readPointer();
      if (!exception.isNull()) {
        raise(new Il2Cpp3.Object(exception).toString());
      }
      return object;
    }
    /** Gets the field with the given name. */
    tryField(name) {
      return new Il2Cpp3.Field(Il2Cpp3.exports.classGetFieldFromName(this, Memory.allocUtf8String(name))).asNullable();
    }
    /** Gets the method with the given name and parameter count. */
    tryMethod(name, parameterCount = -1) {
      return new Il2Cpp3.Method(Il2Cpp3.exports.classGetMethodFromName(this, Memory.allocUtf8String(name), parameterCount)).asNullable();
    }
    /** Gets the nested class with the given name. */
    tryNested(name) {
      return this.nestedClasses.find((_) => _.name == name);
    }
    /** */
    toString() {
      const inherited = [this.parent].concat(this.interfaces);
      return `// ${this.assemblyName}
${this.isEnum ? `enum` : this.isStruct ? `struct` : this.isInterface ? `interface` : `class`} ${this.type.name}${inherited ? ` : ${inherited.map((_) => _?.type.name).join(`, `)}` : ``}
{
    ${this.fields.join(`
    `)}
    ${this.methods.join(`
    `)}
}`;
    }
    /** Executes a callback for every defined class. */
    static enumerate(block) {
      const callback = new NativeCallback((_) => block(new Il2Cpp3.Class(_)), "void", ["pointer", "pointer"]);
      return Il2Cpp3.exports.classForEach(callback, NULL);
    }
  };
  __decorate([
    lazy
  ], Class.prototype, "arrayClass", null);
  __decorate([
    lazy
  ], Class.prototype, "arrayElementSize", null);
  __decorate([
    lazy
  ], Class.prototype, "assemblyName", null);
  __decorate([
    lazy
  ], Class.prototype, "declaringClass", null);
  __decorate([
    lazy
  ], Class.prototype, "baseType", null);
  __decorate([
    lazy
  ], Class.prototype, "elementClass", null);
  __decorate([
    lazy
  ], Class.prototype, "fields", null);
  __decorate([
    lazy
  ], Class.prototype, "flags", null);
  __decorate([
    lazy
  ], Class.prototype, "fullName", null);
  __decorate([
    lazy
  ], Class.prototype, "generics", null);
  __decorate([
    lazy
  ], Class.prototype, "hasReferences", null);
  __decorate([
    lazy
  ], Class.prototype, "hasStaticConstructor", null);
  __decorate([
    lazy
  ], Class.prototype, "image", null);
  __decorate([
    lazy
  ], Class.prototype, "instanceSize", null);
  __decorate([
    lazy
  ], Class.prototype, "isAbstract", null);
  __decorate([
    lazy
  ], Class.prototype, "isBlittable", null);
  __decorate([
    lazy
  ], Class.prototype, "isEnum", null);
  __decorate([
    lazy
  ], Class.prototype, "isGeneric", null);
  __decorate([
    lazy
  ], Class.prototype, "isInflated", null);
  __decorate([
    lazy
  ], Class.prototype, "isInterface", null);
  __decorate([
    lazy
  ], Class.prototype, "isValueType", null);
  __decorate([
    lazy
  ], Class.prototype, "interfaces", null);
  __decorate([
    lazy
  ], Class.prototype, "methods", null);
  __decorate([
    lazy
  ], Class.prototype, "name", null);
  __decorate([
    lazy
  ], Class.prototype, "namespace", null);
  __decorate([
    lazy
  ], Class.prototype, "nestedClasses", null);
  __decorate([
    lazy
  ], Class.prototype, "parent", null);
  __decorate([
    lazy
  ], Class.prototype, "pointerClass", null);
  __decorate([
    lazy
  ], Class.prototype, "rank", null);
  __decorate([
    lazy
  ], Class.prototype, "staticFieldsData", null);
  __decorate([
    lazy
  ], Class.prototype, "valueTypeSize", null);
  __decorate([
    lazy
  ], Class.prototype, "type", null);
  Class = __decorate([
    recycle
  ], Class);
  Il2Cpp3.Class = Class;
})(Il2Cpp2 || (Il2Cpp2 = {}));
var Il2Cpp2;
(function(Il2Cpp3) {
  function delegate(klass, block) {
    const SystemDelegate = Il2Cpp3.corlib.class("System.Delegate");
    const SystemMulticastDelegate = Il2Cpp3.corlib.class("System.MulticastDelegate");
    if (!SystemDelegate.isAssignableFrom(klass)) {
      raise(`cannot create a delegate for ${klass.type.name} as it's a non-delegate class`);
    }
    if (klass.equals(SystemDelegate) || klass.equals(SystemMulticastDelegate)) {
      raise(`cannot create a delegate for neither ${SystemDelegate.type.name} nor ${SystemMulticastDelegate.type.name}, use a subclass instead`);
    }
    const delegate2 = klass.alloc();
    const key = delegate2.handle.toString();
    const Invoke = delegate2.tryMethod("Invoke") ?? raise(`cannot create a delegate for ${klass.type.name}, there is no Invoke method`);
    delegate2.method(".ctor").invoke(delegate2, Invoke.handle);
    const callback = Invoke.wrap(block);
    delegate2.field("method_ptr").value = callback;
    delegate2.field("invoke_impl").value = callback;
    Il2Cpp3._callbacksToKeepAlive[key] = callback;
    return delegate2;
  }
  Il2Cpp3.delegate = delegate;
  Il2Cpp3._callbacksToKeepAlive = {};
})(Il2Cpp2 || (Il2Cpp2 = {}));
var Il2Cpp2;
(function(Il2Cpp3) {
  let Domain = class Domain extends NativeStruct {
    /** Gets the assemblies that have been loaded into the execution context of the application domain. */
    get assemblies() {
      let handles = readNativeList((_) => Il2Cpp3.exports.domainGetAssemblies(this, _));
      if (handles.length == 0) {
        const assemblyObjects = this.object.method("GetAssemblies").overload().invoke();
        handles = globalThis.Array.from(assemblyObjects).map((_) => _.field("_mono_assembly").value);
      }
      return handles.map((_) => new Il2Cpp3.Assembly(_));
    }
    /** Gets the encompassing object of the application domain. */
    get object() {
      return Il2Cpp3.corlib.class("System.AppDomain").method("get_CurrentDomain").invoke();
    }
    /** Opens and loads the assembly with the given name. */
    assembly(name) {
      return this.tryAssembly(name) ?? raise(`couldn't find assembly ${name}`);
    }
    /** Attached a new thread to the application domain. */
    attach() {
      return new Il2Cpp3.Thread(Il2Cpp3.exports.threadAttach(this));
    }
    /** Opens and loads the assembly with the given name. */
    tryAssembly(name) {
      return new Il2Cpp3.Assembly(Il2Cpp3.exports.domainGetAssemblyFromName(this, Memory.allocUtf8String(name))).asNullable();
    }
  };
  __decorate([
    lazy
  ], Domain.prototype, "assemblies", null);
  __decorate([
    lazy
  ], Domain.prototype, "object", null);
  Domain = __decorate([
    recycle
  ], Domain);
  Il2Cpp3.Domain = Domain;
  getter(Il2Cpp3, "domain", () => {
    return new Il2Cpp3.Domain(Il2Cpp3.exports.domainGet());
  }, lazy);
})(Il2Cpp2 || (Il2Cpp2 = {}));
var Il2Cpp2;
(function(Il2Cpp3) {
  class Field extends NativeStruct {
    /** Gets the class in which this field is defined. */
    get class() {
      return new Il2Cpp3.Class(Il2Cpp3.exports.fieldGetClass(this));
    }
    /** Gets the flags of the current field. */
    get flags() {
      return Il2Cpp3.exports.fieldGetFlags(this);
    }
    /** Determines whether this field value is known at compile time. */
    get isLiteral() {
      return (this.flags & 64) != 0;
    }
    /** Determines whether this field is static. */
    get isStatic() {
      return (this.flags & 16) != 0;
    }
    /** Determines whether this field is thread static. */
    get isThreadStatic() {
      const offset = Il2Cpp3.corlib.class("System.AppDomain").field("type_resolve_in_progress").offset;
      getter(Il2Cpp3.Field.prototype, "isThreadStatic", function() {
        return this.offset == offset;
      }, lazy);
      return this.isThreadStatic;
    }
    /** Gets the access modifier of this field. */
    get modifier() {
      switch (this.flags & 7) {
        case 1:
          return "private";
        case 2:
          return "private protected";
        case 3:
          return "internal";
        case 4:
          return "protected";
        case 5:
          return "protected internal";
        case 6:
          return "public";
      }
    }
    /** Gets the name of this field. */
    get name() {
      return Il2Cpp3.exports.fieldGetName(this).readUtf8String();
    }
    /** Gets the offset of this field, calculated as the difference with its owner virtual address. */
    get offset() {
      return Il2Cpp3.exports.fieldGetOffset(this);
    }
    /** Gets the type of this field. */
    get type() {
      return new Il2Cpp3.Type(Il2Cpp3.exports.fieldGetType(this));
    }
    /** Gets the value of this field. */
    get value() {
      if (!this.isStatic) {
        raise(`cannot access instance field ${this.class.type.name}::${this.name} from a class, use an object instead`);
      }
      const handle = Memory.alloc(Process.pointerSize);
      Il2Cpp3.exports.fieldGetStaticValue(this.handle, handle);
      return Il2Cpp3.read(handle, this.type);
    }
    /** Sets the value of this field. Thread static or literal values cannot be altered yet. */
    set value(value) {
      if (!this.isStatic) {
        raise(`cannot access instance field ${this.class.type.name}::${this.name} from a class, use an object instead`);
      }
      if (this.isThreadStatic || this.isLiteral) {
        raise(`cannot write the value of field ${this.name} as it's thread static or literal`);
      }
      const handle = (
        // pointer-like values should be passed as-is, but boxed
        // value types (primitives included) must be unboxed first
        value instanceof Il2Cpp3.Object && this.type.class.isValueType ? value.unbox() : value instanceof NativeStruct ? value.handle : value instanceof NativePointer ? value : Il2Cpp3.write(Memory.alloc(this.type.class.valueTypeSize), value, this.type)
      );
      Il2Cpp3.exports.fieldSetStaticValue(this.handle, handle);
    }
    /** */
    toString() {
      return `${this.isThreadStatic ? `[ThreadStatic] ` : ``}${this.isStatic ? `static ` : ``}${this.type.name} ${this.name}${this.isLiteral ? ` = ${this.type.class.isEnum ? Il2Cpp3.read(this.value.handle, this.type.class.baseType) : this.value}` : ``};${this.isThreadStatic || this.isLiteral ? `` : ` // 0x${this.offset.toString(16)}`}`;
    }
    /**
     * @internal
     * Binds the current field to a {@link Il2Cpp.Object} or a
     * {@link Il2Cpp.ValueType} (also known as *instances*), so that it is
     * possible to retrieve its value - see {@link Il2Cpp.Field.value} for
     * details. \
     * Binding a static field is forbidden.
     */
    bind(instance) {
      if (this.isStatic) {
        raise(`cannot bind static field ${this.class.type.name}::${this.name} to an instance`);
      }
      const offset = this.offset - (instance instanceof Il2Cpp3.ValueType ? Il2Cpp3.Object.headerSize : 0);
      return new Proxy(this, {
        get(target, property) {
          if (property == "value") {
            return Il2Cpp3.read(instance.handle.add(offset), target.type);
          }
          return Reflect.get(target, property);
        },
        set(target, property, value) {
          if (property == "value") {
            Il2Cpp3.write(instance.handle.add(offset), value, target.type);
            return true;
          }
          return Reflect.set(target, property, value);
        }
      });
    }
  }
  __decorate([
    lazy
  ], Field.prototype, "class", null);
  __decorate([
    lazy
  ], Field.prototype, "flags", null);
  __decorate([
    lazy
  ], Field.prototype, "isLiteral", null);
  __decorate([
    lazy
  ], Field.prototype, "isStatic", null);
  __decorate([
    lazy
  ], Field.prototype, "isThreadStatic", null);
  __decorate([
    lazy
  ], Field.prototype, "modifier", null);
  __decorate([
    lazy
  ], Field.prototype, "name", null);
  __decorate([
    lazy
  ], Field.prototype, "offset", null);
  __decorate([
    lazy
  ], Field.prototype, "type", null);
  Il2Cpp3.Field = Field;
})(Il2Cpp2 || (Il2Cpp2 = {}));
var Il2Cpp2;
(function(Il2Cpp3) {
  class GCHandle {
    handle;
    /** @internal */
    constructor(handle) {
      this.handle = handle;
    }
    /** Gets the object associated to this handle. */
    get target() {
      return new Il2Cpp3.Object(Il2Cpp3.exports.gcHandleGetTarget(this.handle)).asNullable();
    }
    /** Frees this handle. */
    free() {
      return Il2Cpp3.exports.gcHandleFree(this.handle);
    }
  }
  Il2Cpp3.GCHandle = GCHandle;
})(Il2Cpp2 || (Il2Cpp2 = {}));
var Il2Cpp2;
(function(Il2Cpp3) {
  let Image = class Image extends NativeStruct {
    /** Gets the assembly in which the current image is defined. */
    get assembly() {
      return new Il2Cpp3.Assembly(Il2Cpp3.exports.imageGetAssembly(this));
    }
    /** Gets the amount of classes defined in this image. */
    get classCount() {
      if (Il2Cpp3.unityVersionIsBelow201830) {
        return this.classes.length;
      } else {
        return Il2Cpp3.exports.imageGetClassCount(this);
      }
    }
    /** Gets the classes defined in this image. */
    get classes() {
      if (Il2Cpp3.unityVersionIsBelow201830) {
        const types = this.assembly.object.method("GetTypes").invoke(false);
        const classes5 = globalThis.Array.from(types, (_) => new Il2Cpp3.Class(Il2Cpp3.exports.classFromObject(_)));
        const Module2 = this.tryClass("<Module>");
        if (Module2) {
          classes5.unshift(Module2);
        }
        return classes5;
      } else {
        return globalThis.Array.from(globalThis.Array(this.classCount), (_, i) => new Il2Cpp3.Class(Il2Cpp3.exports.imageGetClass(this, i)));
      }
    }
    /** Gets the name of this image. */
    get name() {
      return Il2Cpp3.exports.imageGetName(this).readUtf8String();
    }
    /** Gets the class with the specified name defined in this image. */
    class(name) {
      return this.tryClass(name) ?? raise(`couldn't find class ${name} in assembly ${this.name}`);
    }
    /** Gets the class with the specified name defined in this image. */
    tryClass(name) {
      const dotIndex = name.lastIndexOf(".");
      const classNamespace = Memory.allocUtf8String(dotIndex == -1 ? "" : name.slice(0, dotIndex));
      const className = Memory.allocUtf8String(name.slice(dotIndex + 1));
      return new Il2Cpp3.Class(Il2Cpp3.exports.classFromName(this, classNamespace, className)).asNullable();
    }
  };
  __decorate([
    lazy
  ], Image.prototype, "assembly", null);
  __decorate([
    lazy
  ], Image.prototype, "classCount", null);
  __decorate([
    lazy
  ], Image.prototype, "classes", null);
  __decorate([
    lazy
  ], Image.prototype, "name", null);
  Image = __decorate([
    recycle
  ], Image);
  Il2Cpp3.Image = Image;
  getter(Il2Cpp3, "corlib", () => {
    return new Il2Cpp3.Image(Il2Cpp3.exports.getCorlib());
  }, lazy);
})(Il2Cpp2 || (Il2Cpp2 = {}));
var Il2Cpp2;
(function(Il2Cpp3) {
  class MemorySnapshot extends NativeStruct {
    /** Captures a memory snapshot. */
    static capture() {
      return new Il2Cpp3.MemorySnapshot();
    }
    /** Creates a memory snapshot with the given handle. */
    constructor(handle = Il2Cpp3.exports.memorySnapshotCapture()) {
      super(handle);
    }
    /** Gets any initialized class. */
    get classes() {
      return readNativeIterator((_) => Il2Cpp3.exports.memorySnapshotGetClasses(this, _)).map((_) => new Il2Cpp3.Class(_));
    }
    /** Gets the objects tracked by this memory snapshot. */
    get objects() {
      return readNativeList((_) => Il2Cpp3.exports.memorySnapshotGetObjects(this, _)).filter((_) => !_.isNull()).map((_) => new Il2Cpp3.Object(_));
    }
    /** Frees this memory snapshot. */
    free() {
      Il2Cpp3.exports.memorySnapshotFree(this);
    }
  }
  __decorate([
    lazy
  ], MemorySnapshot.prototype, "classes", null);
  __decorate([
    lazy
  ], MemorySnapshot.prototype, "objects", null);
  Il2Cpp3.MemorySnapshot = MemorySnapshot;
  function memorySnapshot(block) {
    const memorySnapshot2 = Il2Cpp3.MemorySnapshot.capture();
    const result = block(memorySnapshot2);
    memorySnapshot2.free();
    return result;
  }
  Il2Cpp3.memorySnapshot = memorySnapshot;
})(Il2Cpp2 || (Il2Cpp2 = {}));
var Il2Cpp2;
(function(Il2Cpp3) {
  class Method extends NativeStruct {
    /** Gets the class in which this method is defined. */
    get class() {
      return new Il2Cpp3.Class(Il2Cpp3.exports.methodGetClass(this));
    }
    /** Gets the flags of the current method. */
    get flags() {
      return Il2Cpp3.exports.methodGetFlags(this, NULL);
    }
    /** Gets the implementation flags of the current method. */
    get implementationFlags() {
      const implementationFlagsPointer = Memory.alloc(Process.pointerSize);
      Il2Cpp3.exports.methodGetFlags(this, implementationFlagsPointer);
      return implementationFlagsPointer.readU32();
    }
    /** */
    get fridaSignature() {
      const types = [];
      for (const parameter of this.parameters) {
        types.push(parameter.type.fridaAlias);
      }
      if (!this.isStatic || Il2Cpp3.unityVersionIsBelow201830) {
        types.unshift("pointer");
      }
      if (this.isInflated) {
        types.push("pointer");
      }
      return types;
    }
    /** Gets the generic parameters of this generic method. */
    get generics() {
      if (!this.isGeneric) {
        return [];
      }
      const types = this.object.method("GetGenericArguments").invoke();
      return globalThis.Array.from(types).map((_) => new Il2Cpp3.Class(Il2Cpp3.exports.classFromObject(_)));
    }
    /** Determines whether this method is external. */
    get isExternal() {
      return (this.implementationFlags & 4096) != 0;
    }
    /** Determines whether this method is generic. */
    get isGeneric() {
      return !!Il2Cpp3.exports.methodIsGeneric(this);
    }
    /** Determines whether this method is inflated (generic with a concrete type parameter). */
    get isInflated() {
      return !!Il2Cpp3.exports.methodIsInflated(this);
    }
    /** Determines whether this method is static. */
    get isStatic() {
      return !Il2Cpp3.exports.methodIsInstance(this);
    }
    /** Determines whether this method is synchronized. */
    get isSynchronized() {
      return (this.implementationFlags & 32) != 0;
    }
    /** Gets the access modifier of this method. */
    get modifier() {
      switch (this.flags & 7) {
        case 1:
          return "private";
        case 2:
          return "private protected";
        case 3:
          return "internal";
        case 4:
          return "protected";
        case 5:
          return "protected internal";
        case 6:
          return "public";
      }
    }
    /** Gets the name of this method. */
    get name() {
      return Il2Cpp3.exports.methodGetName(this).readUtf8String();
    }
    /** @internal */
    get nativeFunction() {
      return new NativeFunction(this.virtualAddress, this.returnType.fridaAlias, this.fridaSignature);
    }
    /** Gets the encompassing object of the current method. */
    get object() {
      return new Il2Cpp3.Object(Il2Cpp3.exports.methodGetObject(this, NULL));
    }
    /** Gets the amount of parameters of this method. */
    get parameterCount() {
      return Il2Cpp3.exports.methodGetParameterCount(this);
    }
    /** Gets the parameters of this method. */
    get parameters() {
      return globalThis.Array.from(globalThis.Array(this.parameterCount), (_, i) => {
        const parameterName = Il2Cpp3.exports.methodGetParameterName(this, i).readUtf8String();
        const parameterType = Il2Cpp3.exports.methodGetParameterType(this, i);
        return new Il2Cpp3.Parameter(parameterName, i, new Il2Cpp3.Type(parameterType));
      });
    }
    /** Gets the relative virtual address (RVA) of this method. */
    get relativeVirtualAddress() {
      return this.virtualAddress.sub(Il2Cpp3.module.base);
    }
    /** Gets the return type of this method. */
    get returnType() {
      return new Il2Cpp3.Type(Il2Cpp3.exports.methodGetReturnType(this));
    }
    /** Gets the virtual address (VA) of this method. */
    get virtualAddress() {
      const FilterTypeName = Il2Cpp3.corlib.class("System.Reflection.Module").initialize().field("FilterTypeName").value;
      const FilterTypeNameMethodPointer = FilterTypeName.field("method_ptr").value;
      const FilterTypeNameMethod = FilterTypeName.field("method").value;
      const offset = FilterTypeNameMethod.offsetOf((_) => _.readPointer().equals(FilterTypeNameMethodPointer)) ?? raise("couldn't find the virtual address offset in the native method struct");
      getter(Il2Cpp3.Method.prototype, "virtualAddress", function() {
        return this.handle.add(offset).readPointer();
      }, lazy);
      Il2Cpp3.corlib.class("System.Reflection.Module").method(".cctor").invoke();
      return this.virtualAddress;
    }
    /** Replaces the body of this method. */
    set implementation(block) {
      try {
        Interceptor.replace(this.virtualAddress, this.wrap(block));
      } catch (e) {
        switch (e.message) {
          case "access violation accessing 0x0":
            raise(`couldn't set implementation for method ${this.name} as it has a NULL virtual address`);
          case /unable to intercept function at \w+; please file a bug/.exec(e.message)?.input:
            warn(`couldn't set implementation for method ${this.name} as it may be a thunk`);
            break;
          case "already replaced this function":
            warn(`couldn't set implementation for method ${this.name} as it has already been replaced by a thunk`);
            break;
          default:
            throw e;
        }
      }
    }
    /** Creates a generic instance of the current generic method. */
    inflate(...classes5) {
      if (!this.isGeneric || this.generics.length != classes5.length) {
        for (const method5 of this.overloads()) {
          if (method5.isGeneric && method5.generics.length == classes5.length) {
            return method5.inflate(...classes5);
          }
        }
        raise(`could not find inflatable signature of method ${this.name} with ${classes5.length} generic parameter(s)`);
      }
      const types = classes5.map((_) => _.type.object);
      const typeArray = Il2Cpp3.array(Il2Cpp3.corlib.class("System.Type"), types);
      const inflatedMethodObject = this.object.method("MakeGenericMethod", 1).invoke(typeArray);
      return new Il2Cpp3.Method(inflatedMethodObject.field("mhandle").value);
    }
    /** Invokes this method. */
    invoke(...parameters) {
      if (!this.isStatic) {
        raise(`cannot invoke non-static method ${this.name} as it must be invoked throught a Il2Cpp.Object, not a Il2Cpp.Class`);
      }
      return this.invokeRaw(NULL, ...parameters);
    }
    /** @internal */
    invokeRaw(instance, ...parameters) {
      const allocatedParameters = parameters.map(Il2Cpp3.toFridaValue);
      if (!this.isStatic || Il2Cpp3.unityVersionIsBelow201830) {
        allocatedParameters.unshift(instance);
      }
      if (this.isInflated) {
        allocatedParameters.push(this.handle);
      }
      try {
        const returnValue = this.nativeFunction(...allocatedParameters);
        return Il2Cpp3.fromFridaValue(returnValue, this.returnType);
      } catch (e) {
        if (e == null) {
          raise("an unexpected native invocation exception occurred, this is due to parameter types mismatch");
        }
        switch (e.message) {
          case "bad argument count":
            raise(`couldn't invoke method ${this.name} as it needs ${this.parameterCount} parameter(s), not ${parameters.length}`);
          case "expected a pointer":
          case "expected number":
          case "expected array with fields":
            raise(`couldn't invoke method ${this.name} using incorrect parameter types`);
        }
        throw e;
      }
    }
    /** Gets the overloaded method with the given parameter types. */
    overload(...typeNamesOrClasses) {
      const method5 = this.tryOverload(...typeNamesOrClasses);
      return method5 ?? raise(`couldn't find overloaded method ${this.name}(${typeNamesOrClasses.map((_) => _ instanceof Il2Cpp3.Class ? _.type.name : _)})`);
    }
    /** @internal */
    *overloads() {
      for (const klass of this.class.hierarchy()) {
        for (const method5 of klass.methods) {
          if (this.name == method5.name) {
            yield method5;
          }
        }
      }
    }
    /** Gets the parameter with the given name. */
    parameter(name) {
      return this.tryParameter(name) ?? raise(`couldn't find parameter ${name} in method ${this.name}`);
    }
    /** Restore the original method implementation. */
    revert() {
      Interceptor.revert(this.virtualAddress);
      Interceptor.flush();
    }
    /** Gets the overloaded method with the given parameter types. */
    tryOverload(...typeNamesOrClasses) {
      const minScore = typeNamesOrClasses.length * 1;
      const maxScore = typeNamesOrClasses.length * 2;
      let candidate = void 0;
      loop: for (const method5 of this.overloads()) {
        if (method5.parameterCount != typeNamesOrClasses.length)
          continue;
        let score = 0;
        let i = 0;
        for (const parameter of method5.parameters) {
          const desiredTypeNameOrClass = typeNamesOrClasses[i];
          if (desiredTypeNameOrClass instanceof Il2Cpp3.Class) {
            if (parameter.type.is(desiredTypeNameOrClass.type)) {
              score += 2;
            } else if (parameter.type.class.isAssignableFrom(desiredTypeNameOrClass)) {
              score += 1;
            } else {
              continue loop;
            }
          } else if (parameter.type.name == desiredTypeNameOrClass) {
            score += 2;
          } else {
            continue loop;
          }
          i++;
        }
        if (score < minScore) {
          continue;
        } else if (score == maxScore) {
          return method5;
        } else if (candidate == void 0 || score > candidate[0]) {
          candidate = [score, method5];
        } else if (score == candidate[0]) {
          let i2 = 0;
          for (const parameter of candidate[1].parameters) {
            if (parameter.type.class.isAssignableFrom(method5.parameters[i2].type.class)) {
              candidate = [score, method5];
              continue loop;
            }
            i2++;
          }
        }
      }
      return candidate?.[1];
    }
    /** Gets the parameter with the given name. */
    tryParameter(name) {
      return this.parameters.find((_) => _.name == name);
    }
    /** */
    toString() {
      return `${this.isStatic ? `static ` : ``}${this.returnType.name} ${this.name}${this.generics.length > 0 ? `<${this.generics.map((_) => _.type.name).join(",")}>` : ""}(${this.parameters.join(`, `)});${this.virtualAddress.isNull() ? `` : ` // 0x${this.relativeVirtualAddress.toString(16).padStart(8, `0`)}`}`;
    }
    /**
     * @internal
     * Binds the current method to a {@link Il2Cpp.Object} or a
     * {@link Il2Cpp.ValueType} (also known as *instances*), so that it is
     * possible to invoke it - see {@link Il2Cpp.Method.invoke} for
     * details. \
     * Binding a static method is forbidden.
     */
    bind(instance) {
      if (this.isStatic) {
        raise(`cannot bind static method ${this.class.type.name}::${this.name} to an instance`);
      }
      return new Proxy(this, {
        get(target, property, receiver) {
          switch (property) {
            case "invoke":
              const handle = instance instanceof Il2Cpp3.ValueType ? target.class.isValueType ? instance.handle.sub(structMethodsRequireObjectInstances() ? Il2Cpp3.Object.headerSize : 0) : raise(`cannot invoke method ${target.class.type.name}::${target.name} against a value type, you must box it first`) : target.class.isValueType ? instance.handle.add(structMethodsRequireObjectInstances() ? 0 : Il2Cpp3.Object.headerSize) : instance.handle;
              return target.invokeRaw.bind(target, handle);
            case "overloads":
              return function* () {
                for (const method5 of target[property]()) {
                  if (!method5.isStatic) {
                    yield method5;
                  }
                }
              };
            case "inflate":
            case "overload":
            case "tryOverload":
              const member2 = Reflect.get(target, property).bind(receiver);
              return function(...args) {
                return member2(...args)?.bind(instance);
              };
          }
          return Reflect.get(target, property);
        }
      });
    }
    /** @internal */
    wrap(block) {
      const startIndex = +!this.isStatic | +Il2Cpp3.unityVersionIsBelow201830;
      return new NativeCallback((...args) => {
        const thisObject = this.isStatic ? this.class : this.class.isValueType ? new Il2Cpp3.ValueType(args[0].add(structMethodsRequireObjectInstances() ? Il2Cpp3.Object.headerSize : 0), this.class.type) : new Il2Cpp3.Object(args[0]);
        const parameters = this.parameters.map((_, i) => Il2Cpp3.fromFridaValue(args[i + startIndex], _.type));
        const result = block.call(thisObject, ...parameters);
        return Il2Cpp3.toFridaValue(result);
      }, this.returnType.fridaAlias, this.fridaSignature);
    }
  }
  __decorate([
    lazy
  ], Method.prototype, "class", null);
  __decorate([
    lazy
  ], Method.prototype, "flags", null);
  __decorate([
    lazy
  ], Method.prototype, "implementationFlags", null);
  __decorate([
    lazy
  ], Method.prototype, "fridaSignature", null);
  __decorate([
    lazy
  ], Method.prototype, "generics", null);
  __decorate([
    lazy
  ], Method.prototype, "isExternal", null);
  __decorate([
    lazy
  ], Method.prototype, "isGeneric", null);
  __decorate([
    lazy
  ], Method.prototype, "isInflated", null);
  __decorate([
    lazy
  ], Method.prototype, "isStatic", null);
  __decorate([
    lazy
  ], Method.prototype, "isSynchronized", null);
  __decorate([
    lazy
  ], Method.prototype, "modifier", null);
  __decorate([
    lazy
  ], Method.prototype, "name", null);
  __decorate([
    lazy
  ], Method.prototype, "nativeFunction", null);
  __decorate([
    lazy
  ], Method.prototype, "object", null);
  __decorate([
    lazy
  ], Method.prototype, "parameterCount", null);
  __decorate([
    lazy
  ], Method.prototype, "parameters", null);
  __decorate([
    lazy
  ], Method.prototype, "relativeVirtualAddress", null);
  __decorate([
    lazy
  ], Method.prototype, "returnType", null);
  Il2Cpp3.Method = Method;
  let structMethodsRequireObjectInstances = () => {
    const object = Il2Cpp3.corlib.class("System.Int64").alloc();
    object.field("m_value").value = 3735928559;
    const result = object.method("Equals", 1).overload(object.class).invokeRaw(object, 3735928559);
    return (structMethodsRequireObjectInstances = () => result)();
  };
})(Il2Cpp2 || (Il2Cpp2 = {}));
var Il2Cpp2;
(function(Il2Cpp3) {
  class Object2 extends NativeStruct {
    /** Gets the Il2CppObject struct size, possibly equal to `Process.pointerSize * 2`. */
    static get headerSize() {
      return Il2Cpp3.corlib.class("System.Object").instanceSize;
    }
    /**
     * Returns the same object, but having its parent class as class.
     * It basically is the C# `base` keyword, so that parent members can be
     * accessed.
     *
     * **Example** \
     * Consider the following classes:
     * ```csharp
     * class Foo
     * {
     *     int foo()
     *     {
     *          return 1;
     *     }
     * }
     * class Bar : Foo
     * {
     *     new int foo()
     *     {
     *          return 2;
     *     }
     * }
     * ```
     * then:
     * ```ts
     * const Bar: Il2Cpp.Class = ...;
     * const bar = Bar.new();
     *
     * console.log(bar.foo()); // 2
     * console.log(bar.base.foo()); // 1
     * ```
     */
    get base() {
      if (this.class.parent == null) {
        raise(`class ${this.class.type.name} has no parent`);
      }
      return new Proxy(this, {
        get(target, property, receiver) {
          if (property == "class") {
            return Reflect.get(target, property).parent;
          } else if (property == "base") {
            return Reflect.getOwnPropertyDescriptor(Il2Cpp3.Object.prototype, property).get.bind(receiver)();
          }
          return Reflect.get(target, property);
        }
      });
    }
    /** Gets the class of this object. */
    get class() {
      return new Il2Cpp3.Class(Il2Cpp3.exports.objectGetClass(this));
    }
    /** Returns a monitor for this object. */
    get monitor() {
      return new Il2Cpp3.Object.Monitor(this);
    }
    /** Gets the size of the current object. */
    get size() {
      return Il2Cpp3.exports.objectGetSize(this);
    }
    /** Gets the non-static field with the given name of the current class hierarchy. */
    field(name) {
      return this.tryField(name) ?? raise(`couldn't find non-static field ${name} in hierarchy of class ${this.class.type.name}`);
    }
    /** Gets the non-static method with the given name (and optionally parameter count) of the current class hierarchy. */
    method(name, parameterCount = -1) {
      return this.tryMethod(name, parameterCount) ?? raise(`couldn't find non-static method ${name} in hierarchy of class ${this.class.type.name}`);
    }
    /** Creates a reference to this object. */
    ref(pin) {
      return new Il2Cpp3.GCHandle(Il2Cpp3.exports.gcHandleNew(this, +pin));
    }
    /** Gets the correct virtual method from the given virtual method. */
    virtualMethod(method5) {
      return new Il2Cpp3.Method(Il2Cpp3.exports.objectGetVirtualMethod(this, method5)).bind(this);
    }
    /** Gets the non-static field with the given name of the current class hierarchy, if it exists. */
    tryField(name) {
      const field2 = this.class.tryField(name);
      if (field2?.isStatic) {
        for (const klass of this.class.hierarchy({ includeCurrent: false })) {
          for (const field3 of klass.fields) {
            if (field3.name == name && !field3.isStatic) {
              return field3.bind(this);
            }
          }
        }
        return void 0;
      }
      return field2?.bind(this);
    }
    /** Gets the non-static method with the given name (and optionally parameter count) of the current class hierarchy, if it exists. */
    tryMethod(name, parameterCount = -1) {
      const method5 = this.class.tryMethod(name, parameterCount);
      if (method5?.isStatic) {
        for (const klass of this.class.hierarchy()) {
          for (const method6 of klass.methods) {
            if (method6.name == name && !method6.isStatic && (parameterCount < 0 || method6.parameterCount == parameterCount)) {
              return method6.bind(this);
            }
          }
        }
        return void 0;
      }
      return method5?.bind(this);
    }
    /** */
    toString() {
      return this.isNull() ? "null" : this.method("ToString", 0).invoke().content ?? "null";
    }
    /** Unboxes the value type (either a primitive, a struct or an enum) out of this object. */
    unbox() {
      return this.class.isValueType ? new Il2Cpp3.ValueType(Il2Cpp3.exports.objectUnbox(this), this.class.type) : raise(`couldn't unbox instances of ${this.class.type.name} as they are not value types`);
    }
    /** Creates a weak reference to this object. */
    weakRef(trackResurrection) {
      return new Il2Cpp3.GCHandle(Il2Cpp3.exports.gcHandleNewWeakRef(this, +trackResurrection));
    }
  }
  __decorate([
    lazy
  ], Object2.prototype, "class", null);
  __decorate([
    lazy
  ], Object2.prototype, "size", null);
  __decorate([
    lazy
  ], Object2, "headerSize", null);
  Il2Cpp3.Object = Object2;
  (function(Object3) {
    class Monitor {
      handle;
      /** @internal */
      constructor(handle) {
        this.handle = handle;
      }
      /** Acquires an exclusive lock on the current object. */
      enter() {
        return Il2Cpp3.exports.monitorEnter(this.handle);
      }
      /** Release an exclusive lock on the current object. */
      exit() {
        return Il2Cpp3.exports.monitorExit(this.handle);
      }
      /** Notifies a thread in the waiting queue of a change in the locked object's state. */
      pulse() {
        return Il2Cpp3.exports.monitorPulse(this.handle);
      }
      /** Notifies all waiting threads of a change in the object's state. */
      pulseAll() {
        return Il2Cpp3.exports.monitorPulseAll(this.handle);
      }
      /** Attempts to acquire an exclusive lock on the current object. */
      tryEnter(timeout) {
        return !!Il2Cpp3.exports.monitorTryEnter(this.handle, timeout);
      }
      /** Releases the lock on an object and attempts to block the current thread until it reacquires the lock. */
      tryWait(timeout) {
        return !!Il2Cpp3.exports.monitorTryWait(this.handle, timeout);
      }
      /** Releases the lock on an object and blocks the current thread until it reacquires the lock. */
      wait() {
        return Il2Cpp3.exports.monitorWait(this.handle);
      }
    }
    Object3.Monitor = Monitor;
  })(Object2 = Il2Cpp3.Object || (Il2Cpp3.Object = {}));
})(Il2Cpp2 || (Il2Cpp2 = {}));
var Il2Cpp2;
(function(Il2Cpp3) {
  class Parameter {
    /** Name of this parameter. */
    name;
    /** Position of this parameter. */
    position;
    /** Type of this parameter. */
    type;
    constructor(name, position, type) {
      this.name = name;
      this.position = position;
      this.type = type;
    }
    /** */
    toString() {
      return `${this.type.name} ${this.name}`;
    }
  }
  Il2Cpp3.Parameter = Parameter;
})(Il2Cpp2 || (Il2Cpp2 = {}));
var Il2Cpp2;
(function(Il2Cpp3) {
  class Pointer extends NativeStruct {
    type;
    constructor(handle, type) {
      super(handle);
      this.type = type;
    }
    /** Gets the element at the given index. */
    get(index) {
      return Il2Cpp3.read(this.handle.add(index * this.type.class.arrayElementSize), this.type);
    }
    /** Reads the given amount of elements starting at the given offset. */
    read(length, offset = 0) {
      const values = new globalThis.Array(length);
      for (let i = 0; i < length; i++) {
        values[i] = this.get(i + offset);
      }
      return values;
    }
    /** Sets the given element at the given index */
    set(index, value) {
      Il2Cpp3.write(this.handle.add(index * this.type.class.arrayElementSize), value, this.type);
    }
    /** */
    toString() {
      return this.handle.toString();
    }
    /** Writes the given elements starting at the given index. */
    write(values, offset = 0) {
      for (let i = 0; i < values.length; i++) {
        this.set(i + offset, values[i]);
      }
    }
  }
  Il2Cpp3.Pointer = Pointer;
})(Il2Cpp2 || (Il2Cpp2 = {}));
var Il2Cpp2;
(function(Il2Cpp3) {
  class Reference extends NativeStruct {
    type;
    constructor(handle, type) {
      super(handle);
      this.type = type;
    }
    /** Gets the element referenced by the current reference. */
    get value() {
      return Il2Cpp3.read(this.handle, this.type);
    }
    /** Sets the element referenced by the current reference. */
    set value(value) {
      Il2Cpp3.write(this.handle, value, this.type);
    }
    /** */
    toString() {
      return this.isNull() ? "null" : `->${this.value}`;
    }
  }
  Il2Cpp3.Reference = Reference;
  function reference(value, type) {
    const handle = Memory.alloc(Process.pointerSize);
    switch (typeof value) {
      case "boolean":
        return new Il2Cpp3.Reference(handle.writeS8(+value), Il2Cpp3.corlib.class("System.Boolean").type);
      case "number":
        switch (type?.enumValue) {
          case Il2Cpp3.Type.Enum.UBYTE:
            return new Il2Cpp3.Reference(handle.writeU8(value), type);
          case Il2Cpp3.Type.Enum.BYTE:
            return new Il2Cpp3.Reference(handle.writeS8(value), type);
          case Il2Cpp3.Type.Enum.CHAR:
          case Il2Cpp3.Type.Enum.USHORT:
            return new Il2Cpp3.Reference(handle.writeU16(value), type);
          case Il2Cpp3.Type.Enum.SHORT:
            return new Il2Cpp3.Reference(handle.writeS16(value), type);
          case Il2Cpp3.Type.Enum.UINT:
            return new Il2Cpp3.Reference(handle.writeU32(value), type);
          case Il2Cpp3.Type.Enum.INT:
            return new Il2Cpp3.Reference(handle.writeS32(value), type);
          case Il2Cpp3.Type.Enum.ULONG:
            return new Il2Cpp3.Reference(handle.writeU64(value), type);
          case Il2Cpp3.Type.Enum.LONG:
            return new Il2Cpp3.Reference(handle.writeS64(value), type);
          case Il2Cpp3.Type.Enum.FLOAT:
            return new Il2Cpp3.Reference(handle.writeFloat(value), type);
          case Il2Cpp3.Type.Enum.DOUBLE:
            return new Il2Cpp3.Reference(handle.writeDouble(value), type);
        }
      case "object":
        if (value instanceof Il2Cpp3.ValueType || value instanceof Il2Cpp3.Pointer) {
          return new Il2Cpp3.Reference(value.handle, value.type);
        } else if (value instanceof Il2Cpp3.Object) {
          return new Il2Cpp3.Reference(handle.writePointer(value), value.class.type);
        } else if (value instanceof Il2Cpp3.String || value instanceof Il2Cpp3.Array) {
          return new Il2Cpp3.Reference(handle.writePointer(value), value.object.class.type);
        } else if (value instanceof NativePointer) {
          switch (type?.enumValue) {
            case Il2Cpp3.Type.Enum.NUINT:
            case Il2Cpp3.Type.Enum.NINT:
              return new Il2Cpp3.Reference(handle.writePointer(value), type);
          }
        } else if (value instanceof Int64) {
          return new Il2Cpp3.Reference(handle.writeS64(value), Il2Cpp3.corlib.class("System.Int64").type);
        } else if (value instanceof UInt64) {
          return new Il2Cpp3.Reference(handle.writeU64(value), Il2Cpp3.corlib.class("System.UInt64").type);
        }
      default:
        raise(`couldn't create a reference to ${value} using an unhandled type ${type?.name}`);
    }
  }
  Il2Cpp3.reference = reference;
})(Il2Cpp2 || (Il2Cpp2 = {}));
var Il2Cpp2;
(function(Il2Cpp3) {
  class String2 extends NativeStruct {
    /** Gets the content of this string. */
    get content() {
      return Il2Cpp3.exports.stringGetChars(this).readUtf16String(this.length);
    }
    /** @unsafe Sets the content of this string - it may write out of bounds! */
    set content(value) {
      const offset = Il2Cpp3.string("vfsfitvnm").handle.offsetOf((_) => _.readInt() == 9) ?? raise("couldn't find the length offset in the native string struct");
      globalThis.Object.defineProperty(Il2Cpp3.String.prototype, "content", {
        set(value2) {
          Il2Cpp3.exports.stringGetChars(this).writeUtf16String(value2 ?? "");
          this.handle.add(offset).writeS32(value2?.length ?? 0);
        }
      });
      this.content = value;
    }
    /** Gets the length of this string. */
    get length() {
      return Il2Cpp3.exports.stringGetLength(this);
    }
    /** Gets the encompassing object of the current string. */
    get object() {
      return new Il2Cpp3.Object(this);
    }
    /** */
    toString() {
      return this.isNull() ? "null" : `"${this.content}"`;
    }
  }
  Il2Cpp3.String = String2;
  function string(content) {
    return new Il2Cpp3.String(Il2Cpp3.exports.stringNew(Memory.allocUtf8String(content ?? "")));
  }
  Il2Cpp3.string = string;
})(Il2Cpp2 || (Il2Cpp2 = {}));
var Il2Cpp2;
(function(Il2Cpp3) {
  class Thread extends NativeStruct {
    /** Gets the native id of the current thread. */
    get id() {
      let get = function() {
        return this.internal.field("thread_id").value.toNumber();
      };
      if (Process.platform != "windows") {
        const currentThreadId = Process.getCurrentThreadId();
        const currentPosixThread = ptr(get.apply(Il2Cpp3.currentThread));
        const offset = currentPosixThread.offsetOf((_) => _.readS32() == currentThreadId, 1024) ?? raise(`couldn't find the offset for determining the kernel id of a posix thread`);
        const _get = get;
        get = function() {
          return ptr(_get.apply(this)).add(offset).readS32();
        };
      }
      getter(Il2Cpp3.Thread.prototype, "id", get, lazy);
      return this.id;
    }
    /** Gets the encompassing internal object (System.Threding.InternalThreead) of the current thread. */
    get internal() {
      return this.object.tryField("internal_thread")?.value ?? this.object;
    }
    /** Determines whether the current thread is the garbage collector finalizer one. */
    get isFinalizer() {
      return !Il2Cpp3.exports.threadIsVm(this);
    }
    /** Gets the managed id of the current thread. */
    get managedId() {
      return this.object.method("get_ManagedThreadId").invoke();
    }
    /** Gets the encompassing object of the current thread. */
    get object() {
      return new Il2Cpp3.Object(this);
    }
    /** @internal */
    get staticData() {
      return this.internal.field("static_data").value;
    }
    /** @internal */
    get synchronizationContext() {
      const get_ExecutionContext = this.object.tryMethod("GetMutableExecutionContext") ?? this.object.method("get_ExecutionContext");
      const executionContext = get_ExecutionContext.invoke();
      const synchronizationContext = executionContext.tryField("_syncContext")?.value ?? executionContext.tryMethod("get_SynchronizationContext")?.invoke() ?? this.tryLocalValue(Il2Cpp3.corlib.class("System.Threading.SynchronizationContext"));
      return synchronizationContext?.asNullable() ?? null;
    }
    /** Detaches the thread from the application domain. */
    detach() {
      return Il2Cpp3.exports.threadDetach(this);
    }
    /** Schedules a callback on the current thread. */
    schedule(block) {
      const Post = this.synchronizationContext?.tryMethod("Post");
      if (Post == null) {
        return Process.runOnThread(this.id, block);
      }
      return new Promise((resolve2) => {
        const delegate = Il2Cpp3.delegate(Il2Cpp3.corlib.class("System.Threading.SendOrPostCallback"), () => {
          const result = block();
          setImmediate(() => resolve2(result));
        });
        Script.bindWeak(globalThis, () => {
          delegate.field("method_ptr").value = delegate.field("invoke_impl").value = Il2Cpp3.exports.domainGet;
        });
        Post.invoke(delegate, NULL);
      });
    }
    /** @internal */
    tryLocalValue(klass) {
      for (let i = 0; i < 16; i++) {
        const base = this.staticData.add(i * Process.pointerSize).readPointer();
        if (!base.isNull()) {
          const object = new Il2Cpp3.Object(base.readPointer()).asNullable();
          if (object?.class?.isSubclassOf(klass, false)) {
            return object;
          }
        }
      }
    }
  }
  __decorate([
    lazy
  ], Thread.prototype, "internal", null);
  __decorate([
    lazy
  ], Thread.prototype, "isFinalizer", null);
  __decorate([
    lazy
  ], Thread.prototype, "managedId", null);
  __decorate([
    lazy
  ], Thread.prototype, "object", null);
  __decorate([
    lazy
  ], Thread.prototype, "staticData", null);
  __decorate([
    lazy
  ], Thread.prototype, "synchronizationContext", null);
  Il2Cpp3.Thread = Thread;
  getter(Il2Cpp3, "attachedThreads", () => {
    if (Il2Cpp3.exports.threadGetAttachedThreads.isNull()) {
      const currentThreadHandle = Il2Cpp3.currentThread?.handle ?? raise("Current thread is not attached to IL2CPP");
      const pattern = currentThreadHandle.toMatchPattern();
      const threads = [];
      for (const range of Process.enumerateRanges("rw-")) {
        if (range.file == void 0) {
          const matches = Memory.scanSync(range.base, range.size, pattern);
          if (matches.length == 1) {
            while (true) {
              const handle = matches[0].address.sub(matches[0].size * threads.length).readPointer();
              if (handle.isNull() || !handle.readPointer().equals(currentThreadHandle.readPointer())) {
                break;
              }
              threads.unshift(new Il2Cpp3.Thread(handle));
            }
            break;
          }
        }
      }
      return threads;
    }
    return readNativeList(Il2Cpp3.exports.threadGetAttachedThreads).map((_) => new Il2Cpp3.Thread(_));
  });
  getter(Il2Cpp3, "currentThread", () => {
    return new Il2Cpp3.Thread(Il2Cpp3.exports.threadGetCurrent()).asNullable();
  });
  getter(Il2Cpp3, "mainThread", () => {
    return Il2Cpp3.attachedThreads[0];
  });
})(Il2Cpp2 || (Il2Cpp2 = {}));
var Il2Cpp2;
(function(Il2Cpp3) {
  let Type = class Type extends NativeStruct {
    /** */
    static get Enum() {
      const _ = (_2, block = (_3) => _3) => block(Il2Cpp3.corlib.class(_2)).type.enumValue;
      const initial = {
        VOID: _("System.Void"),
        BOOLEAN: _("System.Boolean"),
        CHAR: _("System.Char"),
        BYTE: _("System.SByte"),
        UBYTE: _("System.Byte"),
        SHORT: _("System.Int16"),
        USHORT: _("System.UInt16"),
        INT: _("System.Int32"),
        UINT: _("System.UInt32"),
        LONG: _("System.Int64"),
        ULONG: _("System.UInt64"),
        NINT: _("System.IntPtr"),
        NUINT: _("System.UIntPtr"),
        FLOAT: _("System.Single"),
        DOUBLE: _("System.Double"),
        POINTER: _("System.IntPtr", (_2) => _2.field("m_value")),
        VALUE_TYPE: _("System.Decimal"),
        OBJECT: _("System.Object"),
        STRING: _("System.String"),
        CLASS: _("System.Array"),
        ARRAY: _("System.Void", (_2) => _2.arrayClass),
        NARRAY: _("System.Void", (_2) => new Il2Cpp3.Class(Il2Cpp3.exports.classGetArrayClass(_2, 2))),
        GENERIC_INSTANCE: _("System.Int32", (_2) => _2.interfaces.find((_3) => _3.name.endsWith("`1")))
      };
      Reflect.defineProperty(this, "Enum", { value: initial });
      return addFlippedEntries({
        ...initial,
        VAR: _("System.Action`1", (_2) => _2.generics[0]),
        MVAR: _("System.Array", (_2) => _2.method("AsReadOnly", 1).generics[0])
      });
    }
    /** Gets the class of this type. */
    get class() {
      return new Il2Cpp3.Class(Il2Cpp3.exports.typeGetClass(this));
    }
    /** */
    get fridaAlias() {
      function getValueTypeFields(type) {
        const instanceFields = type.class.fields.filter((_) => !_.isStatic);
        return instanceFields.length == 0 ? ["char"] : instanceFields.map((_) => _.type.fridaAlias);
      }
      if (this.isByReference) {
        return "pointer";
      }
      switch (this.enumValue) {
        case Il2Cpp3.Type.Enum.VOID:
          return "void";
        case Il2Cpp3.Type.Enum.BOOLEAN:
          return "bool";
        case Il2Cpp3.Type.Enum.CHAR:
          return "uchar";
        case Il2Cpp3.Type.Enum.BYTE:
          return "int8";
        case Il2Cpp3.Type.Enum.UBYTE:
          return "uint8";
        case Il2Cpp3.Type.Enum.SHORT:
          return "int16";
        case Il2Cpp3.Type.Enum.USHORT:
          return "uint16";
        case Il2Cpp3.Type.Enum.INT:
          return "int32";
        case Il2Cpp3.Type.Enum.UINT:
          return "uint32";
        case Il2Cpp3.Type.Enum.LONG:
          return "int64";
        case Il2Cpp3.Type.Enum.ULONG:
          return "uint64";
        case Il2Cpp3.Type.Enum.FLOAT:
          return "float";
        case Il2Cpp3.Type.Enum.DOUBLE:
          return "double";
        case Il2Cpp3.Type.Enum.NINT:
        case Il2Cpp3.Type.Enum.NUINT:
        case Il2Cpp3.Type.Enum.POINTER:
        case Il2Cpp3.Type.Enum.STRING:
        case Il2Cpp3.Type.Enum.ARRAY:
        case Il2Cpp3.Type.Enum.NARRAY:
          return "pointer";
        case Il2Cpp3.Type.Enum.VALUE_TYPE:
          return this.class.isEnum ? this.class.baseType.fridaAlias : getValueTypeFields(this);
        case Il2Cpp3.Type.Enum.CLASS:
        case Il2Cpp3.Type.Enum.OBJECT:
        case Il2Cpp3.Type.Enum.GENERIC_INSTANCE:
          return this.class.isStruct ? getValueTypeFields(this) : this.class.isEnum ? this.class.baseType.fridaAlias : "pointer";
        default:
          return "pointer";
      }
    }
    /** Determines whether this type is passed by reference. */
    get isByReference() {
      return this.name.endsWith("&");
    }
    /** Determines whether this type is primitive. */
    get isPrimitive() {
      switch (this.enumValue) {
        case Il2Cpp3.Type.Enum.BOOLEAN:
        case Il2Cpp3.Type.Enum.CHAR:
        case Il2Cpp3.Type.Enum.BYTE:
        case Il2Cpp3.Type.Enum.UBYTE:
        case Il2Cpp3.Type.Enum.SHORT:
        case Il2Cpp3.Type.Enum.USHORT:
        case Il2Cpp3.Type.Enum.INT:
        case Il2Cpp3.Type.Enum.UINT:
        case Il2Cpp3.Type.Enum.LONG:
        case Il2Cpp3.Type.Enum.ULONG:
        case Il2Cpp3.Type.Enum.FLOAT:
        case Il2Cpp3.Type.Enum.DOUBLE:
        case Il2Cpp3.Type.Enum.NINT:
        case Il2Cpp3.Type.Enum.NUINT:
          return true;
        default:
          return false;
      }
    }
    /** Gets the name of this type. */
    get name() {
      const handle = Il2Cpp3.exports.typeGetName(this);
      try {
        return handle.readUtf8String();
      } finally {
        Il2Cpp3.free(handle);
      }
    }
    /** Gets the encompassing object of the current type. */
    get object() {
      return new Il2Cpp3.Object(Il2Cpp3.exports.typeGetObject(this));
    }
    /** Gets the {@link Il2Cpp.Type.Enum} value of the current type. */
    get enumValue() {
      return Il2Cpp3.exports.typeGetTypeEnum(this);
    }
    is(other) {
      if (Il2Cpp3.exports.typeEquals.isNull()) {
        return this.object.method("Equals").invoke(other.object);
      }
      return !!Il2Cpp3.exports.typeEquals(this, other);
    }
    /** */
    toString() {
      return this.name;
    }
  };
  __decorate([
    lazy
  ], Type.prototype, "class", null);
  __decorate([
    lazy
  ], Type.prototype, "fridaAlias", null);
  __decorate([
    lazy
  ], Type.prototype, "isByReference", null);
  __decorate([
    lazy
  ], Type.prototype, "isPrimitive", null);
  __decorate([
    lazy
  ], Type.prototype, "name", null);
  __decorate([
    lazy
  ], Type.prototype, "object", null);
  __decorate([
    lazy
  ], Type.prototype, "enumValue", null);
  __decorate([
    lazy
  ], Type, "Enum", null);
  Type = __decorate([
    recycle
  ], Type);
  Il2Cpp3.Type = Type;
})(Il2Cpp2 || (Il2Cpp2 = {}));
var Il2Cpp2;
(function(Il2Cpp3) {
  class ValueType extends NativeStruct {
    type;
    constructor(handle, type) {
      super(handle);
      this.type = type;
    }
    /** Boxes the current value type in a object. */
    box() {
      return new Il2Cpp3.Object(Il2Cpp3.exports.valueTypeBox(this.type.class, this));
    }
    /** Gets the non-static field with the given name of the current class hierarchy. */
    field(name) {
      return this.tryField(name) ?? raise(`couldn't find non-static field ${name} in hierarchy of class ${this.type.name}`);
    }
    /** Gets the non-static method with the given name (and optionally parameter count) of the current class hierarchy. */
    method(name, parameterCount = -1) {
      return this.tryMethod(name, parameterCount) ?? raise(`couldn't find non-static method ${name} in hierarchy of class ${this.type.name}`);
    }
    /** Gets the non-static field with the given name of the current class hierarchy, if it exists. */
    tryField(name) {
      const field2 = this.type.class.tryField(name);
      if (field2?.isStatic) {
        for (const klass of this.type.class.hierarchy()) {
          for (const field3 of klass.fields) {
            if (field3.name == name && !field3.isStatic) {
              return field3.bind(this);
            }
          }
        }
        return void 0;
      }
      return field2?.bind(this);
    }
    /** Gets the non-static method with the given name (and optionally parameter count) of the current class hierarchy, if it exists. */
    tryMethod(name, parameterCount = -1) {
      const method5 = this.type.class.tryMethod(name, parameterCount);
      if (method5?.isStatic) {
        for (const klass of this.type.class.hierarchy()) {
          for (const method6 of klass.methods) {
            if (method6.name == name && !method6.isStatic && (parameterCount < 0 || method6.parameterCount == parameterCount)) {
              return method6.bind(this);
            }
          }
        }
        return void 0;
      }
      return method5?.bind(this);
    }
    /** */
    toString() {
      const ToString = this.method("ToString", 0);
      return this.isNull() ? "null" : (
        // If ToString is defined within a value type class, we can
        // avoid a boxing operation.
        ToString.class.isValueType ? ToString.invoke().content ?? "null" : this.box().toString() ?? "null"
      );
    }
  }
  Il2Cpp3.ValueType = ValueType;
})(Il2Cpp2 || (Il2Cpp2 = {}));
globalThis.Il2Cpp = Il2Cpp2;

// src/assist/control.ts
var KEYS = [
  "auto_win",
  "eat_enemy",
  "speed_3x",
  "zero_cost",
  "zero_deploy_cnt",
  "deploy_everywhere",
  "zero_cooldown",
  "unlimited_token",
  "no_sp",
  "withdraw_everything",
  "heal_everyone",
  "unlimited_ammo",
  "global_range",
  "anti_air",
  "true_aoe",
  "no_ban_card",
  "cloner_assist",
  "allow_dup_char",
  "auto_skill"
];
var SCRIPT_VERSION = "1";
var DEFAULT_POLL_MS = 2e3;
var startedAt = Date.now();
var URL_PATTERN = /^http:\/\/([^/:]+)(?::(\d+))?(\/.*)?$/;
var MAX_RESPONSE_BYTES = 65536;
var settings = {
  control_url: "",
  poll_ms: DEFAULT_POLL_MS,
  win_delay_s: 3,
  flags: Object.fromEntries(KEYS.map((key) => [key, false]))
};
var status = {
  stage: "",
  il2cpp: false,
  hooks: [],
  battle: void 0,
  wins: 0,
  lastWin: "",
  rev: -1,
  rva: "",
  err: ""
};
function isSupportedUrl(url) {
  return URL_PATTERN.test(url);
}
function parseUrl(url) {
  const match = URL_PATTERN.exec(url);
  if (match === null)
    throw new Error("unsupported control_url");
  return { host: match[1], port: match[2] ? parseInt(match[2], 10) : 80, base: (match[3] || "").replace(/\/$/, "") };
}
function applyState(state3) {
  for (const key of KEYS) {
    const value = state3[key];
    if (typeof value === "boolean")
      settings.flags[key] = value;
  }
  const delay = state3.win_delay_s;
  if (typeof delay === "number" && Number.isFinite(delay) && delay >= 0 && delay <= 600)
    settings.win_delay_s = delay;
  if (typeof state3.rev === "number" && Number.isInteger(state3.rev))
    status.rev = state3.rev;
}
function asciiBytes(text5) {
  return Array.from(text5, (ch) => ch.charCodeAt(0) & 255);
}
async function settledWithin(task, ms) {
  let timer;
  const expired = new Promise((resolve2) => {
    timer = setTimeout(() => resolve2(false), ms);
  });
  const result = await Promise.race([task.then(() => true, () => true), expired]);
  clearTimeout(timer);
  return result;
}
async function httpGet(url, path, timeoutMs, graceMs) {
  const target = parseUrl(url);
  const request = `GET ${target.base}${path} HTTP/1.0\r
Host: ${target.host}:${target.port}\r
Accept: application/json\r
Connection: close\r
\r
`;
  let connection = null;
  let timer;
  let abandoned = false;
  let closed = false;
  const release = () => {
    abandoned = true;
    const socket = connection;
    if (socket !== null && !closed) {
      closed = true;
      socket.close().catch(() => {
      });
    }
  };
  const exchange = (async () => {
    connection = await Socket.connect({ host: target.host, port: target.port });
    if (abandoned) {
      release();
      throw new Error("request abandoned");
    }
    await connection.output.writeAll(asciiBytes(request));
    let text5 = "";
    let total = 0;
    for (; ; ) {
      const chunk = await connection.input.read(4096);
      if (chunk.byteLength === 0)
        break;
      total += chunk.byteLength;
      if (total > MAX_RESPONSE_BYTES)
        throw new Error("response too large");
      text5 += String.fromCharCode(...new Uint8Array(chunk));
    }
    return text5;
  })();
  const timeout = new Promise((_, reject) => {
    timer = setTimeout(() => {
      release();
      reject(new Error(`timeout after ${timeoutMs} ms`));
    }, timeoutMs);
  });
  try {
    const text5 = await Promise.race([exchange, timeout]);
    const split = text5.indexOf("\r\n\r\n");
    const code = parseInt(text5.slice(9, 12), 10);
    if (split < 0 || code !== 200)
      throw new Error(`HTTP ${code || "?"}`);
    const body = JSON.parse(text5.slice(split + 4));
    if (typeof body !== "object" || body === null || Array.isArray(body))
      throw new Error("not a JSON object");
    return body;
  } finally {
    clearTimeout(timer);
    release();
    if (!await settledWithin(exchange, graceMs))
      throw new Error("socket still pending after close");
  }
}

// src/assist/autowin.ts
var firedFor = null;
var reportedFor = null;
var lastProbe = 0;
function bound(method5, controller) {
  return method5.bind(controller);
}
function maybeWin(api, handle, listener) {
  if (!settings.flags.auto_win) {
    const now = Date.now();
    if (now - lastProbe < 500)
      return;
    lastProbe = now;
  }
  const controller = new Il2Cpp.Object(handle);
  if (!bound(api.isPlaying, controller).invoke()) {
    status.battle = bound(api.isFinished, controller).invoke() ? "finished" : "loading";
    firedFor = null;
    return;
  }
  status.battle = "playing";
  if (!settings.flags.auto_win || firedFor !== null && handle.equals(firedFor))
    return;
  if (bound(api.isPausedOrNotPlaying, controller).invoke())
    return;
  const playTime = bound(api.realPlayTime, controller).invoke();
  if (playTime < settings.win_delay_s)
    return;
  firedFor = handle;
  const levelId = bound(api.levelId, controller).invoke();
  const level = levelId.isNull() ? "?" : levelId.content;
  bound(api.finishGame, controller).invoke(api.win, false, NULL);
  status.wins += 1;
  status.lastWin = `${level}@${playTime.toFixed(1)}s`;
  listener.won(String(level), playTime);
}
function installCoreHooks(listener) {
  const image = Il2Cpp.domain.assembly("Assembly-CSharp").image;
  const controllerClass = image.class("Torappu.Battle.BattleController");
  const api = {
    win: controllerClass.nested("GameResult").field("WIN").value,
    finishGame: controllerClass.method("FinishGame", 3),
    isPlaying: controllerClass.method("get_isPlaying", 0),
    isFinished: controllerClass.method("get_isFinished", 0),
    isPausedOrNotPlaying: controllerClass.method("get_isPausedOrNotPlaying", 0),
    realPlayTime: controllerClass.method("get_realPlayTime", 0),
    levelId: controllerClass.method("get_levelId", 0)
  };
  const update = controllerClass.method("Update", 0);
  const base = Il2Cpp.module.base;
  status.rva = `finish=${api.finishGame.virtualAddress.sub(base)},update=${update.virtualAddress.sub(base)}`;
  Interceptor.attach(update.virtualAddress, {
    onEnter(args) {
      this.controller = args[0];
    },
    onLeave() {
      try {
        maybeWin(api, this.controller, listener);
      } catch (error) {
        firedFor = this.controller;
        if (reportedFor === null || !reportedFor.equals(this.controller)) {
          reportedFor = this.controller;
          listener.failed(error);
        }
      }
    }
  });
  status.hooks.push("update");
  status.il2cpp = true;
  listener.ready();
}

// src/assist/features.ts
var globalRangeEnabled = false;
var antiAirEnabled = false;
var FEATURES = [
  {
    key: "eat_enemy",
    install() {
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Enemy").method("get_lifePointReduce").overload().implementation = function() {
        return 0;
      };
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.BattleController").method("ModifyLifePoint").overload("System.Int32", "Torappu.Battle.Entity", "Torappu.PlayerSide", "System.Boolean").implementation = function() {
        return false;
      };
    },
    revert() {
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Enemy").method("get_lifePointReduce").overload().revert();
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.BattleController").method("ModifyLifePoint").overload("System.Int32", "Torappu.Battle.Entity", "Torappu.PlayerSide", "System.Boolean").revert();
    }
  },
  {
    key: "speed_3x",
    install() {
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.UI.UITopBar").method("OnSpeedSwitcherClicked").overload().implementation = function() {
        const speedLevel = this.method("get_speedLevel").invoke();
        let nextSpeedLevel = speedLevel.field("value__").value + 1;
        nextSpeedLevel > 3 && (nextSpeedLevel = 1);
        speedLevel.field("value__").value = nextSpeedLevel;
        this.method("set_speedLevel").invoke(speedLevel);
      };
    },
    revert() {
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.UI.UITopBar").method("OnSpeedSwitcherClicked").overload().revert();
    }
  },
  {
    key: "zero_cost",
    install() {
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Deck").nested("Card").method("get_cost").overload().implementation = function() {
        return 0;
      };
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Deck").nested("TokenCard").method("get_cost").overload().implementation = function() {
        return 0;
      };
    },
    revert() {
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Deck").nested("Card").method("get_cost").overload().revert();
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Deck").nested("TokenCard").method("get_cost").overload().revert();
    }
  },
  {
    key: "zero_deploy_cnt",
    install() {
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Deck").nested("Card").method("get_dontOccupyDeployCnt").overload().implementation = function() {
        return true;
      };
    },
    revert() {
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Deck").nested("Card").method("get_dontOccupyDeployCnt").overload().revert();
    }
  },
  {
    key: "deploy_everywhere",
    install() {
      const buildableAll = Il2Cpp.domain.assembly("Torappu.Common").image.class("Torappu.BuildableType").field("ALL").value;
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Tile").method("get_buildableType").overload().implementation = function() {
        return buildableAll;
      };
    },
    revert() {
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Tile").method("get_buildableType").overload().revert();
    }
  },
  {
    key: "zero_cooldown",
    install() {
      const ready = Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Deck").nested("Card").nested("State").field("READY").value;
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Deck").nested("Card").method("get_state").overload().implementation = function() {
        return ready;
      };
    },
    revert() {
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Deck").nested("Card").method("get_state").overload().revert();
    }
  },
  {
    key: "unlimited_token",
    install() {
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Deck").nested("Card").method("get_remainingCnt").overload().implementation = function() {
        return 999;
      };
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Deck").nested("TokenCard").method("get_isMaxDeployed").overload().implementation = function() {
        return false;
      };
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Deck").nested("TokenCard").method("get_readyToSpawn").overload().implementation = function() {
        return true;
      };
      const obscuredInt = Il2Cpp.domain.assembly("ThirdPartyAssembly").image.class("CodeStage.AntiCheat.ObscuredTypes.ObscuredInt");
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Deck").nested("TokenCard").method("get_maxDeployCnt").overload().implementation = function() {
        const value = obscuredInt.alloc();
        value.method(".ctor").invoke(999);
        return value;
      };
      const queued = Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Deck").nested("Card").nested("CardPolicy").field("QUEUED").value;
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Deck").nested("TokenCard").method("get_cardPolicy").overload().implementation = function() {
        return queued;
      };
    },
    revert() {
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Deck").nested("Card").method("get_remainingCnt").overload().revert();
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Deck").nested("TokenCard").method("get_isMaxDeployed").overload().revert();
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Deck").nested("TokenCard").method("get_readyToSpawn").overload().revert();
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Deck").nested("TokenCard").method("get_maxDeployCnt").overload().revert();
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Deck").nested("TokenCard").method("get_cardPolicy").overload().revert();
    }
  },
  {
    key: "no_sp",
    install() {
      const ally = Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.SideType").field("ALLY").value;
      const fp = Il2Cpp.domain.assembly("Torappu.Common").image.class("Torappu.FP");
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Entity").method("get_sp").overload().implementation = function() {
        const side = this.method("get_side").invoke();
        return b(side, ally) ? fp.method("FromFloat").invoke(99999) : this.method("get_sp").invoke();
      };
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.BasicSkill").method("get_availableCnt").overload().implementation = function() {
        return 9;
      };
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.BasicSkill").method("get_isUsedUp").overload().implementation = function() {
        return false;
      };
    },
    revert() {
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Entity").method("get_sp").overload().revert();
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.BasicSkill").method("get_availableCnt").overload().revert();
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.BasicSkill").method("get_isUsedUp").overload().revert();
    }
  },
  {
    key: "withdraw_everything",
    install() {
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Character").method("get_withdrawable").overload().implementation = function() {
        return true;
      };
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Character").method("get_manuallyWithdrawable").overload().implementation = function() {
        return true;
      };
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Trap").method("get_withdrawable").overload().implementation = function() {
        return true;
      };
    },
    revert() {
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Character").method("get_withdrawable").overload().revert();
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Character").method("get_manuallyWithdrawable").overload().revert();
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Trap").method("get_withdrawable").overload().revert();
    }
  },
  {
    key: "heal_everyone",
    install() {
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Entity").method("get_isHealFree").overload().implementation = function() {
        return false;
      };
    },
    revert() {
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Entity").method("get_isHealFree").overload().revert();
    }
  },
  {
    key: "unlimited_ammo",
    install() {
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Abilities.AbilityEventCounter").method("get_maxCount").overload().implementation = function() {
        return 99999;
      };
    },
    revert() {
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Abilities.AbilityEventCounter").method("get_maxCount").overload().revert();
    }
  },
  {
    key: "global_range",
    install() {
      globalRangeEnabled = true;
      const ally = Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.SideType").field("ALLY").value;
      const vector2 = Il2Cpp.domain.assembly("UnityEngine.CoreModule").image.class("UnityEngine.Vector2");
      const autoLoadBoxRange = Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.AutoLoadBoxRange");
      const boxCollider2D = Il2Cpp.domain.assembly("UnityEngine.Physics2DModule").image.class("UnityEngine.BoxCollider2D");
      function isAlly(entity) {
        if (!entity.isNull()) {
          const side = entity.method("get_side").invoke();
          if (b(side, ally))
            return true;
        }
        return false;
      }
      function enlarge(colliders) {
        if (!colliders.isNull() && colliders.length) {
          const first = colliders.get(0);
          if (!first.isNull() && first.class.isSubclassOf(boxCollider2D, false)) {
            if (first.toString() === "null")
              return;
            const size = function() {
              const vector = vector2.alloc().unbox();
              vector.field("x").value = 1e3;
              vector.field("y").value = 1e3;
              return vector;
            }();
            try {
              first.method("set_size").invoke(size);
            } catch {
            }
          }
        }
      }
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.RangeSelector").method("Reset").overload("Torappu.Battle.Entity", "Torappu.Battle.Ability", "System.Func<Torappu.Battle.Entity,System.Boolean>").implementation = function(owner, ability, filter) {
        this.method("Reset").invoke(owner, ability, filter);
        if (isAlly(owner)) {
          const range = this.field("m_range").value;
          (function(value) {
            if (!value.isNull() && value.class.isSubclassOf(autoLoadBoxRange, false))
              for (const name of ["m_colliders", "m_originColliders", "m_allColliders"]) {
                const field2 = value.tryField(name);
                field2 && enlarge(field2.value);
              }
          })(range);
        }
      };
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.RangeSelector").method("OnAbilityExtendUpdated").overload("Torappu.FP").implementation = function(extend) {
        const owner = this.method("get_owner").invoke();
        isAlly(owner) || this.method("OnAbilityExtendUpdated").invoke(extend);
      };
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Abilities.AuraAbility").method("DoAttach").overload("Torappu.Battle.Entity").implementation = function(entity) {
        this.method("DoAttach").invoke(entity);
        if (isAlly(entity)) {
          const colliders = this.field("m_colliders").value;
          enlarge(colliders);
        }
      };
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.UI.UICharacterAttackRangeWidget").method("RenderAttackRange").overload("Torappu.UI.AttackRangeDescModel").implementation = function() {
      };
      G();
    },
    revert() {
      globalRangeEnabled = false;
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.RangeSelector").method("Reset").overload("Torappu.Battle.Entity", "Torappu.Battle.Ability", "System.Func<Torappu.Battle.Entity,System.Boolean>").revert();
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.RangeSelector").method("OnAbilityExtendUpdated").overload("Torappu.FP").revert();
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Abilities.AuraAbility").method("DoAttach").overload("Torappu.Battle.Entity").revert();
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.UI.UICharacterAttackRangeWidget").method("RenderAttackRange").overload("Torappu.UI.AttackRangeDescModel").revert();
      $();
    }
  },
  {
    key: "anti_air",
    install() {
      antiAirEnabled = true;
      const ally = Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.SideType").field("ALLY").value;
      function isAlly(entity) {
        if (!entity.isNull()) {
          const side = entity.method("get_side").invoke();
          if (b(side, ally))
            return true;
        }
        return false;
      }
      const motionAll = Il2Cpp.domain.assembly("Torappu.Common").image.class("Torappu.MotionMask").field("ALL").value;
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.AdvancedSelector").method("get_targetMotion").overload().implementation = function() {
        const owner = this.method("get_owner").invoke();
        return isAlly(owner) ? motionAll : this.method("get_targetMotion").invoke();
      };
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.RandomSelector").method("get_targetMotion").overload().implementation = function() {
        const owner = this.method("get_owner").invoke();
        return isAlly(owner) ? motionAll : this.method("get_targetMotion").invoke();
      };
      G();
    },
    revert() {
      antiAirEnabled = false;
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.AdvancedSelector").method("get_targetMotion").overload().revert();
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.RandomSelector").method("get_targetMotion").overload().revert();
      $();
    }
  },
  {
    key: "true_aoe",
    install() {
      const ally = Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.SideType").field("ALLY").value;
      function isAlly(entity) {
        if (!entity.isNull()) {
          const side = entity.method("get_side").invoke();
          if (b(side, ally))
            return true;
        }
        return false;
      }
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.AdvancedSelector").method("get_maxTargetNum").overload().implementation = function() {
        const owner = this.method("get_owner").invoke();
        return isAlly(owner) ? 128 : this.method("get_maxTargetNum").invoke();
      };
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.BattleUtil").method("LimitMaxNumToBlockCnt").overload("System.Int32", "System.Int32", "System.Boolean").implementation = function() {
        return 128;
      };
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.RandomSelector").method("OnPostFilter").overload("System.Collections.Generic.List<Torappu.Battle.Entity>").implementation = function(entities) {
        const owner = this.method("get_owner").invoke();
        isAlly(owner) || this.method("OnPostFilter").invoke(entities);
      };
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.ParallelGroupSelector").method("OnPostFilter").overload("System.Collections.Generic.List<Torappu.Battle.Entity>").implementation = function(entities) {
        const owner = this.method("get_owner").invoke();
        isAlly(owner) || this.method("OnPostFilter").invoke(entities);
      };
      const character = Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Character");
      const advancedSelector = Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.AdvancedSelector");
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.AbilityStandard").method("OnAttached").overload().implementation = function() {
        this.method("OnAttached").invoke();
        const owner = this.method("get_owner").invoke();
        if (isAlly(owner)) {
          const selector = this.field("_selector").value;
          if (selector.isNull() && owner.class.isSubclassOf(character, false))
            try {
              const modeSelector = owner.method("GetCurrentModeSelector").invoke();
              !modeSelector.isNull() && modeSelector.class.isSubclassOf(advancedSelector, false) && (this.field("_selector").value = modeSelector);
            } catch {
            }
        }
      };
    },
    revert() {
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.AdvancedSelector").method("get_maxTargetNum").overload().revert();
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.BattleUtil").method("LimitMaxNumToBlockCnt").overload("System.Int32", "System.Int32", "System.Boolean").revert();
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.RandomSelector").method("OnPostFilter").overload("System.Collections.Generic.List<Torappu.Battle.Entity>").revert();
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.ParallelGroupSelector").method("OnPostFilter").overload("System.Collections.Generic.List<Torappu.Battle.Entity>").revert();
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.AbilityStandard").method("OnAttached").overload().revert();
    }
  },
  {
    key: "no_ban_card",
    install() {
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Deck").nested("Card").method("get_isAvailable").overload().implementation = function() {
        return true;
      };
    },
    revert() {
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Deck").nested("Card").method("get_isAvailable").overload().revert();
    }
  },
  {
    key: "cloner_assist",
    install() {
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.UI.Squad.SquadFriendAssistStateBean").method("CheckIfContainedInCurSquad").overload("System.String").implementation = function() {
        return false;
      };
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.UI.Squad.SquadHomeState").method("_CheckIfStartBattleValid").overload().implementation = function() {
        return true;
      };
    },
    revert() {
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.UI.Squad.SquadFriendAssistStateBean").method("CheckIfContainedInCurSquad").overload("System.String").revert();
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.UI.Squad.SquadHomeState").method("_CheckIfStartBattleValid").overload().revert();
    }
  },
  {
    key: "allow_dup_char",
    install() {
      function renumber(cards2, taken) {
        if (!cards2.isNull())
          for (let i = 0; i < cards2.length; ++i) {
            const card = cards2.get(i);
            if (card.isNull())
              continue;
            const uniqueId = card.field("uniqueId").value;
            const hostId = card.field("tokenOrHostUniqueId").value;
            let offset = 0;
            for (; taken.has(uniqueId + offset); )
              offset += 1e6;
            0 !== offset && (card.field("uniqueId").value = uniqueId + offset, 0 !== hostId && (card.field("tokenOrHostUniqueId").value = hostId + offset));
            taken.add(uniqueId + offset);
          }
      }
      function makeUnique(playerData) {
        if (playerData.isNull())
          return;
        const taken = /* @__PURE__ */ new Set();
        const characters = playerData.field("characters").value;
        const tokens = playerData.field("tokens").value;
        renumber(characters, taken);
        renumber(tokens, taken);
      }
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Deck").method(".ctor").overload("Torappu.Battle.BattlePlayerData", "Torappu.Battle.Deck.Options", "Torappu.PlayerSide").implementation = function(playerData, options2, side) {
        makeUnique(playerData);
        this.method(".ctor").invoke(playerData, options2, side);
      };
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.UI.CharSelect.CharSelectStateInputBuilder").method("_GenPlayerDefaultData").overload("System.Collections.Generic.List<System.Int32>", "System.Collections.Generic.List<Torappu.UI.CharacterCardViewModel>&").implementation = function(_ids, cards2) {
        this.method("_GenPlayerDefaultData").invoke(NULL, cards2);
      };
      const getCardModel = Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.UI.Squad.SquadItemStruct").method("get_cardModel").overload();
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.UI.Squad.SquadHomeState").method("ApplySquadFromCharSelect").overload("Torappu.UI.Squad.SquadGroupViewModel", "Torappu.UI.Squad.SquadHomeState.ICharSelectInput", "Torappu.UI.CharSelect.CharSelectStateBean.Output").implementation = function(group, input, output) {
        getCardModel.implementation = function() {
          return NULL;
        };
        try {
          this.method("ApplySquadFromCharSelect").invoke(group, input, output);
        } catch {
        }
        getCardModel.revert();
      };
    },
    revert() {
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Deck").method(".ctor").overload("Torappu.Battle.BattlePlayerData", "Torappu.Battle.Deck.Options", "Torappu.PlayerSide").revert();
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.UI.CharSelect.CharSelectStateInputBuilder").method("_GenPlayerDefaultData").overload("System.Collections.Generic.List<System.Int32>", "System.Collections.Generic.List<Torappu.UI.CharacterCardViewModel>&").revert();
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.UI.Squad.SquadHomeState").method("ApplySquadFromCharSelect").overload("Torappu.UI.Squad.SquadGroupViewModel", "Torappu.UI.Squad.SquadHomeState.ICharSelectInput", "Torappu.UI.CharSelect.CharSelectStateBean.Output").revert();
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.UI.Squad.SquadItemStruct").method("get_cardModel").overload().revert();
    }
  },
  {
    key: "auto_skill",
    install() {
      const ally = Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.SideType").field("ALLY").value;
      const character = Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Character");
      const token = Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Token");
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.UnitMode").method("OnInit").overload().implementation = function() {
        const host = this.method("get_host").invoke();
        const hostIsAlly = function(entity) {
          if (!entity.isNull()) {
            const side = entity.method("get_side").invoke();
            if (b(side, ally))
              return true;
          }
          return false;
        }(host);
        if (hostIsAlly && host.class.isSubclassOf(character, false) && !host.class.isSubclassOf(token, false)) {
          const controller = Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.BattleController").method("get_instance").invoke();
          const factory = controller.method("get_factory").invoke();
          const ability = factory.method("CreateDynamicAbility").invoke(Il2Cpp.string("AutoSkillTrigger"));
          const blackboard = Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Blackboard").new();
          this.method("RegisterDynamicAbility").invoke(ability, blackboard);
        }
        this.method("OnInit").invoke();
      };
    },
    revert() {
      Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.UnitMode").method("OnInit").overload().revert();
    }
  }
];
function b(left, right) {
  return left.field("value__").value === right.field("value__").value;
}
var sharedRangeHooksInstalled = false;
function G() {
  if (!sharedRangeHooksInstalled) {
    let makeVector2 = function(x, y) {
      const vector = vector2.alloc().unbox();
      vector.field("x").value = x;
      vector.field("y").value = y;
      return vector;
    }, isAlly2 = function(entity) {
      if (!entity.isNull()) {
        const side = entity.method("get_side").invoke();
        if (b(side, ally))
          return true;
      }
      return false;
    }, enlarge2 = function(colliders) {
      if (!colliders.isNull() && colliders.length) {
        const first = colliders.get(0);
        if (!first.isNull() && first.class.isSubclassOf(boxCollider2D, false)) {
          if (first.toString() === "null")
            return;
          const size = makeVector2(1e3, 1e3);
          try {
            first.method("set_size").invoke(size);
          } catch {
          }
        }
      }
    }, enlargeRange2 = function(range) {
      if (!range.isNull() && range.class.isSubclassOf(autoLoadBoxRange, false))
        for (const name of ["m_colliders", "m_originColliders", "m_allColliders"]) {
          const field2 = range.tryField(name);
          field2 && enlarge2(field2.value);
        }
    };
    var makeVector = makeVector2, isAlly = isAlly2, enlarge = enlarge2, enlargeRange = enlargeRange2;
    sharedRangeHooksInstalled = true;
    const ally = Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.SideType").field("ALLY").value;
    const vector2 = Il2Cpp.domain.assembly("UnityEngine.CoreModule").image.class("UnityEngine.Vector2");
    const autoLoadBoxRange = Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.AutoLoadBoxRange");
    const boxCollider2D = Il2Cpp.domain.assembly("UnityEngine.Physics2DModule").image.class("UnityEngine.BoxCollider2D");
    const motionAll = Il2Cpp.domain.assembly("Torappu.Common").image.class("Torappu.MotionMask").field("ALL").value;
    Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Projectiles.HitBehaviour").method("Init").overload("Torappu.Battle.ILocatable", "Torappu.Battle.ILocatable", "Torappu.Battle.Projectile").implementation = function(from, to, projectile) {
      this.method("Init").invoke(from, to, projectile);
      let fromAlly = false;
      if (!projectile.isNull()) {
        const source = projectile.method("get_source").invoke();
        fromAlly = isAlly2(source);
      }
      if (fromAlly) {
        if (globalRangeEnabled) {
          const range = this.field("_rangeToLoad").value;
          enlargeRange2(range);
        }
        if (antiAirEnabled) {
          const options2 = this.field("_targetOptions").value;
          options2.isNull() || (options2.field("targetMotion").value = motionAll);
        }
      }
    };
    Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Projectiles.AuraHitBehaviour").method("Init").overload("Torappu.Battle.ILocatable", "Torappu.Battle.ILocatable", "Torappu.Battle.Projectile").implementation = function(from, to, projectile) {
      this.method("Init").invoke(from, to, projectile);
      let fromAlly = false;
      if (!projectile.isNull()) {
        const source = projectile.method("get_source").invoke();
        fromAlly = isAlly2(source);
      }
      if (fromAlly) {
        if (globalRangeEnabled) {
          const range = this.field("_rangeToLoad").value;
          enlargeRange2(range);
        }
        if (antiAirEnabled) {
          const options2 = this.field("_targetOptions").value;
          options2.isNull() || (options2.field("targetMotion").value = motionAll);
        }
      }
    };
  }
}
function $() {
  globalRangeEnabled || antiAirEnabled || (sharedRangeHooksInstalled = false, Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Projectiles.HitBehaviour").method("Init").overload("Torappu.Battle.ILocatable", "Torappu.Battle.ILocatable", "Torappu.Battle.Projectile").revert(), Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Battle.Projectiles.AuraHitBehaviour").method("Init").overload("Torappu.Battle.ILocatable", "Torappu.Battle.ILocatable", "Torappu.Battle.Projectile").revert());
}

// src/assist/ops_contract.ts
var OpsError = class extends Error {
  code;
  data;
  constructor(code, message2, data) {
    super(message2);
    this.code = code;
    this.data = data;
    this.name = "OpsError";
  }
};
function badArgs(field2, reason, allowed) {
  const data = { field: field2, reason };
  if (allowed !== void 0)
    data.allowed = [...allowed];
  return new OpsError("bad_args", `${field2}: ${reason}`, data);
}
function has(args, key) {
  return Object.prototype.hasOwnProperty.call(args, key);
}
function onlyKeys(args, allowed) {
  for (const key of Object.keys(args)) {
    if (!allowed.includes(key))
      throw badArgs(key, "unknown");
  }
}
function present(args, key, fallback) {
  if (has(args, key))
    return { value: args[key] };
  if (fallback !== void 0)
    return { fallback };
  throw badArgs(key, "missing");
}
function argInt(args, key, lo, hi, fallback) {
  const found = present(args, key, fallback);
  if ("fallback" in found)
    return found.fallback;
  const value = found.value;
  if (typeof value !== "number" || !Number.isFinite(value) || !Number.isInteger(value))
    throw badArgs(key, "type");
  if (value < lo || value > hi)
    throw badArgs(key, "range");
  return value;
}
function argNum(args, key, lo, hi, fallback) {
  const found = present(args, key, fallback);
  if ("fallback" in found)
    return found.fallback;
  const value = found.value;
  if (typeof value !== "number" || !Number.isFinite(value))
    throw badArgs(key, "type");
  if (value < lo || value > hi)
    throw badArgs(key, "range");
  return value;
}
function argStr(args, key, minLen, maxLen, fallback) {
  const found = present(args, key, fallback);
  if ("fallback" in found)
    return found.fallback;
  const value = found.value;
  if (typeof value !== "string")
    throw badArgs(key, "type");
  if (value.length < minLen || value.length > maxLen)
    throw badArgs(key, "range");
  return value;
}
function argBool(args, key, fallback) {
  const found = present(args, key, fallback);
  if ("fallback" in found)
    return found.fallback;
  if (typeof found.value !== "boolean")
    throw badArgs(key, "type");
  return found.value;
}
function argEnum(args, key, allowed, fallback) {
  const found = present(args, key, fallback);
  if ("fallback" in found)
    return found.fallback;
  const value = found.value;
  if (typeof value !== "string")
    throw badArgs(key, "type");
  if (!allowed.includes(value))
    throw badArgs(key, "enum", allowed);
  return value;
}
function argTile(args, key) {
  if (!has(args, key))
    throw badArgs(key, "missing");
  const value = args[key];
  if (!Array.isArray(value) || value.length !== 2)
    throw badArgs(key, "type");
  for (const part of value) {
    if (typeof part !== "number" || !Number.isInteger(part))
      throw badArgs(key, "type");
  }
  const [row, col] = value;
  if (row < 0 || row > 99 || col < 0 || col > 99)
    throw badArgs(key, "range");
  return [row, col];
}
function exactlyOne(args, keys) {
  const found = keys.filter((key) => has(args, key));
  if (found.length !== 1)
    throw badArgs(keys.join("/"), "conflict");
  return found[0];
}

// src/assist/ops_protocol.ts
var OPS_VERSION = "1";
var PROTOCOL_VERSION = 1;
var MAX_REQUEST_LINE = 65536;
var MAX_RESPONSE_LINE = 1048576;
var LOG_RING_SIZE = 1e3;
var LIMITS = { firstLineMs: 1e4, idleMs: 3e5, jobMs: 5e3 };
function encodeUtf8(text5) {
  const out = [];
  for (let i = 0; i < text5.length; i++) {
    let cp = text5.charCodeAt(i);
    if (cp >= 55296 && cp <= 56319 && i + 1 < text5.length) {
      const low = text5.charCodeAt(i + 1);
      if (low >= 56320 && low <= 57343) {
        cp = 65536 + (cp - 55296 << 10) + (low - 56320);
        i++;
      }
    }
    if (cp >= 55296 && cp <= 57343)
      cp = 65533;
    if (cp < 128)
      out.push(cp);
    else if (cp < 2048)
      out.push(192 | cp >> 6, 128 | cp & 63);
    else if (cp < 65536)
      out.push(224 | cp >> 12, 128 | cp >> 6 & 63, 128 | cp & 63);
    else
      out.push(240 | cp >> 18, 128 | cp >> 12 & 63, 128 | cp >> 6 & 63, 128 | cp & 63);
  }
  return Uint8Array.from(out);
}
function decodeUtf8(bytes) {
  const units2 = [];
  let i = 0;
  while (i < bytes.length) {
    const lead = bytes[i++];
    if (lead < 128) {
      units2.push(lead);
      continue;
    }
    let extra;
    let lo = 128;
    let hi = 191;
    let cp;
    if (lead >= 194 && lead <= 223) {
      extra = 1;
      cp = lead & 31;
    } else if (lead >= 224 && lead <= 239) {
      extra = 2;
      cp = lead & 15;
      if (lead === 224)
        lo = 160;
      if (lead === 237)
        hi = 159;
    } else if (lead >= 240 && lead <= 244) {
      extra = 3;
      cp = lead & 7;
      if (lead === 240)
        lo = 144;
      if (lead === 244)
        hi = 143;
    } else {
      return null;
    }
    for (let k = 0; k < extra; k++) {
      if (i >= bytes.length)
        return null;
      const next = bytes[i++];
      if (next < lo || next > hi)
        return null;
      lo = 128;
      hi = 191;
      cp = cp << 6 | next & 63;
    }
    if (cp >= 65536) {
      cp -= 65536;
      units2.push(55296 + (cp >> 10), 56320 + (cp & 1023));
    } else {
      units2.push(cp);
    }
  }
  let text5 = "";
  for (let start4 = 0; start4 < units2.length; start4 += 8192) {
    text5 += String.fromCharCode(...units2.slice(start4, start4 + 8192));
  }
  return text5;
}
function concat(a, b2) {
  if (a.length === 0)
    return b2;
  const out = new Uint8Array(a.length + b2.length);
  out.set(a, 0);
  out.set(b2, a.length);
  return out;
}
function okLine(id, result) {
  return JSON.stringify({ id, ok: true, result });
}
function errLine(id, code, message2, data) {
  const error = { code, message: message2.slice(0, 300) };
  if (data !== void 0)
    error.data = data;
  return JSON.stringify({ id, ok: false, error });
}
var LogRing = class {
  timers;
  capacity;
  entries = [];
  nextSeq = 1;
  constructor(timers2, capacity = LOG_RING_SIZE) {
    this.timers = timers2;
    this.capacity = capacity;
  }
  add(level, text5) {
    this.entries.push({ seq: this.nextSeq++, ts_ms: this.timers.now(), level, text: text5.slice(0, 500) });
    if (this.entries.length > this.capacity)
      this.entries.shift();
  }
  read(after, limit) {
    const oldest = this.nextSeq - this.entries.length;
    const entries = this.entries.filter((entry) => entry.seq > after).slice(0, limit);
    return {
      entries,
      next: entries.length > 0 ? entries[entries.length - 1].seq : after,
      dropped: Math.max(0, oldest - 1 - after)
    };
  }
};
function isThenable(value) {
  return value !== null && (typeof value === "object" || typeof value === "function") && typeof value.then === "function";
}
function describe2(error) {
  try {
    return String(error);
  } catch {
    return "unprintable thrown value";
  }
}
function toTaggedError(error) {
  if (error instanceof OpsError) {
    const tagged = { code: error.code, message: error.message.slice(0, 300) };
    if (error.data !== void 0)
      tagged.data = error.data;
    return tagged;
  }
  return { code: "internal", message: describe2(error).slice(0, 300) };
}
function runTagged(job) {
  try {
    const value = job();
    if (isThenable(value)) {
      value.then(void 0, () => {
      });
      return { ok: false, error: { code: "internal", message: "job returned a promise" } };
    }
    return { ok: true, value };
  } catch (error) {
    return { ok: false, error: toTaggedError(error) };
  }
}
function unwrapTagged(tagged) {
  if (tagged.ok)
    return tagged.value;
  throw new OpsError(tagged.error.code, tagged.error.message, tagged.error.data);
}
var MainRunner = class {
  port;
  options;
  queue = [];
  created = false;
  dropped = 0;
  constructor(port, options2) {
    this.port = port;
    this.options = options2;
  }
  get droppedExpired() {
    return this.dropped;
  }
  get queued() {
    return this.queue.length;
  }
  /** Creates the delegate on first use; later calls do nothing. */
  ensure() {
    if (this.created)
      return;
    this.port.createDelegate(this.body);
    this.created = true;
  }
  main(job) {
    return new Promise((resolve2, reject) => {
      try {
        this.ensure();
      } catch (error) {
        reject(new OpsError("internal", `ops runner: ${describe2(error)}`.slice(0, 160)));
        return;
      }
      const entry = {
        state: "pending",
        job,
        pushedAt: this.options.timers.now(),
        timer: void 0,
        rejected: false,
        resolve: resolve2,
        reject
      };
      this.queue.push(entry);
      entry.timer = this.options.timers.setTimeout(() => this.deadline(entry), this.options.jobMs);
      try {
        const posted = this.port.post();
        if (isThenable(posted))
          posted.then(void 0, (error) => this.postFailed(entry, error));
      } catch (error) {
        this.postFailed(entry, error);
      }
    });
  }
  postFailed(entry, error) {
    const index = this.queue.indexOf(entry);
    if (index >= 0)
      this.queue.splice(index, 1);
    this.options.timers.clearTimeout(entry.timer);
    if (entry.state === "pending" || entry.state === "expired") {
      const wasRejected = entry.rejected;
      entry.state = "settled";
      entry.rejected = true;
      if (!wasRejected)
        entry.reject(new OpsError("internal", `ops post: ${describe2(error)}`.slice(0, 160)));
    }
  }
  deadline(entry) {
    if (entry.state !== "pending" && entry.state !== "running")
      return;
    if (entry.state === "pending")
      entry.state = "expired";
    entry.rejected = true;
    entry.reject(new OpsError("timeout", "main-thread job timed out"));
  }
  body = () => {
    try {
      const entry = this.queue.shift();
      if (entry === void 0)
        return;
      if (entry.state === "expired") {
        this.dropped++;
        return;
      }
      entry.state = "running";
      this.finish(entry, runTagged(entry.job));
    } catch (error) {
      this.options.onError?.(`ops runner callback: ${describe2(error)}`);
    }
  };
  finish(entry, tagged) {
    const { timers: timers2, defer, jobMs } = this.options;
    timers2.clearTimeout(entry.timer);
    const alreadyRejected = entry.rejected;
    const late = timers2.now() - entry.pushedAt >= jobMs;
    entry.state = "settled";
    if (alreadyRejected)
      return;
    entry.rejected = true;
    defer(() => {
      if (late) {
        entry.reject(new OpsError("timeout", "main-thread job timed out"));
        return;
      }
      try {
        entry.resolve(unwrapTagged(tagged));
      } catch (error) {
        entry.reject(error);
      }
    });
  }
};
function createRunner(port, options2) {
  return new MainRunner(port, options2);
}
function makeCtx(deps) {
  return {
    main(job) {
      const runner2 = deps.runner();
      if (runner2 === null)
        return Promise.reject(new OpsError("not_ready", "main-thread runner is not ready"));
      return runner2.main(() => job(deps.adapter()));
    },
    sleep: (ms) => new Promise((resolve2) => {
      deps.timers.setTimeout(resolve2, ms);
    }),
    now: () => deps.timers.now(),
    log: (level, text5) => deps.log(level, text5)
  };
}
var sharedAdapters = /* @__PURE__ */ new WeakMap();
function sharedAdapter(registration) {
  let shared = sharedAdapters.get(registration);
  if (shared === void 0) {
    let game2;
    let built = false;
    shared = () => {
      if (!built) {
        game2 = registration.adapter();
        built = true;
      }
      return game2;
    };
    sharedAdapters.set(registration, shared);
  }
  return shared;
}
function buildOpTable(registrations2, deps) {
  const table = /* @__PURE__ */ new Map();
  for (const registration of registrations2) {
    const ctx = makeCtx({ runner: deps.runner, adapter: sharedAdapter(registration), timers: deps.timers, log: deps.log });
    for (const command of registration.commands) {
      if (table.has(command.op)) {
        deps.log("error", `duplicate op ${command.op} in ${registration.domain} dropped`);
        continue;
      }
      table.set(command.op, {
        domain: registration.domain,
        command,
        status: command.il2cpp ? "pending" : "ok",
        missing: [],
        ctx
      });
    }
  }
  return table;
}
function runStarts(registrations2, ops2, log3) {
  const live6 = /* @__PURE__ */ new Set();
  for (const entry of ops2.values()) {
    if (entry.status === "ok")
      live6.add(entry.domain);
  }
  for (const registration of registrations2) {
    if (registration.start === void 0 || !live6.has(registration.domain))
      continue;
    const first = [...ops2.values()].find((entry) => entry.domain === registration.domain);
    try {
      registration.start(sharedAdapter(registration)(), first.ctx);
    } catch (error) {
      let reason;
      try {
        reason = String(error instanceof Error ? error.message : error);
      } catch {
        reason = "unprintable error";
      }
      log3("error", `${registration.domain} start: ${reason}`.slice(0, 160));
    }
  }
}
var OP_PATTERN = /^[a-z][a-z0-9_.]{0,63}$/;
var ENVELOPE_KEYS = ["id", "op", "args", "token"];
var MAX_JSON_DEPTH = 64;
var TOO_LARGE = Symbol("too_large");
function has2(object, key) {
  return Object.prototype.hasOwnProperty.call(object, key);
}
function validId(id) {
  if (typeof id === "number")
    return Number.isSafeInteger(id) && id >= 0;
  return typeof id === "string" && id.length >= 1 && id.length <= 64;
}
function lineBytes(line) {
  return encodeUtf8(`${line}
`);
}
function isBlank(bytes) {
  for (const byte of bytes) {
    if (byte !== 32 && byte !== 9 && byte !== 11 && byte !== 12 && byte !== 13)
      return false;
  }
  return true;
}
function jsonNestsDeeperThan(text5, max) {
  let depth = 0;
  let inString = false;
  for (let i = 0; i < text5.length; i++) {
    const ch = text5.charCodeAt(i);
    if (inString) {
      if (ch === 92)
        i++;
      else if (ch === 34)
        inString = false;
    } else if (ch === 34) {
      inString = true;
    } else if (ch === 91 || ch === 123) {
      if (++depth > max)
        return true;
    } else if ((ch === 93 || ch === 125) && depth > 0) {
      depth--;
    }
  }
  return false;
}
function tokenEquals(given, expected) {
  if (typeof given !== "string")
    return false;
  let diff = given.length ^ expected.length;
  for (let i = 0; i < expected.length; i++) {
    diff |= (i < given.length ? given.charCodeAt(i) : 0) ^ expected.charCodeAt(i);
  }
  return diff === 0;
}
var OpsEngine = class {
  deps;
  slotHeld = false;
  constructor(deps) {
    this.deps = deps;
  }
  /** The new session, or null when the slot is held (a busy line is sent and the transport closed). */
  accept(transport) {
    if (this.slotHeld) {
      transport.write(encodeUtf8(`${errLine(null, "busy", "the connection slot is held")}
`));
      transport.close();
      return null;
    }
    this.slotHeld = true;
    return new Session(this, transport);
  }
  releaseSlot() {
    this.slotHeld = false;
  }
};
var Session = class {
  engine;
  transport;
  buffer = new Uint8Array(0);
  closed = false;
  busy = false;
  released = false;
  pumping = null;
  firstLineTimer;
  idleTimer;
  constructor(engine, transport) {
    this.engine = engine;
    this.transport = transport;
    const { timers: timers2, limits } = engine.deps;
    this.firstLineTimer = timers2.setTimeout(() => this.closeNow("no request line before the first-line deadline"), limits.firstLineMs);
  }
  /** Resolves when every complete line of the data so far has been answered. */
  feed(chunk) {
    if (this.closed || chunk.length === 0)
      return Promise.resolve();
    this.buffer = concat(this.buffer, chunk);
    if (this.pumping === null) {
      this.pumping = this.pump().finally(() => {
        this.pumping = null;
      });
    }
    return this.pumping;
  }
  peerClosed() {
    if (!this.closed)
      this.closeNow(null);
  }
  clearTimers() {
    const { timers: timers2 } = this.engine.deps;
    if (this.firstLineTimer !== void 0)
      timers2.clearTimeout(this.firstLineTimer);
    if (this.idleTimer !== void 0)
      timers2.clearTimeout(this.idleTimer);
    this.firstLineTimer = void 0;
    this.idleTimer = void 0;
  }
  closeNow(reason) {
    if (this.closed)
      return;
    this.closed = true;
    this.clearTimers();
    if (reason !== null)
      this.engine.deps.log("info", `connection closed: ${reason}`);
    this.transport.close();
    this.maybeRelease();
  }
  maybeRelease() {
    if (this.closed && !this.busy && !this.released) {
      this.released = true;
      this.engine.releaseSlot();
    }
  }
  nextLine() {
    const newline = this.buffer.indexOf(10);
    if (newline < 0)
      return this.buffer.length > MAX_REQUEST_LINE ? TOO_LARGE : null;
    if (newline > MAX_REQUEST_LINE)
      return TOO_LARGE;
    const line = this.buffer.slice(0, newline);
    this.buffer = this.buffer.slice(newline + 1);
    return line;
  }
  async pump() {
    for (; ; ) {
      if (this.closed)
        return;
      const line = this.nextLine();
      if (line === null)
        return;
      if (line === TOO_LARGE) {
        this.buffer = new Uint8Array(0);
        this.clearTimers();
        this.transport.write(encodeUtf8(`${errLine(null, "too_large", "request line too large")}
`));
        this.closeNow("too_large");
        return;
      }
      await this.handleLine(line);
    }
  }
  async handleLine(raw) {
    const body = raw.subarray(0, raw.length > 0 && raw[raw.length - 1] === 13 ? raw.length - 1 : raw.length);
    if (isBlank(body))
      return;
    this.clearTimers();
    this.busy = true;
    let outcome;
    try {
      outcome = await this.respond(body);
    } catch (error) {
      this.engine.deps.log("error", `request handling failed: ${describe2(error)}`.slice(0, 300));
      outcome = { bytes: lineBytes(errLine(null, "internal", describe2(error))), close: false, code: "internal" };
    }
    if (this.closed) {
      this.busy = false;
      this.maybeRelease();
      return;
    }
    try {
      await this.transport.write(outcome.bytes);
    } catch (error) {
      this.engine.deps.log("warn", `response write failed: ${describe2(error)}`.slice(0, 160));
    }
    this.busy = false;
    if (this.closed) {
      this.maybeRelease();
      return;
    }
    if (outcome.close) {
      this.closeNow(`answered ${outcome.code}`);
      return;
    }
    this.idleTimer = this.engine.deps.timers.setTimeout(() => this.closeNow("idle"), this.engine.deps.limits.idleMs);
  }
  fail(id, code, message2, close, data) {
    return { bytes: lineBytes(errLine(id, code, message2, data)), close, code };
  }
  async respond(body) {
    const { deps } = this.engine;
    const text5 = decodeUtf8(body);
    if (text5 === null)
      return this.fail(null, "parse_error", "invalid UTF-8", true);
    if (jsonNestsDeeperThan(text5, MAX_JSON_DEPTH))
      return this.fail(null, "parse_error", "JSON nests too deeply", true);
    let parsed;
    try {
      parsed = JSON.parse(text5);
    } catch {
      return this.fail(null, "parse_error", "invalid JSON", true);
    }
    if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) {
      return this.fail(null, "parse_error", "the request is not a JSON object", true);
    }
    const request = parsed;
    const idOk = has2(request, "id") && validId(request.id);
    if (!has2(request, "token") || !tokenEquals(request.token, deps.token)) {
      return this.fail(idOk ? request.id : null, "unauthorized", "unauthorized", true);
    }
    if (!idOk)
      return this.fail(null, "bad_request", "invalid id", false);
    const id = request.id;
    for (const key of Object.keys(request)) {
      if (!ENVELOPE_KEYS.includes(key))
        return this.fail(id, "bad_request", "unknown envelope key", false);
    }
    const op = request.op;
    if (typeof op !== "string" || !OP_PATTERN.test(op))
      return this.fail(id, "bad_request", "invalid op", false);
    const entry = deps.ops.get(op);
    if (entry === void 0)
      return this.fail(id, "unknown_op", `unknown op ${op}`, false);
    let args = {};
    if (has2(request, "args")) {
      const given = request.args;
      if (typeof given !== "object" || given === null || Array.isArray(given)) {
        return this.fail(id, "bad_request", "args is not an object", false);
      }
      args = given;
    }
    if (entry.status === "pending")
      return this.fail(id, "not_ready", "symbols are not resolved yet", false);
    if (entry.status === "unsupported") {
      return this.fail(id, "unsupported", `${op} is not supported by this client`, false, { missing: entry.missing });
    }
    let params;
    try {
      params = entry.command.parse(args);
    } catch (error) {
      return this.failWith(id, op, error);
    }
    let result;
    try {
      result = await entry.command.run(entry.ctx, params);
    } catch (error) {
      return this.failWith(id, op, error);
    }
    if (result === void 0)
      return this.failWith(id, op, new Error("the op returned no result"));
    let bytes;
    try {
      bytes = lineBytes(okLine(id, result));
    } catch (error) {
      return this.failWith(id, op, error);
    }
    if (bytes.length - 1 > MAX_RESPONSE_LINE) {
      return this.failWith(id, op, new OpsError("internal", "response too large"));
    }
    return { bytes, close: false };
  }
  failWith(id, op, error) {
    const tagged = toTaggedError(error);
    if (tagged.code === "internal" || tagged.code === "timeout") {
      this.engine.deps.log("error", `op ${op} ${tagged.code}: ${tagged.code === "internal" ? tagged.message : ""}`.slice(0, 300));
    }
    return this.fail(id, tagged.code, tagged.message, false, tagged.data);
  }
};

// src/assist/ops_cmd_core.ts
var bound2 = null;
function bindCoreGame(game2) {
  bound2 = game2;
}
function game() {
  if (bound2 === null)
    throw new Error("core adapter is not bound");
  return bound2;
}
var MAX_SAFE = 9007199254740991;
var ping = {
  op: "ping",
  fidelity: "read",
  il2cpp: false,
  symbols: [],
  parse(args) {
    onlyKeys(args, []);
    return null;
  },
  async run() {
    return { pong: true, script: OPS_VERSION, uptime_ms: Math.round(game().uptimeMs()) };
  }
};
var caps = {
  op: "caps",
  fidelity: "read",
  il2cpp: false,
  symbols: [],
  parse(args) {
    onlyKeys(args, []);
    return null;
  },
  async run() {
    const rows = game().opRows().slice().sort((a, b2) => a.op < b2.op ? -1 : a.op > b2.op ? 1 : 0);
    return {
      protocol: PROTOCOL_VERSION,
      script: OPS_VERSION,
      client: game().client(),
      ready: game().ready(),
      ops: rows.map((row) => ({ op: row.op, v: 1, status: row.status, missing: row.missing, fidelity: row.fidelity }))
    };
  }
};
var log = {
  op: "log",
  fidelity: "read",
  il2cpp: false,
  symbols: [],
  parse(args) {
    onlyKeys(args, ["after", "limit"]);
    return { after: argInt(args, "after", 0, MAX_SAFE, 0), limit: argInt(args, "limit", 1, 500, 100) };
  },
  async run(_ctx, params) {
    const { entries, next, dropped } = game().readLog(params.after, params.limit);
    return { entries: entries.map((entry) => ({ ...entry })), next, dropped };
  }
};
var commands = [ping, caps, log];

// src/assist/ops_exec.ts
var pinnedDelegate = null;
var pinnedContext = null;
function createGamePort() {
  const context = Il2Cpp.mainThread.synchronizationContext;
  if (context === null || context === void 0)
    throw new Error("the main thread has no synchronization context");
  const post = context.tryMethod("Post");
  if (post === void 0)
    throw new Error("the synchronization context has no Post method");
  pinnedContext = context.ref(false);
  let delegate = null;
  return {
    createDelegate(body) {
      const klass = Il2Cpp.corlib.class("System.Threading.SendOrPostCallback");
      const created = Il2Cpp.delegate(klass, () => {
        body();
      });
      pinnedDelegate = created.ref(false);
      Script.bindWeak(globalThis, () => {
        const domainGet = Il2Cpp.exports.domainGet;
        created.field("method_ptr").value = created.field("invoke_impl").value = domainGet;
      });
      delegate = created;
    },
    post() {
      return Il2Cpp.perform(() => {
        try {
          post.invoke(delegate, NULL);
          return null;
        } catch (error) {
          return String(error);
        }
      }, "free").then((failure2) => {
        if (failure2 !== null)
          throw new Error(failure2);
      });
    }
  };
}
function createGameRunner(onError) {
  const runner2 = createRunner(createGamePort(), {
    timers: { now: () => Date.now(), setTimeout: (fn, ms) => setTimeout(fn, ms), clearTimeout: (handle) => clearTimeout(handle) },
    jobMs: LIMITS.jobMs,
    defer: (fn) => {
      setImmediate(fn);
    },
    onError
  });
  runner2.ensure();
  return runner2;
}

// src/assist/ops_game_common.ts
var ops_game_common_exports = {};
__export(ops_game_common_exports, {
  applicationVersion: () => applicationVersion,
  classOf: () => classOf,
  clickTargetOf: () => clickTargetOf,
  enumMember: () => enumMember,
  enumValue: () => enumValue,
  findObjectsOfType: () => findObjectsOfType,
  noteDirect: () => noteDirect,
  pressLike: () => pressLike,
  singleton: () => singleton
});

// src/assist/ops_press.ts
var REFUSAL_TEXT = {
  inactive: "the button is not active in the hierarchy",
  not_interactable: "the button is not interactable",
  no_handler: "no handler took the click",
  not_fired: "the click was delivered and the button did not fire: a click cooldown (retry after about a second) or one of the game's click guards"
};
function pressDone(route) {
  return route === "fired" || route === "delivered";
}
function pressGate(active, interactable) {
  if (!active)
    return "inactive";
  return interactable === false ? "not_interactable" : null;
}
function pressVerdict(clickTaken, stamp2) {
  const readable = stamp2 !== null && Number.isFinite(stamp2.before) && Number.isFinite(stamp2.after);
  if (readable && stamp2.after !== stamp2.before)
    return "fired";
  if (!clickTaken)
    return "no_handler";
  return readable ? "not_fired" : "delivered";
}
function pressRefusal(route, subject) {
  if (pressDone(route))
    return null;
  const message2 = `${subject}: ${route}: ${REFUSAL_TEXT[route]}`.slice(0, 300);
  return new OpsError("bad_state", message2, { reason: "click_ignored" });
}
var PRESS_SYMBOLS = [
  "UnityEngine.UI:UnityEngine.EventSystems.EventSystem::get_current/0",
  "UnityEngine.UI:UnityEngine.EventSystems.PointerEventData::.ctor/1",
  "UnityEngine.UI:UnityEngine.EventSystems.PointerEventData::set_position/1",
  "UnityEngine.UI:UnityEngine.EventSystems.PointerEventData::set_pressPosition/1",
  "UnityEngine.UI:UnityEngine.EventSystems.PointerEventData::set_eligibleForClick/1",
  "UnityEngine.UI:UnityEngine.EventSystems.PointerEventData::set_clickCount/1",
  "UnityEngine.UI:UnityEngine.EventSystems.PointerEventData::set_pointerEnter/1",
  "UnityEngine.UI:UnityEngine.EventSystems.PointerEventData::set_pointerPress/1",
  "UnityEngine.UI:UnityEngine.EventSystems.PointerEventData::set_rawPointerPress/1",
  "UnityEngine.UI:UnityEngine.EventSystems.PointerEventData::set_pointerClick/1",
  "UnityEngine.UI:UnityEngine.EventSystems.PointerEventData::set_pointerCurrentRaycast/1",
  "UnityEngine.UI:UnityEngine.EventSystems.PointerEventData::set_pointerPressRaycast/1",
  "UnityEngine.UI:UnityEngine.EventSystems.IPointerEnterHandler",
  "UnityEngine.UI:UnityEngine.EventSystems.IPointerDownHandler",
  "UnityEngine.UI:UnityEngine.EventSystems.IPointerUpHandler",
  "UnityEngine.UI:UnityEngine.EventSystems.IPointerClickHandler",
  "UnityEngine.UI:UnityEngine.EventSystems.IPointerExitHandler",
  "UnityEngine.UI:UnityEngine.EventSystems.ExecuteEvents::Execute/3",
  "UnityEngine.UI:UnityEngine.EventSystems.ExecuteEvents::GetEventHandler/1",
  "UnityEngine.UI:UnityEngine.EventSystems.ExecuteEvents::get_pointerEnterHandler/0",
  "UnityEngine.UI:UnityEngine.EventSystems.ExecuteEvents::get_pointerDownHandler/0",
  "UnityEngine.UI:UnityEngine.EventSystems.ExecuteEvents::get_pointerUpHandler/0",
  "UnityEngine.UI:UnityEngine.EventSystems.ExecuteEvents::get_pointerClickHandler/0",
  "UnityEngine.UI:UnityEngine.EventSystems.ExecuteEvents::get_pointerExitHandler/0",
  "UnityEngine.UI:UnityEngine.EventSystems.UIBehaviour::IsActive/0",
  "UnityEngine.UI:UnityEngine.UI.Selectable::IsInteractable/0",
  "UnityEngine.CoreModule:UnityEngine.GameObject::get_activeInHierarchy/0",
  "UnityEngine.CoreModule:UnityEngine.GameObject::get_transform/0",
  "UnityEngine.CoreModule:UnityEngine.GameObject::GetComponent/1",
  "UnityEngine.CoreModule:UnityEngine.GameObject::GetComponentInParent/1",
  "UnityEngine.CoreModule:UnityEngine.RectTransform::GetWorldCorners/1",
  "UnityEngine.CoreModule:UnityEngine.Camera::WorldToScreenPoint/1",
  "UnityEngine.CoreModule:UnityEngine.Vector2",
  "UnityEngine.CoreModule:UnityEngine.Vector3",
  "UnityEngine.UIModule:UnityEngine.Canvas::get_rootCanvas/0",
  "UnityEngine.UIModule:UnityEngine.Canvas::get_renderMode/0",
  "UnityEngine.UIModule:UnityEngine.Canvas::get_worldCamera/0"
];

// src/assist/ops_symbols.ts
var CLASS_PATTERN = /^([^:]+):([^:]+)$/;
var MEMBER_PATTERN = /^([^:]+):([^:]+)::([^:/]+)(?:\/(\d+))?$/;
function parseSymbol(symbol) {
  const withMember = MEMBER_PATTERN.exec(symbol);
  const classOnly = withMember === null ? CLASS_PATTERN.exec(symbol) : null;
  const match = withMember ?? classOnly;
  if (match === null)
    return null;
  const path = match[2].split("+");
  if (path.some((part) => part === ""))
    return null;
  if (classOnly !== null)
    return { kind: "class", assembly: match[1], path, member: "", arity: -1 };
  const arity = withMember[4] === void 0 ? -1 : parseInt(withMember[4], 10);
  return { kind: arity >= 0 ? "method" : "field", assembly: match[1], path, member: match[3], arity };
}
function findClass(assembly, path) {
  const image = Il2Cpp.domain.tryAssembly(assembly)?.image;
  if (image === void 0)
    return null;
  let klass = image.tryClass(path[0]);
  for (let i = 1; klass !== null && i < path.length; i++)
    klass = klass.tryNested(path[i]) ?? null;
  return klass;
}
function findMethod(klass, name, arity) {
  for (const level of klass.hierarchy()) {
    const method5 = level.tryMethod(name, arity);
    if (method5 !== null)
      return method5;
  }
  return null;
}
function findField(klass, name) {
  for (const level of klass.hierarchy()) {
    const field2 = level.tryField(name);
    if (field2 !== null)
      return field2;
  }
  return null;
}
function resolveSymbol(symbol) {
  const parsed = parseSymbol(symbol);
  if (parsed === null)
    return false;
  const klass = findClass(parsed.assembly, parsed.path);
  if (klass === null)
    return false;
  if (parsed.kind === "class")
    return true;
  if (parsed.kind === "method")
    return findMethod(klass, parsed.member, parsed.arity) !== null;
  return findField(klass, parsed.member) !== null;
}
function missingSymbols(op, cache) {
  return op.symbols.filter((symbol) => {
    let found = cache.get(symbol);
    if (found === void 0) {
      found = resolveSymbol(symbol);
      cache.set(symbol, found);
    }
    return !found;
  });
}

// src/assist/ops_game_common.ts
var UNITY_CORE = "UnityEngine.CoreModule";
function classOf(symbol) {
  const parsed = parseSymbol(symbol);
  return parsed === null || parsed.kind !== "class" ? null : findClass(parsed.assembly, parsed.path);
}
function objectOrNull(value) {
  if (value === null || value === void 0 || typeof value !== "object")
    return null;
  const object = value;
  return object.handle.isNull() ? null : object;
}
function singleton(classSymbol) {
  const klass = classOf(classSymbol);
  const getter2 = klass === null ? null : findMethod(klass, "get_instanceOrNull", 0);
  return getter2 === null || !getter2.isStatic ? null : objectOrNull(getter2.invoke());
}
function enumValue(value) {
  try {
    if (typeof value === "number")
      return Number.isFinite(value) ? value : null;
    if (!(value instanceof Il2Cpp.ValueType))
      return null;
    const raw = value.tryField("value__")?.value;
    return typeof raw === "number" && Number.isInteger(raw) ? raw : null;
  } catch {
    return null;
  }
}
function enumMember(classSymbol, name) {
  const klass = classOf(classSymbol);
  const field2 = klass === null ? null : findField(klass, name);
  return field2 === null || !field2.isStatic ? null : enumValue(field2.value);
}
function findObjectsOfType(classSymbol) {
  const klass = classOf(classSymbol);
  const unityObject = classOf(`${UNITY_CORE}:UnityEngine.Object`);
  const find = unityObject === null ? null : findMethod(unityObject, "FindObjectsOfType", 1);
  if (klass === null || find === null)
    return [];
  const found = find.invoke(klass.type.object);
  const objects = [];
  for (const item of found) {
    const object = objectOrNull(item);
    if (object !== null)
      objects.push(object);
  }
  return objects;
}
function applicationVersion() {
  const klass = classOf(`${UNITY_CORE}:UnityEngine.Application`);
  const getter2 = klass === null ? null : findMethod(klass, "get_version", 0);
  if (getter2 === null)
    return null;
  const value = getter2.invoke();
  return value === null ? null : value.content;
}
var UI_ASSEMBLY = "UnityEngine.UI";
var EVENTS = `${UI_ASSEMBLY}:UnityEngine.EventSystems`;
var POINTER_EVENT = `${EVENTS}.PointerEventData`;
var EXECUTE_EVENTS = `${EVENTS}.ExecuteEvents`;
var GAME_OBJECT = `${UNITY_CORE}:UnityEngine.GameObject`;
var CANVAS = "UnityEngine.UIModule:UnityEngine.Canvas";
var SELECTABLE = `${UI_ASSEMBLY}:UnityEngine.UI.Selectable`;
var UI_BUTTON = "Torappu.Common:Torappu.UI.UIButton";
var PRESS_STEPS = [
  { key: "enter", letter: "E", iface: "IPointerEnterHandler", getter: "get_pointerEnterHandler" },
  { key: "down", letter: "D", iface: "IPointerDownHandler", getter: "get_pointerDownHandler" },
  { key: "up", letter: "U", iface: "IPointerUpHandler", getter: "get_pointerUpHandler" },
  { key: "click", letter: "C", iface: "IPointerClickHandler", getter: "get_pointerClickHandler" },
  { key: "exit", letter: "X", iface: "IPointerExitHandler", getter: "get_pointerExitHandler" }
];
var pressClasses = /* @__PURE__ */ new Map();
var pressMethods = /* @__PURE__ */ new Map();
var inflatedMethods = /* @__PURE__ */ new Map();
var warned = /* @__PURE__ */ new Set();
var logged = /* @__PURE__ */ new Set();
var uiButtonClass;
function warnOnce(key, error) {
  if (warned.has(key))
    return;
  warned.add(key);
  console.warn(`[ops] press ${key}: ${String(error)}`.slice(0, 200));
}
function needClass(symbol) {
  let klass = pressClasses.get(symbol);
  if (klass === void 0) {
    const found = classOf(symbol);
    if (found === null)
      throw new Error(`class missing: ${symbol}`);
    klass = found;
    pressClasses.set(symbol, klass);
  }
  return klass;
}
function needMethod(classSymbol, name, count, firstType) {
  const key = `${classSymbol}::${name}/${count}/${firstType ?? ""}`;
  let found = pressMethods.get(key);
  if (found === void 0) {
    for (const level of needClass(classSymbol).hierarchy()) {
      found = level.methods.find((m) => m.name === name && m.parameterCount === count && (firstType === void 0 || m.parameters[0].type.name === firstType));
      if (found !== void 0)
        break;
    }
    if (found === void 0)
      throw new Error(`method missing: ${key}`);
    pressMethods.set(key, found);
  }
  return found;
}
function bound3(target, instance) {
  return target.bind(instance);
}
function inflateOver(name, count, iface) {
  const key = `${name}/${iface}`;
  let found = inflatedMethods.get(key);
  if (found === void 0) {
    found = needMethod(EXECUTE_EVENTS, name, count).inflate(needClass(`${EVENTS}.${iface}`));
    inflatedMethods.set(key, found);
  }
  return found;
}
function isAlive(go) {
  if (objectOrNull(go) === null)
    return false;
  const field2 = go.tryField("m_CachedPtr");
  if (field2 === void 0 || field2 === null)
    throw new Error("press: m_CachedPtr is absent");
  const cached = field2.value;
  return !(cached instanceof NativePointer && cached.isNull());
}
function isGameObject(go) {
  return objectOrNull(go) !== null && go.class.handle.equals(needClass(GAME_OBJECT).handle);
}
function componentOf(go, typeObject) {
  return objectOrNull(bound3(needMethod(GAME_OBJECT, "GetComponent", 1, "System.Type"), go).invoke(typeObject));
}
function interactableOf(go) {
  const selectable = componentOf(go, needClass(SELECTABLE).type.object);
  if (selectable === null)
    return null;
  const active = needMethod(`${EVENTS}.UIBehaviour`, "IsActive", 0);
  const interactable = needMethod(SELECTABLE, "IsInteractable", 0);
  return selectable.virtualMethod(active).invoke() && selectable.virtualMethod(interactable).invoke();
}
function cameraOf(go) {
  const canvasType = needClass(CANVAS).type.object;
  const canvas = objectOrNull(bound3(needMethod(GAME_OBJECT, "GetComponentInParent", 1, "System.Type"), go).invoke(canvasType));
  if (canvas === null)
    return null;
  const root = objectOrNull(bound3(needMethod(CANVAS, "get_rootCanvas", 0), canvas).invoke()) ?? canvas;
  const mode = enumValue(bound3(needMethod(CANVAS, "get_renderMode", 0), root).invoke());
  return mode === 0 || mode === null ? null : objectOrNull(bound3(needMethod(CANVAS, "get_worldCamera", 0), root).invoke());
}
function centreOf(go, pins) {
  const transform = bound3(needMethod(GAME_OBJECT, "get_transform", 0), go).invoke();
  if (transform.class.name !== "RectTransform")
    return { x: 0, y: 0 };
  const camera = cameraOf(go);
  const corners = Il2Cpp.array(needClass(`${UNITY_CORE}:UnityEngine.Vector3`), 4);
  pins.push(corners.object.ref(false));
  bound3(needMethod(`${UNITY_CORE}:UnityEngine.RectTransform`, "GetWorldCorners", 1), transform).invoke(corners);
  let left = Infinity, right = -Infinity, bottom = Infinity, top = -Infinity;
  for (let i = 0; i < 4; i++) {
    const corner = camera === null ? corners.get(i) : bound3(needMethod(`${UNITY_CORE}:UnityEngine.Camera`, "WorldToScreenPoint", 1), camera).invoke(corners.get(i));
    const x = corner.field("x").value;
    const y = corner.field("y").value;
    left = Math.min(left, x);
    right = Math.max(right, x);
    bottom = Math.min(bottom, y);
    top = Math.max(top, y);
  }
  const centre = { x: (left + right) / 2, y: (bottom + top) / 2 };
  return Number.isFinite(centre.x) && Number.isFinite(centre.y) ? centre : { x: 0, y: 0 };
}
function readStamp(button) {
  try {
    const guard2 = objectOrNull(button.tryField("_clickGuard")?.value);
    const stamp2 = guard2?.tryField("m_lastClickTs")?.value;
    return typeof stamp2 === "number" && Number.isFinite(stamp2) ? stamp2 : null;
  } catch (error) {
    warnOnce("stamp", error);
    return null;
  }
}
function uiButtonOf(go) {
  if (uiButtonClass === void 0)
    uiButtonClass = classOf(UI_BUTTON);
  return uiButtonClass === null ? null : componentOf(go, uiButtonClass.type.object);
}
function setPointer(event, name, value) {
  bound3(needMethod(POINTER_EVENT, name, 1), event).invoke(value);
}
function finishPress(label, route, took) {
  const key = `${label}\0${route}`;
  if (!logged.has(key)) {
    logged.add(key);
    const done = route === "fired" || route === "delivered";
    const letters = PRESS_STEPS.filter((step) => took[step.key]).map((step) => step.letter).join("");
    console.log(`[ops] press ${label}: ${route}${done ? "" : ` took=${letters}`}`);
  }
  return { route, took };
}
function clickTargetOf(go) {
  try {
    if (!isGameObject(go) || !isAlive(go))
      return null;
    return objectOrNull(inflateOver("GetEventHandler", 1, "IPointerClickHandler").invoke(go));
  } catch (error) {
    warnOnce("clickTargetOf", error);
    return null;
  }
}
function noteDirect(label) {
  const key = `${label}\0direct`;
  if (logged.has(key))
    return;
  logged.add(key);
  console.log(`[ops] press ${label}: direct`);
}
function pressLike(go, options2) {
  if (objectOrNull(go) === null)
    throw new Error("press: the target is null or destroyed");
  if (!isGameObject(go))
    throw new Error("press: the target is not a GameObject");
  if (!isAlive(go))
    throw new Error("press: the target is null or destroyed");
  const at = options2.at;
  if (at !== void 0 && !(Number.isFinite(at.x) && Number.isFinite(at.y)))
    throw new Error("press: a non-finite coordinate");
  const took = { enter: false, down: false, up: false, click: false, exit: false };
  const active = bound3(needMethod(GAME_OBJECT, "get_activeInHierarchy", 0), go).invoke();
  const gate = pressGate(active, active ? interactableOf(go) : null);
  if (gate !== null)
    return finishPress(options2.label, gate, took);
  const pins = [];
  let route;
  try {
    const steps = PRESS_STEPS.map((step) => ({
      step,
      execute: inflateOver("Execute", 3, step.iface),
      handler: needMethod(EXECUTE_EVENTS, step.getter, 0).invoke()
    }));
    const button = uiButtonOf(go);
    if (button !== null)
      pins.push(button.ref(false));
    const before = button === null ? null : readStamp(button);
    const system = objectOrNull(needMethod(`${EVENTS}.EventSystem`, "get_current", 0).invoke());
    if (system === null)
      throw new Error("no current EventSystem");
    const point = at ?? centreOf(go, pins);
    const position = needClass(`${UNITY_CORE}:UnityEngine.Vector2`).alloc();
    pins.push(position.ref(false));
    const vector = position.unbox();
    vector.field("x").value = point.x;
    vector.field("y").value = point.y;
    const event = needClass(POINTER_EVENT).alloc();
    pins.push(event.ref(false));
    bound3(needMethod(POINTER_EVENT, ".ctor", 1), event).invoke(system);
    setPointer(event, "set_position", vector);
    setPointer(event, "set_pressPosition", vector);
    setPointer(event, "set_eligibleForClick", true);
    setPointer(event, "set_clickCount", 1);
    setPointer(event, "set_pointerEnter", go);
    setPointer(event, "set_pointerPress", go);
    setPointer(event, "set_rawPointerPress", options2.under ?? go);
    setPointer(event, "set_pointerClick", go);
    if (options2.raycast !== void 0 && options2.raycast !== null) {
      setPointer(event, "set_pointerCurrentRaycast", options2.raycast);
      setPointer(event, "set_pointerPressRaycast", options2.raycast);
    }
    for (const { step, execute, handler } of steps)
      took[step.key] = execute.invoke(go, event, handler);
    const after = before === null || button === null ? null : readStamp(button) ?? Number.NaN;
    route = pressVerdict(took.click, before === null || after === null ? null : { before, after });
  } finally {
    for (const handle of pins)
      handle.free();
  }
  return finishPress(options2.label, route, took);
}

// src/assist/ops_hostfile.ts
var GAME_PACKAGE = "anime.pvz.online";
var HOSTFILE_RETRY_MS = 250;
var HOSTFILE_GIVE_UP_MS = 3e4;
var TOKEN_BYTES = 16;
var ERRNO_ENOENT = 2;
var ERRNO_EEXIST = 17;
function tokenFromBytes(bytes) {
  if (bytes.length !== TOKEN_BYTES)
    throw new Error(`token needs exactly ${TOKEN_BYTES} bytes, got ${bytes.length}`);
  let hex = "";
  for (let i = 0; i < bytes.length; i++)
    hex += (bytes[i] & 255).toString(16).padStart(2, "0");
  return hex;
}
function hostFileSuccess(port, token, createdMs) {
  return JSON.stringify({ schema: 1, game_package: GAME_PACKAGE, port, token, created_ms: createdMs });
}
function hostFileError(message2, createdMs) {
  return JSON.stringify({ schema: 1, game_package: GAME_PACKAGE, error: message2.slice(0, 160), created_ms: createdMs });
}
function hostFileStep(mkdirValue, mkdirErrno, elapsedMs) {
  if (!Number.isInteger(mkdirValue) || !Number.isInteger(mkdirErrno))
    throw new TypeError("mkdir value and errno must be integers");
  if (typeof elapsedMs !== "number" || !Number.isFinite(elapsedMs))
    throw new TypeError("elapsedMs must be finite");
  if (mkdirValue === 0 || mkdirErrno === ERRNO_EEXIST)
    return "write";
  if (mkdirErrno === ERRNO_ENOENT)
    return Math.max(elapsedMs, 0) < HOSTFILE_GIVE_UP_MS ? "retry" : "fail";
  return "fail";
}

// src/assist/ops_cmd_readback.ts
var ops_cmd_readback_exports = {};
__export(ops_cmd_readback_exports, {
  ALERT_MARK_MS: () => ALERT_MARK_MS,
  AlertMark: () => AlertMark,
  EVENT_KINDS: () => EVENT_KINDS,
  EVENT_RING_SIZE: () => EVENT_RING_SIZE,
  buildState: () => buildState,
  commands: () => commands2,
  isMet: () => isMet,
  start: () => start
});
var EVENT_KINDS = ["toast", "alert", "dialog", "gain_items"];
var EVENT_RING_SIZE = 500;
var MAX_SAFE2 = 9007199254740991;
var EVENTS_BYTE_BUDGET = 9e5;
function buildState(raw) {
  const story = raw.story;
  const battle = raw.battle;
  return {
    scene: raw.scene,
    scene_transiting: raw.sceneTransiting,
    page: raw.page,
    page_state: raw.pageState,
    page_transiting: raw.pageTransiting,
    story: story === null ? null : {
      running: story.running,
      story_id: story.storyId,
      skippable: story.skippable,
      decision: story.decision
    },
    battle: battle === null ? null : {
      phase: battle.isPlaying === true ? "playing" : battle.isFinished === true ? "finished" : "loading",
      level_id: battle.levelId,
      play_time_s: battle.playTimeS,
      result: battle.result,
      rank: battle.rank,
      remaining_enemies: battle.remainingEnemies
    },
    dialog_open: raw.dialogOpen
  };
}
var ALERT_MARK_MS = 50;
var AlertMark = class {
  markedAt = Number.NEGATIVE_INFINITY;
  mark(now) {
    this.markedAt = now;
  }
  consume(now) {
    const fresh = now - this.markedAt < ALERT_MARK_MS;
    this.markedAt = Number.NEGATIVE_INFINITY;
    return fresh;
  }
};
var EventRing = class {
  entries = [];
  nextSeq = 1;
  add(event) {
    this.entries.push({ seq: this.nextSeq++, ts_ms: Date.now(), kind: event.kind, text: event.text, items: event.items });
    if (this.entries.length > EVENT_RING_SIZE)
      this.entries.shift();
  }
  after(after) {
    const oldest = this.nextSeq - this.entries.length;
    return { entries: this.entries.filter((entry) => entry.seq > after), dropped: Math.max(0, oldest - 1 - after) };
  }
};
var ring = new EventRing();
var kept = null;
function start(game2) {
  kept = game2;
  game2.onEvent((event) => ring.add(event));
}
function utf8Length2(text5) {
  let bytes = 0;
  for (let i = 0; i < text5.length; i++) {
    const unit = text5.charCodeAt(i);
    if (unit < 128)
      bytes += 1;
    else if (unit < 2048)
      bytes += 2;
    else if (unit >= 55296 && unit <= 56319 && i + 1 < text5.length) {
      bytes += 4;
      i++;
    } else
      bytes += 3;
  }
  return bytes;
}
var state = {
  op: "state",
  fidelity: "read",
  il2cpp: true,
  symbols: [],
  parse(args) {
    onlyKeys(args, []);
    return null;
  },
  async run(ctx) {
    return await readState(ctx);
  }
};
function readState(ctx) {
  return ctx.main((game2) => buildState(game2.read()));
}
var events = {
  op: "events",
  fidelity: "read",
  il2cpp: true,
  symbols: [],
  parse(args) {
    onlyKeys(args, ["after", "limit"]);
    return { after: argInt(args, "after", 0, MAX_SAFE2, 0), limit: argInt(args, "limit", 1, 200, 50) };
  },
  async run(_ctx, params) {
    const installed3 = kept === null ? [] : kept.captured();
    const kinds = EVENT_KINDS.filter((kind) => installed3.includes(kind));
    const { entries, dropped } = ring.after(params.after);
    const out = [];
    let bytes = 0;
    for (const entry of entries) {
      if (out.length >= params.limit)
        break;
      bytes += utf8Length2(JSON.stringify(entry)) + 1;
      if (out.length > 0 && bytes > EVENTS_BYTE_BUDGET)
        break;
      out.push(entry);
    }
    return {
      events: out,
      next: out.length > 0 ? out[out.length - 1].seq : params.after,
      dropped,
      kinds
    };
  }
};
var UNTIL_KEYS = ["scene", "page", "page_state", "battle", "story", "settled"];
var BATTLE_VALUES = ["none", "loading", "playing", "finished"];
var STORY_VALUES = ["running", "idle", "decision"];
function badUntil(field2, reason, allowed) {
  const data = { field: field2, reason };
  if (allowed !== void 0)
    data.allowed = [...allowed];
  return new OpsError("bad_args", `${field2}: ${reason}`, data);
}
function underUntil(key, read2) {
  try {
    return read2();
  } catch (error) {
    if (error instanceof OpsError && error.code === "bad_args" && error.data !== void 0) {
      const field2 = `until.${key}`;
      throw new OpsError("bad_args", `${field2}: ${String(error.data.reason)}`, { ...error.data, field: field2 });
    }
    throw error;
  }
}
function parseUntil(args) {
  if (!Object.prototype.hasOwnProperty.call(args, "until"))
    throw badUntil("until", "missing");
  const raw = args.until;
  if (typeof raw !== "object" || raw === null || Array.isArray(raw))
    throw badUntil("until", "type");
  const keys = Object.keys(raw);
  if (keys.length !== 1)
    throw badUntil("until", "conflict");
  const key = keys[0];
  if (!UNTIL_KEYS.includes(key))
    throw badUntil("until", "enum", UNTIL_KEYS);
  const body = raw;
  switch (key) {
    case "scene":
      return { key: "scene", value: underUntil(key, () => argStr(body, key, 1, 64)) };
    case "page":
      return { key: "page", value: underUntil(key, () => argStr(body, key, 1, 128)) };
    case "page_state":
      return { key: "page_state", value: underUntil(key, () => argStr(body, key, 1, 256)) };
    case "battle":
      return { key: "battle", value: underUntil(key, () => argEnum(body, key, BATTLE_VALUES)) };
    case "story":
      return { key: "story", value: underUntil(key, () => argEnum(body, key, STORY_VALUES)) };
    case "settled":
      underUntil(key, () => {
        if (!argBool(body, key))
          throw badUntil(key, "enum", ["true"]);
      });
      return { key: "settled", value: true };
  }
}
function isMet(until, snapshot) {
  switch (until.key) {
    case "scene":
      return snapshot.scene === until.value;
    case "page":
      return snapshot.page === until.value;
    case "page_state":
      return snapshot.page_state === until.value;
    case "battle":
      return until.value === "none" ? snapshot.battle === null : snapshot.battle?.phase === until.value;
    case "story": {
      const story = snapshot.story;
      if (until.value === "running")
        return story?.running === true;
      if (until.value === "idle")
        return story === null || story.running !== true;
      return story?.decision === true;
    }
    case "settled":
      return snapshot.scene_transiting !== true && snapshot.page_transiting !== true;
  }
}
var wait = {
  op: "wait",
  fidelity: "read",
  il2cpp: true,
  symbols: [],
  parse(args) {
    onlyKeys(args, ["until", "timeout_ms", "poll_ms"]);
    const until = parseUntil(args);
    return { until, timeoutMs: argInt(args, "timeout_ms", 100, 12e4, 1e4), pollMs: argInt(args, "poll_ms", 50, 5e3, 200) };
  },
  async run(ctx, params) {
    const start4 = ctx.now();
    let last = null;
    for (; ; ) {
      try {
        last = await readState(ctx);
        if (isMet(params.until, last))
          return { met: true, elapsed_ms: elapsedSince(ctx, start4), state: last };
      } catch (error) {
        if (!(error instanceof OpsError) || error.code !== "timeout")
          throw error;
      }
      const elapsed = ctx.now() - start4;
      if (elapsed >= params.timeoutMs)
        return { met: false, elapsed_ms: elapsedSince(ctx, start4), state: last };
      await ctx.sleep(Math.min(params.pollMs, params.timeoutMs - elapsed));
    }
  }
};
function elapsedSince(ctx, start4) {
  return Math.max(0, Math.round(ctx.now() - start4));
}
var commands2 = [state, events, wait];

// src/assist/ops_game_readback.ts
var ASM = "Assembly-CSharp";
var FLOW = `${ASM}:Torappu.GameFlowController`;
var PAGES = `${ASM}:Torappu.UI.UIPageController`;
var AVG = `${ASM}:Torappu.AVG.AVGController`;
var BATTLE = `${ASM}:Torappu.Battle.BattleController`;
var POPUP = `${ASM}:Torappu.UI.UIPopupWindow`;
var MAX_TEXT = 500;
var MAX_ITEMS = 200;
var warned2 = /* @__PURE__ */ new Set();
function warnOnce2(name, error) {
  if (warned2.has(name))
    return;
  warned2.add(name);
  console.warn(`[ops] readback ${name}: ${String(error)}`.slice(0, 200));
}
function leaf(name, read2) {
  try {
    return read2();
  } catch (error) {
    warnOnce2(name, error);
    return null;
  }
}
function objectOrNull2(value) {
  if (value === null || value === void 0 || typeof value !== "object")
    return null;
  const object = value;
  return object.handle.isNull() ? null : object;
}
var methodCache = /* @__PURE__ */ new Map();
function methodOf(klass, name, arity) {
  const key = `${klass.handle}|${name}|${arity}`;
  let method5 = methodCache.get(key);
  if (method5 === void 0) {
    method5 = findMethod(klass, name, arity);
    methodCache.set(key, method5);
  }
  return method5;
}
function call(object, name, arity = 0, ...args) {
  const method5 = methodOf(object.class, name, arity);
  if (method5 === null)
    return null;
  return method5.isStatic ? method5.invoke(...args) : method5.bind(object).invoke(...args);
}
function asString(value) {
  if (typeof value === "string")
    return value;
  const object = objectOrNull2(value);
  return object === null ? null : object.content;
}
function asBool(value) {
  return typeof value === "boolean" ? value : null;
}
function asNumber(value) {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}
var enumNames = /* @__PURE__ */ new Map();
function enumName(object, getter2) {
  const method5 = methodOf(object.class, getter2, 0);
  if (method5 === null)
    return null;
  const value = enumValue(method5.isStatic ? method5.invoke() : method5.bind(object).invoke());
  if (value === null)
    return null;
  const klass = method5.returnType.class;
  const key = klass.handle.toString();
  let names = enumNames.get(key);
  if (names === void 0) {
    names = /* @__PURE__ */ new Map();
    for (const field2 of klass.fields) {
      if (!field2.isStatic)
        continue;
      const member2 = enumValue(field2.value);
      if (member2 !== null)
        names.set(member2, field2.name);
    }
    enumNames.set(key, names);
  }
  return names.get(value) ?? null;
}
function pageState(pages2) {
  const page = objectOrNull2(call(pages2, "get_activePage"));
  const engine = page === null ? null : objectOrNull2(call(page, "get_stateEngine"));
  const front = engine === null ? null : objectOrNull2(call(engine, "GetFrontState"));
  return front === null ? null : front.class.fullName;
}
function decisionShown(avg) {
  const field2 = avg.tryField("m_currentDecisionCommand");
  return field2 === void 0 ? null : objectOrNull2(field2.value) !== null;
}
function dialogOpen() {
  const klass = classOf(POPUP);
  const method5 = klass === null ? null : methodOf(klass, "IsCommonDialogsShowing", 0);
  if (method5 === null)
    return null;
  if (method5.isStatic)
    return asBool(method5.invoke());
  const popup = singleton(POPUP);
  return popup === null ? null : asBool(method5.bind(popup).invoke());
}
var HOOKS = [
  { kind: "toast", cls: "Torappu.UI.UINotification", method: "_TextToast", arity: 3, firstParam: (type) => type === "System.String" },
  { kind: "alert", cls: "Torappu.UI.UIPopupWindow", method: "_Alert", arity: 2, firstParam: (type) => type === "System.String" },
  { kind: "dialog", cls: "Torappu.UI.UIPopupWindow", method: "_ShowDialog", arity: 2, firstParam: (type) => type === "System.Type" },
  {
    kind: "gain_items",
    cls: "Torappu.UI.UIMisc",
    method: "ShowGainedItems",
    arity: 4,
    firstParam: (type) => type.startsWith("System.Collections.Generic.List")
  }
];
function stringArg(pointer) {
  return pointer.isNull() ? null : new Il2Cpp.String(pointer).content;
}
function cut(text5) {
  return text5 === null ? null : text5.slice(0, MAX_TEXT);
}
function readItems(pointer) {
  const list3 = objectOrNull2(new Il2Cpp.Object(pointer));
  if (list3 === null)
    return null;
  const count = asNumber(call(list3, "get_Count")) ?? 0;
  const items = [];
  for (let i = 0; i < Math.min(count, MAX_ITEMS); i++) {
    const item = objectOrNull2(call(list3, "get_Item", 1, i));
    items.push({
      id: item === null ? null : asString(call(item, "GetItemId")),
      count: item === null ? null : asNumber(call(item, "GetItemCount"))
    });
  }
  return items;
}
var alertMark = new AlertMark();
function attachHook(spec, sink) {
  const klass = classOf(`${ASM}:${spec.cls}`);
  if (klass === null)
    throw new Error("class not found");
  const method5 = methodOf(klass, spec.method, spec.arity);
  if (method5 === null)
    throw new Error("method not found");
  const first = method5.parameters[0].type.name;
  if (!spec.firstParam(first))
    throw new Error(`unexpected first parameter ${first}`);
  const base = method5.isStatic ? 0 : 1;
  const guarded = (name, run) => {
    try {
      run();
    } catch (error) {
      warnOnce2(`${spec.kind} hook ${name}`, error);
    }
  };
  const callbacks = {};
  if (spec.kind === "toast") {
    callbacks.onEnter = (args) => guarded("enter", () => sink({ kind: "toast", text: cut(stringArg(args[base])), items: null }));
  } else if (spec.kind === "alert") {
    callbacks.onEnter = (args) => guarded("enter", () => {
      alertMark.mark(Date.now());
      sink({ kind: "alert", text: cut(stringArg(args[base])), items: null });
    });
  } else if (spec.kind === "dialog") {
    callbacks.onEnter = function() {
      this.consumed = alertMark.consume(Date.now());
    };
    callbacks.onLeave = function(retval) {
      if (!retval.isNull() && this.consumed !== true)
        sink({ kind: "dialog", text: null, items: null });
    };
  } else {
    callbacks.onEnter = (args) => guarded("enter", () => {
      sink({ kind: "gain_items", text: cut(stringArg(args[base + 3])), items: readItems(args[base]) });
    });
  }
  Interceptor.attach(method5.virtualAddress, callbacks);
}
var installed = [];
var hooksInstalled = false;
function installHooks(sink) {
  if (hooksInstalled)
    return;
  hooksInstalled = true;
  for (const spec of HOOKS) {
    try {
      attachHook(spec, sink);
      installed.push(spec.kind);
    } catch (error) {
      warnOnce2(`${spec.kind} hook not installed`, error);
    }
  }
}
function adapter() {
  return {
    read() {
      const flow = leaf("GameFlowController", () => singleton(FLOW));
      const pages2 = leaf("UIPageController", () => singleton(PAGES));
      const avg = leaf("AVGController", () => singleton(AVG));
      const battle = leaf("BattleController", () => singleton(BATTLE));
      return {
        scene: flow === null ? null : leaf("scene", () => asString(call(flow, "get_currentScene"))),
        sceneTransiting: flow === null ? null : leaf("scene_transiting", () => asBool(call(flow, "get_isTransiting"))),
        page: pages2 === null ? null : leaf("page", () => asString(call(pages2, "get_activePageName"))),
        pageState: pages2 === null ? null : leaf("page_state", () => pageState(pages2)),
        pageTransiting: pages2 === null ? null : leaf("page_transiting", () => asBool(call(pages2, "get_isTransiting"))),
        story: avg === null ? null : {
          running: leaf("story.running", () => asBool(call(avg, "get_isRunning"))),
          storyId: leaf("story.story_id", () => asString(call(avg, "get_storyId"))),
          skippable: leaf("story.skippable", () => asBool(call(avg, "get_isSkippable"))),
          decision: leaf("story.decision", () => decisionShown(avg))
        },
        battle: battle === null ? null : {
          isPlaying: leaf("battle.isPlaying", () => asBool(call(battle, "get_isPlaying"))),
          isFinished: leaf("battle.isFinished", () => asBool(call(battle, "get_isFinished"))),
          levelId: leaf("battle.level_id", () => asString(call(battle, "get_levelId"))),
          playTimeS: leaf("battle.play_time_s", () => asNumber(call(battle, "get_realPlayTime"))),
          result: leaf("battle.result", () => enumName(battle, "get_gameResult")),
          rank: leaf("battle.rank", () => enumName(battle, "get_battleRank")),
          remainingEnemies: leaf("battle.remaining_enemies", () => asNumber(call(battle, "get_remainingEnemiesCnt")))
        },
        dialogOpen: leaf("dialog_open", dialogOpen)
      };
    },
    captured: () => installed.slice(),
    onEvent: installHooks
  };
}

// src/assist/ops_cmd_units.ts
var ops_cmd_units_exports = {};
__export(ops_cmd_units_exports, {
  commands: () => commands3
});
var ASM2 = "Assembly-CSharp";
var COMMON = "Torappu.Common";
var BATTLE2 = `${ASM2}:Torappu.Battle.BattleController`;
var MANAGER = `${ASM2}:Torappu.Battle.UnitManager`;
var ENTITY = `${ASM2}:Torappu.Battle.Entity`;
var OBJECT = `${ASM2}:Torappu.Battle.BObject`;
var VISUAL = `${ASM2}:Torappu.Battle.VisualObject`;
var SIDE = `${ASM2}:Torappu.Battle.SideType`;
var FP = `${COMMON}:Torappu.FP`;
var MAX_UID = 2147483647;
var READ_SYMBOLS = [
  `${BATTLE2}::get_instanceOrNull/0`,
  `${BATTLE2}::get_isPlaying/0`,
  `${BATTLE2}::get_unitManager/0`,
  `${MANAGER}::<characters>k__BackingField`,
  `${MANAGER}::<enemies>k__BackingField`,
  `${MANAGER}::<neutralUnits>k__BackingField`,
  `${OBJECT}::get_instanceUid/0`,
  `${OBJECT}::get_side/0`,
  `${ENTITY}::get_id/0`,
  `${ENTITY}::get_isAlive/0`,
  `${ENTITY}::get_hp/0`,
  `${ENTITY}::get_maxHp/0`,
  `${ENTITY}::get_hpRatio/0`,
  `${ENTITY}::get_rootTile/0`,
  `${VISUAL}::get_x/0`,
  `${VISUAL}::get_y/0`,
  `${VISUAL}::get_row/0`,
  `${VISUAL}::get_col/0`,
  `${SIDE}::ALLY`,
  `${SIDE}::ENEMY`,
  `${SIDE}::NEUTRAL`,
  `${FP}::AsFloat/0`
];
var WRITE_SYMBOLS = [
  ...READ_SYMBOLS,
  `${ENTITY}::set_hp/1`,
  `${ENTITY}::<buffContainer>k__BackingField`,
  `${FP}::FromFloat/1`
];
var notInBattle = () => new OpsError("bad_state", "not in a battle", { reason: "not_in_battle" });
var notFound = () => new OpsError("not_found", "no such unit", { what: "unit" });
function hpResult(unit) {
  return { uid: unit.uid, hp: unit.hp, max_hp: unit.max_hp, hp_ratio: unit.hp_ratio };
}
var units = {
  op: "battle.units",
  fidelity: "read",
  il2cpp: true,
  symbols: READ_SYMBOLS,
  parse(args) {
    onlyKeys(args, ["side", "alive_only"]);
    return { side: argEnum(args, "side", ["ally", "enemy", "all"], "all"), aliveOnly: argBool(args, "alive_only", true) };
  },
  async run(ctx, params) {
    const found = await ctx.main((game2) => game2.battle() === null ? null : game2.units());
    if (found === null)
      throw notInBattle();
    const listed = found.filter((unit) => (params.side === "all" || unit.side === params.side) && (!params.aliveOnly || unit.alive)).sort((a, b2) => a.uid - b2.uid);
    return { units: listed };
  }
};
var hp = {
  op: "entity.hp",
  fidelity: "read",
  il2cpp: true,
  symbols: READ_SYMBOLS,
  parse(args) {
    onlyKeys(args, ["unit"]);
    return { unit: argInt(args, "unit", 0, MAX_UID) };
  },
  async run(ctx, params) {
    const found = await ctx.main((game2) => game2.battle() === null ? "no_battle" : game2.unit(params.unit));
    if (found === "no_battle")
      throw notInBattle();
    if (found === null)
      throw notFound();
    return { ...hpResult(found), alive: found.alive };
  }
};
var hpSet = {
  op: "entity.hp.set",
  fidelity: "high",
  il2cpp: true,
  symbols: WRITE_SYMBOLS,
  parse(args) {
    onlyKeys(args, ["unit", "hp", "ratio"]);
    const unit = argInt(args, "unit", 0, MAX_UID);
    const which = exactlyOne(args, ["hp", "ratio"]);
    return which === "hp" ? { unit, hp: argNum(args, "hp", 0, 1e9), ratio: null } : { unit, hp: null, ratio: argNum(args, "ratio", 0, 1) };
  },
  async run(ctx, params) {
    const outcome = await ctx.main((game2) => {
      const battle = game2.battle();
      if (battle === null)
        return "not_in_battle";
      if (!battle.playing)
        return "not_playing";
      const unit = game2.unit(params.unit);
      if (unit === null)
        return "not_found";
      if (!unit.alive)
        return "dead";
      if (!Number.isFinite(unit.max_hp))
        return "max_hp";
      const target = params.hp !== null ? Math.min(params.hp, unit.max_hp) : params.ratio * unit.max_hp;
      return game2.writeHp(params.unit, target) ?? "not_found";
    });
    if (outcome === "not_in_battle")
      throw notInBattle();
    if (outcome === "not_playing")
      throw new OpsError("bad_state", "the battle is not playing", { reason: "not_playing" });
    if (outcome === "not_found")
      throw notFound();
    if (outcome === "dead")
      throw new OpsError("bad_state", "the unit is dead", { reason: "dead" });
    if (outcome === "max_hp")
      throw new OpsError("internal", "max_hp is not a finite number");
    return { ...hpResult(outcome), non_human: true };
  }
};
var commands3 = [units, hp, hpSet];

// src/assist/ops_game_units.ts
var ASM3 = "Assembly-CSharp";
var BATTLE3 = `${ASM3}:Torappu.Battle.BattleController`;
var SIDE2 = `${ASM3}:Torappu.Battle.SideType`;
var FP2 = "Torappu.Common:Torappu.FP";
var LISTS = ["<characters>k__BackingField", "<enemies>k__BackingField", "<neutralUnits>k__BackingField"];
function objectOrNull3(value) {
  if (value === null || value === void 0 || typeof value !== "object")
    return null;
  const object = value;
  return object.handle.isNull() ? null : object;
}
var methodCache2 = /* @__PURE__ */ new Map();
function call2(object, name, arity = 0, ...args) {
  const klass = object instanceof Il2Cpp.ValueType ? object.type.class : object.class;
  const key = `${klass.handle}|${name}|${arity}`;
  let method5 = methodCache2.get(key);
  if (method5 === void 0) {
    const found = findMethod(klass, name, arity);
    if (found === null)
      throw new Error(`method missing: ${klass.name}::${name}/${arity}`);
    methodCache2.set(key, found);
    method5 = found;
  }
  return method5.isStatic ? method5.invoke(...args) : method5.bind(object).invoke(...args);
}
function battleController() {
  return singleton(BATTLE3);
}
function uidOf(unit) {
  const uid = call2(unit, "get_instanceUid");
  return typeof uid === "number" && Number.isInteger(uid) && uid >= 0 && uid <= 2147483647 ? uid : null;
}
function fpNumber(value) {
  return call2(value, "AsFloat");
}
function allUnits(battle) {
  const manager = objectOrNull3(call2(battle, "get_unitManager"));
  if (manager === null)
    return [];
  const seen = /* @__PURE__ */ new Set();
  const found = [];
  for (const name of LISTS) {
    const list3 = objectOrNull3(manager.field(name).value);
    const items = list3 === null ? null : list3.field("m_items").value;
    if (list3 === null || items === null || items.handle.isNull())
      continue;
    const count = call2(list3, "get_count");
    for (let i = 0; i < count; i++) {
      const unit = objectOrNull3(items.get(i));
      if (unit === null || seen.has(unit.handle.toString()))
        continue;
      seen.add(unit.handle.toString());
      found.push(unit);
    }
  }
  return found;
}
function unitByUid(battle, uid) {
  return allUnits(battle).find((unit) => uidOf(unit) === uid) ?? null;
}
function tileAt(battle, row, col) {
  const map = objectOrNull3(call2(battle, "get_map"));
  if (map === null || objectOrNull3(map.field("_tiles").value) === null)
    return null;
  return objectOrNull3(call2(map, "GetTile", 2, row, col));
}
var sides = null;
function sideOf(unit) {
  sides ??= { ally: enumMember(SIDE2, "ALLY"), enemy: enumMember(SIDE2, "ENEMY") };
  const value = enumValue(call2(unit, "get_side"));
  return value !== null && value === sides.ally ? "ally" : value !== null && value === sides.enemy ? "enemy" : "neutral";
}
function round3(value) {
  return typeof value === "number" ? Math.round(value * 1e3) / 1e3 : NaN;
}
function describe3(unit, uid) {
  const tile = objectOrNull3(call2(unit, "get_rootTile"));
  const x = round3(call2(unit, "get_x"));
  const y = round3(call2(unit, "get_y"));
  return {
    uid,
    id: call2(unit, "get_id")?.content ?? "",
    side: sideOf(unit),
    alive: call2(unit, "get_isAlive") === true,
    hp: fpNumber(call2(unit, "get_hp")),
    max_hp: fpNumber(call2(unit, "get_maxHp")),
    hp_ratio: fpNumber(call2(unit, "get_hpRatio")),
    tile: tile === null ? null : [call2(tile, "get_row"), call2(tile, "get_col")],
    pos: Number.isFinite(x) && Number.isFinite(y) ? [x, y] : null
  };
}
function adapter2() {
  return {
    battle() {
      const battle = battleController();
      return battle === null ? null : { playing: call2(battle, "get_isPlaying") === true };
    },
    units() {
      const battle = battleController();
      if (battle === null)
        return [];
      const listed = [];
      for (const unit of allUnits(battle)) {
        const uid = uidOf(unit);
        if (uid !== null)
          listed.push(describe3(unit, uid));
      }
      return listed;
    },
    unit(uid) {
      const battle = battleController();
      const unit = battle === null ? null : unitByUid(battle, uid);
      return unit === null ? null : describe3(unit, uid);
    },
    writeHp(uid, hp2) {
      const battle = battleController();
      const unit = battle === null ? null : unitByUid(battle, uid);
      if (unit === null)
        return null;
      const container = unit.tryField("<buffContainer>k__BackingField");
      if (container !== void 0 && objectOrNull3(container.value) === null)
        throw new Error("unit has no buff container");
      const fp = classOf(FP2);
      const fromFloat = fp === null ? null : findMethod(fp, "FromFloat", 1);
      if (fromFloat === null)
        throw new Error("method missing: FP::FromFloat/1");
      call2(unit, "set_hp", 1, fromFloat.invoke(hp2));
      return describe3(unit, uid);
    }
  };
}

// src/assist/ops_cmd_mech17.ts
var ops_cmd_mech17_exports = {};
__export(ops_cmd_mech17_exports, {
  commands: () => commands4
});
var ASM4 = "Assembly-CSharp";
var CORE = "UnityEngine.CoreModule";
var BATTLE4 = `${ASM4}:Torappu.Battle.BattleController`;
var MANAGER2 = `${ASM4}:Torappu.Battle.Mainline17BossManager`;
var DATA = `${MANAGER2}+BossFirewallData`;
var COUNTER = `${MANAGER2}+BossClickCounterData`;
var BUTTON = `${ASM4}:Torappu.Battle.UI.BossClickCounterButton`;
var MAX_UID2 = 2147483647;
var LIST_SYMBOLS = [
  `${BATTLE4}::get_instanceOrNull/0`,
  `${BATTLE4}::get_isPlaying/0`,
  `${BATTLE4}::m_globalEnvSystemController`,
  `${ASM4}:Torappu.Battle.GlobalEnvSystemController::GetEnvSystemByKey/3`,
  `${ASM4}:Torappu.Battle.GlobalEnvSystemController::m_globalEnvSystems`,
  `${ASM4}:Torappu.Battle.GlobalEnvSystem::m_envManagers`,
  `${MANAGER2}::ENV_SYSTEM_KEY`,
  `${MANAGER2}::m_bossFirewallMap`,
  `${MANAGER2}::m_bossClickCounterButtonMap`,
  `${DATA}::firewallTiles`,
  `${DATA}::destroyedFirewallTiles`,
  `${DATA}::tileButtonMap`,
  `${DATA}::wallClickCounterDataMap`,
  `${COUNTER}::clickCount`,
  `${COUNTER}::requiredClickCount`,
  `${BUTTON}::_button`,
  `${ASM4}:Torappu.Battle.BObject::get_instanceUid/0`,
  `${ASM4}:Torappu.Battle.Entity::get_isAlive/0`,
  `${ASM4}:Torappu.Battle.VisualObject::get_row/0`,
  `${ASM4}:Torappu.Battle.VisualObject::get_col/0`,
  `${CORE}:UnityEngine.Component::get_gameObject/0`,
  `${CORE}:UnityEngine.GameObject::get_activeInHierarchy/0`
];
var CLICK_SYMBOLS = [...LIST_SYMBOLS, ...PRESS_SYMBOLS];
var notInBattle2 = () => new OpsError("bad_state", "not in a battle", { reason: "not_in_battle" });
var list = {
  op: "mech.firewall.list",
  fidelity: "read",
  il2cpp: true,
  symbols: LIST_SYMBOLS,
  parse(args) {
    onlyKeys(args, []);
    return {};
  },
  async run(ctx) {
    const found = await ctx.main((game2) => game2.battle() === null ? "no_battle" : game2.firewall());
    if (found === "no_battle")
      throw notInBattle2();
    if (found === null)
      return { active: false, bosses: [] };
    return { active: true, bosses: [...found].sort((a, b2) => a.boss_uid - b2.boss_uid) };
  }
};
var click = {
  op: "mech.firewall.click",
  fidelity: "low",
  il2cpp: true,
  symbols: CLICK_SYMBOLS,
  parse(args) {
    onlyKeys(args, ["tile", "boss"]);
    const which = exactlyOne(args, ["tile", "boss"]);
    return { target: which === "tile" ? { tile: argTile(args, "tile") } : { boss: argInt(args, "boss", 0, MAX_UID2) } };
  },
  async run(ctx, params) {
    const outcome = await ctx.main((game2) => {
      const battle = game2.battle();
      if (battle === null)
        return "not_in_battle";
      if (!battle.playing)
        return "not_playing";
      return game2.click(params.target);
    });
    switch (outcome) {
      case "not_in_battle":
        throw notInBattle2();
      case "not_playing":
        throw new OpsError("bad_state", "the battle is not playing", { reason: "not_playing" });
      case "no_manager":
        throw new OpsError("bad_state", "no 17-18 firewall manager in this battle", { reason: "inactive" });
      case "no_tile":
        throw new OpsError("not_found", "not a firewall tile", { what: "tile" });
      case "no_boss":
        throw new OpsError("not_found", "not a boss in mech.firewall.list", { what: "boss" });
      case "no_button":
      case "inactive":
        throw new OpsError("bad_state", "no counter button is shown for it", { reason: "no_button" });
    }
    const refusal = pressRefusal(outcome, "mech.firewall.click");
    if (refusal !== null)
      throw refusal;
    return { clicked: true };
  }
};
var commands4 = [list, click];

// src/assist/ops_game_mech17.ts
var ASM5 = "Assembly-CSharp";
var MANAGER3 = `${ASM5}:Torappu.Battle.Mainline17BossManager`;
var MAX_ITEMS2 = 1e4;
function findManager(battle) {
  const controller = objectOrNull3(battle.field("m_globalEnvSystemController").value);
  if (controller === null || objectOrNull3(controller.field("m_globalEnvSystems").value) === null)
    return null;
  const klass = classOf(MANAGER3);
  const keyField = klass === null ? null : findField(klass, "ENV_SYSTEM_KEY");
  const key = keyField === null ? null : objectOrNull3(keyField.value);
  if (key === null)
    return null;
  const system = objectOrNull3(call2(controller, "GetEnvSystemByKey", 3, key, false, NULL));
  const managers = system === null ? null : system.field("m_envManagers").value;
  if (managers === null || managers.handle.isNull())
    return null;
  for (const item of managers) {
    const manager = objectOrNull3(item);
    if (manager !== null && manager.class.name === "Mainline17BossManager")
      return manager;
  }
  return null;
}
function setItems(set) {
  const object = objectOrNull3(set);
  if (object === null)
    return [];
  const enumerator = call2(object, "GetEnumerator");
  const items = [];
  while (items.length < MAX_ITEMS2 && call2(enumerator, "MoveNext") === true) {
    const item = objectOrNull3(call2(enumerator, "get_Current"));
    if (item !== null)
      items.push(item);
  }
  return items;
}
function dictionaryEntries(dictionary) {
  const object = objectOrNull3(dictionary);
  if (object === null)
    return [];
  const entries = object.tryField("entries") ?? object.tryField("_entries");
  const used = object.tryField("count") ?? object.tryField("_count");
  if (entries === void 0 || used === void 0)
    throw new Error("Dictionary layout unknown");
  const array = entries.value;
  const found = [];
  for (let i = 0; i < used.value && !array.handle.isNull(); i++) {
    const entry = array.get(i);
    const hash = entry.tryField("hashCode");
    if (hash !== void 0 && hash.value < 0)
      continue;
    found.push({ key: entry.field("key").value, value: entry.field("value").value });
  }
  return found;
}
function handleOf(object) {
  return object.handle.toString();
}
function bossesOf(manager) {
  const found = [];
  for (const { key, value } of dictionaryEntries(manager.field("m_bossFirewallMap").value)) {
    const boss = objectOrNull3(key);
    const data = objectOrNull3(value);
    const uid = boss === null ? null : uidOf(boss);
    if (boss === null || data === null || uid === null || call2(boss, "get_isAlive") !== true)
      continue;
    found.push({ uid, boss, data });
  }
  return found;
}
function shown(button) {
  const counter = objectOrNull3(button);
  const component = counter === null ? null : objectOrNull3(counter.field("_button").value);
  const go = component === null ? null : objectOrNull3(call2(component, "get_gameObject"));
  return go !== null && call2(go, "get_activeInHierarchy") === true ? component : null;
}
function gridOf(tile) {
  return [call2(tile, "get_row"), call2(tile, "get_col")];
}
function describe4(entry) {
  const destroyed = new Set(setItems(entry.data.field("destroyedFirewallTiles").value).map(handleOf));
  const buttons = /* @__PURE__ */ new Map();
  for (const { key, value } of dictionaryEntries(entry.data.field("tileButtonMap").value)) {
    const tile = objectOrNull3(key);
    if (tile !== null)
      buttons.set(handleOf(tile), value);
  }
  const counters = /* @__PURE__ */ new Map();
  for (const { key, value } of dictionaryEntries(entry.data.field("wallClickCounterDataMap").value)) {
    const tile = objectOrNull3(key);
    const counter = value;
    if (tile === null || counter === null || counter instanceof Il2Cpp.Object && counter.handle.isNull())
      continue;
    counters.set(handleOf(tile), {
      clicks: counter.field("clickCount").value,
      required: counter.field("requiredClickCount").value
    });
  }
  const tiles = setItems(entry.data.field("firewallTiles").value).map((tile) => {
    const counter = counters.get(handleOf(tile));
    return {
      tile: gridOf(tile),
      destroyed: destroyed.has(handleOf(tile)),
      clicks: counter?.clicks ?? null,
      required: counter?.required ?? null,
      button: shown(buttons.get(handleOf(tile))) !== null
    };
  });
  tiles.sort((a, b2) => a.tile[0] - b2.tile[0] || a.tile[1] - b2.tile[1]);
  return { boss_uid: entry.uid, total: tiles.length, destroyed: destroyed.size, tiles };
}
function clickOutcome(battle, target) {
  const manager = findManager(battle);
  if (manager === null)
    return "no_manager";
  const bosses = bossesOf(manager);
  let button = null;
  if ("boss" in target) {
    const entry = bosses.find((item) => item.uid === target.boss);
    if (entry === void 0)
      return "no_boss";
    for (const { key, value } of dictionaryEntries(manager.field("m_bossClickCounterButtonMap").value)) {
      const owner = objectOrNull3(key);
      if (owner !== null && handleOf(owner) === handleOf(entry.boss))
        button = value;
    }
  } else {
    const [row, col] = target.tile;
    let isFirewall = false;
    for (const entry of bosses) {
      const tile = setItems(entry.data.field("firewallTiles").value).find((item) => {
        const [r, c] = gridOf(item);
        return r === row && c === col;
      });
      if (tile === void 0)
        continue;
      isFirewall = true;
      for (const { key, value } of dictionaryEntries(entry.data.field("tileButtonMap").value)) {
        const owner = objectOrNull3(key);
        if (owner !== null && handleOf(owner) === handleOf(tile) && shown(value) !== null)
          button = value;
      }
    }
    if (!isFirewall)
      return "no_tile";
  }
  const component = shown(button);
  if (component === null)
    return "no_button";
  const go = objectOrNull3(call2(component, "get_gameObject"));
  return go === null ? "no_button" : pressLike(go, { label: "mech.firewall.click" }).route;
}
function adapter3() {
  return {
    battle() {
      const battle = battleController();
      return battle === null ? null : { playing: call2(battle, "get_isPlaying") === true };
    },
    firewall() {
      const battle = battleController();
      const manager = battle === null ? null : findManager(battle);
      return manager === null ? null : bossesOf(manager).map(describe4);
    },
    click(target) {
      const battle = battleController();
      return battle === null ? "no_manager" : clickOutcome(battle, target);
    }
  };
}

// src/assist/ops_cmd_battle.ts
var ops_cmd_battle_exports = {};
__export(ops_cmd_battle_exports, {
  commands: () => commands5
});
var ASM6 = "Assembly-CSharp";
var COMMON2 = "Torappu.Common";
var BATTLE5 = `${ASM6}:Torappu.Battle.BattleController`;
var MANAGER4 = `${ASM6}:Torappu.Battle.UnitManager`;
var DECK = `${ASM6}:Torappu.Battle.Deck`;
var CARD = `${DECK}+Card`;
var CHARACTER = `${ASM6}:Torappu.Battle.Character`;
var UI = `${ASM6}:Torappu.Battle.UI.UIController`;
var TOP_BAR = `${ASM6}:Torappu.Battle.UI.UITopBar`;
var MASK = `${COMMON2}:Torappu.BattleFunctionDisableMask`;
var MAX_CARD = 4294967295;
var MAX_UID3 = 2147483647;
var STATE_SYMBOLS = ["NONE", "READY", "USING", "RESPAWNING", "QUEUING"].map((name) => `${CARD}+State::${name}`);
var SIDE_SYMBOL = `${COMMON2}:Torappu.PlayerSide::DEFAULT`;
var BATTLE_INSTANCE = `${BATTLE5}::get_instanceOrNull/0`;
var BASE_SYMBOLS = [BATTLE_INSTANCE, `${BATTLE5}::get_isPlaying/0`];
var ACTION_SYMBOLS = [...BASE_SYMBOLS, `${BATTLE5}::get_isAutoReplayOn/0`];
var TILE_SYMBOLS = [`${BATTLE5}::get_map/0`, `${ASM6}:Torappu.Battle.Map::GetTile/2`, `${ASM6}:Torappu.Battle.Map::_tiles`];
var UNIT_SYMBOLS = [
  `${BATTLE5}::get_unitManager/0`,
  `${MANAGER4}::<characters>k__BackingField`,
  `${MANAGER4}::<enemies>k__BackingField`,
  `${MANAGER4}::<neutralUnits>k__BackingField`,
  `${ASM6}:Torappu.Battle.BObject::get_instanceUid/0`,
  `${ASM6}:Torappu.Battle.Entity::get_isAlive/0`,
  `${CHARACTER}::get_isMine/0`,
  `${ASM6}:Torappu.Battle.BObject::get_side/0`,
  `${ASM6}:Torappu.Battle.SideType::ALLY`
];
var UI_INSTANCE = `${UI}::get_instanceOrNull/0`;
var HAS_FUNCTION = `${UI}::HasFunction/1`;
var MENU_MASKS = [`${MASK}::CHARACTER_MENU`, `${MASK}::CHARACTER_MENU_PANEL`];
var CARDS_SYMBOLS = [
  BATTLE_INSTANCE,
  `${BATTLE5}::GetDeck/1`,
  `${BATTLE5}::GetCost/1`,
  `${DECK}::get_cards/0`,
  `${CARD}::get_uniqueId/0`,
  `${CARD}::get_state/0`,
  `${CARD}::get_cost/0`,
  `${CARD}::get_data/0`,
  `${CARD}::get_remainingCnt/0`,
  `${CARD}::get_readyToSpawn/0`,
  `${ASM6}:Torappu.Battle.BattleEntityData::id`,
  ...STATE_SYMBOLS,
  SIDE_SYMBOL
];
var DIRECTIONS = ["UP", "DOWN", "LEFT", "RIGHT"].map((name) => `${COMMON2}:Torappu.SharedConsts+Direction::${name}`);
var DEPLOY_SYMBOLS = [
  ...ACTION_SYMBOLS,
  ...TILE_SYMBOLS,
  `${BATTLE5}::GetDeck/1`,
  `${BATTLE5}::IsCostEnough/2`,
  `${BATTLE5}::PlayerOp_Spawn/3`,
  `${DECK}::get_cards/0`,
  `${CARD}::get_uniqueId/0`,
  `${CARD}::get_data/0`,
  `${CARD}::get_cost/0`,
  `${CARD}::get_playerSide/0`,
  `${CARD}::get_isAvailable/0`,
  `${CARD}::get_readyToSpawn/0`,
  `${CARD}::get_buildCondition/0`,
  `${CARD}::CheckBuildable/4`,
  `${ASM6}:Torappu.Battle.Tile::GetCharacter/0`,
  `${ASM6}:Torappu.Battle.BuildCondition::CanBuildOrOverlap/3`,
  `${ASM6}:Torappu.Battle.BattleEntityData::id`,
  SIDE_SYMBOL,
  ...DIRECTIONS
];
var SKILL_SYMBOLS = [
  ...ACTION_SYMBOLS,
  ...UNIT_SYMBOLS,
  UI_INSTANCE,
  HAS_FUNCTION,
  ...MENU_MASKS,
  `${BATTLE5}::PlayerOp_TrigSkill/2`,
  `${CHARACTER}::get_hasSkill/0`,
  `${CHARACTER}::get_skill/0`,
  `${ASM6}:Torappu.Battle.BasicSkill::IsOpTriggerable/1`,
  SIDE_SYMBOL
];
var RETREAT_SYMBOLS = [
  ...ACTION_SYMBOLS,
  ...UNIT_SYMBOLS,
  UI_INSTANCE,
  HAS_FUNCTION,
  ...MENU_MASKS,
  `${MASK}::WITHDRAWABLE_PANEL`,
  `${BATTLE5}::PlayerOp_Withdraw/1`,
  `${CHARACTER}::get_manuallyWithdrawable/0`,
  `${ASM6}:Torappu.Battle.Entity::get_aliveOrDying/0`,
  `${ASM6}:Torappu.Battle.Entity::get_unfinished/0`
];
var TAP_SYMBOLS = [
  ...BASE_SYMBOLS,
  ...TILE_SYMBOLS,
  UI_INSTANCE,
  `${BATTLE5}::OnTileClicked/1`,
  `${UI}::get_eventPool/0`,
  `${COMMON2}:Torappu.EventPool\`1::Emit/2`,
  `${UI}+Event::ON_TILE_CLICKED`
];
var SPEED_SYMBOLS = [
  ...BASE_SYMBOLS,
  UI_INSTANCE,
  HAS_FUNCTION,
  `${UI}::get_topbar/0`,
  `${TOP_BAR}::set_speedLevel/1`,
  `${MASK}::SPEED_SWITCHER_BUTTON_INTERACT`,
  `${ASM6}:Torappu.Battle.SpeedLevel::STANDARD`,
  `${ASM6}:Torappu.Battle.SpeedLevel::FAST`
];
var PAUSE_SYMBOLS = [
  ...BASE_SYMBOLS,
  `${BATTLE5}::get_isPaused/0`,
  UI_INSTANCE,
  HAS_FUNCTION,
  `${UI}::get_topbar/0`,
  `${UI}::SetPaused/3`,
  `${TOP_BAR}::_pauseButton`,
  `${ASM6}:Torappu.UI.UISwitchToggle::set_isOn/1`,
  `${MASK}::PAUSE_BUTTON_INTERACT`
];
var notInBattle3 = () => new OpsError("bad_state", "not in a battle", { reason: "not_in_battle" });
var notPlaying = () => new OpsError("bad_state", "the battle is not playing", { reason: "not_playing" });
var autoReplay = () => new OpsError("bad_state", "the battle is an auto replay", { reason: "auto_replay" });
var state2 = (reason, text5) => new OpsError("bad_state", text5, { reason });
var gone = (what) => new OpsError("not_found", `no such ${what}`, { what });
var noBattleUi = () => state2("no_battle_ui", "there is no UIController instance");
function playGate(game2) {
  const battle = game2.battle();
  if (battle === null)
    return notInBattle3();
  if (!battle.playing)
    return notPlaying();
  return null;
}
function actionGate(game2) {
  return playGate(game2) ?? (game2.autoReplay() ? autoReplay() : null);
}
var cards = {
  op: "battle.cards",
  fidelity: "read",
  il2cpp: true,
  symbols: CARDS_SYMBOLS,
  parse(args) {
    onlyKeys(args, []);
    return {};
  },
  async run(ctx) {
    const found = await ctx.main((game2) => game2.inBattle() ? game2.cards() : null);
    if (found === null)
      throw notInBattle3();
    return { cards: found.cards, cost: found.cost };
  }
};
var deploy = {
  op: "battle.deploy",
  fidelity: "low",
  il2cpp: true,
  symbols: DEPLOY_SYMBOLS,
  parse(args) {
    onlyKeys(args, ["card", "tile", "dir"]);
    const card = typeof args.card === "string" ? argStr(args, "card", 1, 64) : argInt(args, "card", 0, MAX_CARD);
    return { card, tile: argTile(args, "tile"), dir: argEnum(args, "dir", ["up", "down", "left", "right"]) };
  },
  async run(ctx, params) {
    const outcome = await ctx.main((game2) => {
      const gate = actionGate(game2);
      if (gate !== null)
        return gate;
      const picked = game2.findCard(params.card);
      const checks = picked === null ? null : game2.cardChecks(picked);
      if (picked === null || checks === null)
        return gone("card");
      if (!checks.available)
        return state2("card_not_ready", "the card is not available");
      if (!checks.costEnough)
        return state2("cost", "not enough cost");
      if (!checks.readyToSpawn)
        return state2("deploy_limit", "the card cannot be deployed now (deploy limit)");
      if (!game2.tileExists(params.tile))
        return gone("tile");
      if (game2.tileOccupied(picked, params.tile))
        return state2("tile_occupied", "the tile is occupied");
      if (!game2.tileBuildable(picked, params.tile))
        return state2("tile_not_buildable", "the card cannot be placed on the tile");
      if (!game2.spawn(picked, params.dir, params.tile))
        return state2("rejected", "the game refused the deploy");
      return picked;
    });
    if (outcome instanceof OpsError)
      throw outcome;
    return { queued: true, card: outcome };
  }
};
var skill = {
  op: "battle.skill",
  fidelity: "low",
  il2cpp: true,
  symbols: SKILL_SYMBOLS,
  parse(args) {
    onlyKeys(args, ["unit"]);
    return { unit: argInt(args, "unit", 0, MAX_UID3) };
  },
  async run(ctx, params) {
    const outcome = await ctx.main((game2) => {
      const gate = actionGate(game2);
      if (gate !== null)
        return gate;
      const unit = game2.unit(params.unit);
      if (unit === null)
        return gone("unit");
      if (!unit.character || !unit.mine)
        return state2("not_ally", "the unit is not an ally character");
      if (!game2.uiReady())
        return noBattleUi();
      const shown3 = game2.functionEnabled("menu") && game2.functionEnabled("menuPanel");
      if (!shown3 || !game2.skillReady(params.unit))
        return state2("skill_not_ready", "the skill cannot be triggered now");
      if (!game2.trigSkill(params.unit, null))
        return state2("rejected", "the game refused the skill");
      return null;
    });
    if (outcome !== null)
      throw outcome;
    return { queued: true };
  }
};
var retreat = {
  op: "battle.retreat",
  fidelity: "low",
  il2cpp: true,
  symbols: RETREAT_SYMBOLS,
  parse(args) {
    onlyKeys(args, ["unit"]);
    return { unit: argInt(args, "unit", 0, MAX_UID3) };
  },
  async run(ctx, params) {
    const outcome = await ctx.main((game2) => {
      const gate = actionGate(game2);
      if (gate !== null)
        return gate;
      const unit = game2.unit(params.unit);
      if (unit === null)
        return gone("unit");
      if (!unit.character || !unit.mine)
        return state2("not_ally", "the unit is not an ally character");
      if (!game2.uiReady())
        return noBattleUi();
      const shown3 = game2.functionEnabled("menu") && game2.functionEnabled("menuPanel") && game2.functionEnabled("withdraw");
      const checks = shown3 ? game2.withdrawChecks(params.unit) : null;
      const withdrawable = checks !== null && checks.manuallyWithdrawable && checks.aliveOrDying && checks.unfinished;
      if (!withdrawable)
        return state2("not_withdrawable", "the withdraw panel would not let a player withdraw this unit");
      if (!game2.withdraw(params.unit))
        return state2("rejected", "the game refused the withdraw");
      return null;
    });
    if (outcome !== null)
      throw outcome;
    return { queued: true };
  }
};
var tap = {
  op: "battle.tap",
  fidelity: "low",
  il2cpp: true,
  symbols: TAP_SYMBOLS,
  parse(args) {
    onlyKeys(args, ["tile"]);
    return { tile: argTile(args, "tile") };
  },
  async run(ctx, params) {
    const outcome = await ctx.main((game2) => {
      const gate = playGate(game2);
      if (gate !== null)
        return gate;
      if (!game2.tileExists(params.tile))
        return gone("tile");
      if (!game2.uiReady())
        return noBattleUi();
      game2.raiseTileEvent(params.tile);
      game2.clickTile(params.tile);
      return null;
    });
    if (outcome !== null)
      throw outcome;
    return { dispatched: true };
  }
};
var speed = {
  op: "battle.speed",
  fidelity: "low",
  il2cpp: true,
  symbols: SPEED_SYMBOLS,
  parse(args) {
    onlyKeys(args, ["level"]);
    return { level: argEnum(args, "level", ["1x", "2x"]) };
  },
  async run(ctx, params) {
    const outcome = await ctx.main((game2) => {
      const gate = playGate(game2);
      if (gate !== null)
        return gate;
      if (!game2.uiReady())
        return noBattleUi();
      if (!game2.functionEnabled("speed"))
        return state2("speed_disabled", "the speed button is disabled");
      game2.setSpeedLevel(params.level === "1x" ? "STANDARD" : "FAST");
      return null;
    });
    if (outcome !== null)
      throw outcome;
    return { level: params.level };
  }
};
var pause = {
  op: "battle.pause",
  fidelity: "low",
  il2cpp: true,
  symbols: PAUSE_SYMBOLS,
  parse(args) {
    onlyKeys(args, ["paused"]);
    return { paused: argBool(args, "paused") };
  },
  async run(ctx, params) {
    const outcome = await ctx.main((game2) => {
      const gate = playGate(game2);
      if (gate !== null)
        return gate;
      if (!game2.uiReady())
        return noBattleUi();
      if (!game2.functionEnabled("pause"))
        return state2("pause_disabled", "the pause button is disabled");
      const accepted = game2.setPaused(params.paused, false, false);
      game2.syncPauseToggle();
      if (!accepted)
        return state2("guide_mode", "the game ignored the pause request (guide mode)");
      return game2.isPaused();
    });
    if (outcome instanceof OpsError)
      throw outcome;
    return { paused: outcome };
  }
};
var commands5 = [cards, deploy, skill, retreat, tap, speed, pause];

// src/assist/ops_game_battle.ts
var ASM7 = "Assembly-CSharp";
var COMMON3 = "Torappu.Common";
var SIDE3 = `${COMMON3}:Torappu.PlayerSide`;
var BATTLE_SIDE = `${ASM7}:Torappu.Battle.SideType`;
var DIRECTION = `${COMMON3}:Torappu.SharedConsts+Direction`;
var MASK2 = `${COMMON3}:Torappu.BattleFunctionDisableMask`;
var CARD_STATE = `${ASM7}:Torappu.Battle.Deck+Card+State`;
var SPEED_LEVEL = `${ASM7}:Torappu.Battle.SpeedLevel`;
var UI_EVENT = `${ASM7}:Torappu.Battle.UI.UIController+Event`;
var UI2 = `${ASM7}:Torappu.Battle.UI.UIController`;
var CHARACTER2 = `${ASM7}:Torappu.Battle.Character`;
var SIDE_TYPE = "Torappu.PlayerSide";
var FUNCTION_MASKS = {
  pause: "PAUSE_BUTTON_INTERACT",
  speed: "SPEED_SWITCHER_BUTTON_INTERACT",
  withdraw: "WITHDRAWABLE_PANEL",
  menu: "CHARACTER_MENU",
  menuPanel: "CHARACTER_MENU_PANEL"
};
var DIRECTION_NAMES = { up: "UP", down: "DOWN", left: "LEFT", right: "RIGHT" };
var CARD_STATES = ["NONE", "READY", "USING", "RESPAWNING", "QUEUING"];
var stateNames = null;
function member(symbol, name) {
  const value = enumMember(symbol, name);
  if (value === null)
    throw new Error(`enum member missing: ${name}`);
  return value;
}
var deckMethod = null;
function deckOf(battle) {
  if (deckMethod === null) {
    for (const level of battle.class.hierarchy()) {
      const found = level.methods.find((m) => m.name === "GetDeck" && m.parameterCount === 1 && m.parameters[0].type.name === SIDE_TYPE);
      if (found !== void 0) {
        deckMethod = found;
        break;
      }
    }
    if (deckMethod === null)
      throw new Error("method missing: BattleController::GetDeck(PlayerSide)");
  }
  return objectOrNull3(deckMethod.bind(battle).invoke(member(SIDE3, "DEFAULT")));
}
function cardList(battle) {
  const deck = deckOf(battle);
  const array = deck === null ? null : call2(deck, "get_cards");
  const found = [];
  if (array === null || array.handle.isNull())
    return found;
  for (const item of array) {
    const card = objectOrNull3(item);
    if (card !== null)
      found.push(card);
  }
  return found;
}
function cardByUid(battle, uid) {
  return cardList(battle).find((card) => call2(card, "get_uniqueId") === uid) ?? null;
}
function cardIdOf(card) {
  const data = objectOrNull3(call2(card, "get_data"));
  const id = data === null ? null : data.field("id").value;
  return id === null ? null : id.content;
}
function stateName(value) {
  if (stateNames === null) {
    stateNames = /* @__PURE__ */ new Map();
    for (const name of CARD_STATES) {
      const known = enumMember(CARD_STATE, name);
      if (known !== null)
        stateNames.set(known, name);
    }
  }
  if (value === null)
    throw new Error("card state unreadable");
  return stateNames.get(value) ?? String(value);
}
function describeCard(card) {
  const id = cardIdOf(card);
  const remaining = call2(card, "get_remainingCnt");
  return {
    uid: call2(card, "get_uniqueId"),
    char_id: id ?? "",
    cost: call2(card, "get_cost"),
    state: stateName(enumValue(call2(card, "get_state"))),
    remaining: typeof remaining === "number" ? remaining : null,
    ready: call2(card, "get_readyToSpawn") === true
  };
}
function tileOf(battle, tile) {
  const found = tileAt(battle, tile[0], tile[1]);
  if (found === null)
    throw new Error("tile is not on the map");
  return found;
}
function isCharacter(unit) {
  const klass = classOf(CHARACTER2);
  if (klass === null)
    return false;
  for (const level of unit.class.hierarchy()) {
    if (level.handle.equals(klass.handle))
      return true;
  }
  return false;
}
function uiController() {
  return singleton(UI2);
}
function requireUi() {
  const ui = uiController();
  if (ui === null)
    throw new Error("no UIController instance");
  return ui;
}
function topBar(ui) {
  const bar = objectOrNull3(call2(ui, "get_topbar"));
  if (bar === null)
    throw new Error("no UITopBar");
  return bar;
}
function requireBattle() {
  const battle = battleController();
  if (battle === null)
    throw new Error("no BattleController");
  return battle;
}
function characterOf(uid) {
  const unit = unitByUid(requireBattle(), uid);
  if (unit === null)
    throw new Error("unit is gone");
  return unit;
}
function adapter4() {
  return {
    inBattle: () => battleController() !== null,
    battle() {
      const battle = battleController();
      return battle === null ? null : { playing: call2(battle, "get_isPlaying") === true };
    },
    autoReplay: () => call2(requireBattle(), "get_isAutoReplayOn") === true,
    cards() {
      const battle = requireBattle();
      const cost = call2(battle, "GetCost", 1, member(SIDE3, "DEFAULT"));
      return { cards: cardList(battle).map(describeCard), cost: typeof cost === "number" ? cost : null };
    },
    findCard(card) {
      for (const item of cardList(requireBattle())) {
        const uid = call2(item, "get_uniqueId");
        if (typeof card === "number" ? uid === card : cardIdOf(item) === card)
          return uid;
      }
      return null;
    },
    cardChecks(uid) {
      const battle = requireBattle();
      const card = cardByUid(battle, uid);
      if (card === null)
        return null;
      const side = enumValue(call2(card, "get_playerSide"));
      if (side === null)
        throw new Error("card side unreadable");
      return {
        available: call2(card, "get_isAvailable") === true,
        costEnough: call2(battle, "IsCostEnough", 2, call2(card, "get_cost"), side) === true,
        readyToSpawn: call2(card, "get_readyToSpawn") === true
      };
    },
    tileExists(tile) {
      return tileAt(requireBattle(), tile[0], tile[1]) !== null;
    },
    tileOccupied(uid, tile) {
      const battle = requireBattle();
      const card = cardByUid(battle, uid);
      const found = tileOf(battle, tile);
      if (card === null || objectOrNull3(call2(found, "GetCharacter")) === null)
        return false;
      const condition = call2(card, "get_buildCondition");
      if (condition === null)
        throw new Error("card has no build condition");
      return call2(condition, "CanBuildOrOverlap", 3, found, call2(card, "get_data"), true) !== true;
    },
    tileBuildable(uid, tile) {
      const battle = requireBattle();
      const card = cardByUid(battle, uid);
      return card !== null && call2(card, "CheckBuildable", 4, tileOf(battle, tile), true, true, false) === true;
    },
    spawn(uid, dir, tile) {
      const battle = requireBattle();
      return call2(battle, "PlayerOp_Spawn", 3, uid, member(DIRECTION, DIRECTION_NAMES[dir]), tileOf(battle, tile)) === true;
    },
    unit(uid) {
      const unit = unitByUid(requireBattle(), uid);
      if (unit === null || call2(unit, "get_isAlive") !== true)
        return null;
      if (!isCharacter(unit))
        return { character: false, mine: false };
      const mine = call2(unit, "get_isMine") === true && enumValue(call2(unit, "get_side")) === member(BATTLE_SIDE, "ALLY");
      return { character: true, mine };
    },
    skillReady(uid) {
      const unit = characterOf(uid);
      const skill2 = call2(unit, "get_hasSkill") === true ? objectOrNull3(call2(unit, "get_skill")) : null;
      return skill2 !== null && call2(skill2, "IsOpTriggerable", 1, member(SIDE3, "DEFAULT")) === true;
    },
    withdrawChecks(uid) {
      const unit = characterOf(uid);
      return {
        manuallyWithdrawable: call2(unit, "get_manuallyWithdrawable") === true,
        aliveOrDying: call2(unit, "get_aliveOrDying") === true,
        unfinished: call2(unit, "get_unfinished") === true
      };
    },
    trigSkill(uid, extraInfo) {
      const unit = characterOf(uid);
      return call2(requireBattle(), "PlayerOp_TrigSkill", 2, unit, extraInfo ?? NULL) === true;
    },
    withdraw(uid) {
      const unit = characterOf(uid);
      return call2(requireBattle(), "PlayerOp_Withdraw", 1, unit) === true;
    },
    uiReady() {
      return uiController() !== null;
    },
    functionEnabled(fn) {
      return call2(requireUi(), "HasFunction", 1, member(MASK2, FUNCTION_MASKS[fn])) === true;
    },
    raiseTileEvent(tile) {
      const found = tileOf(requireBattle(), tile);
      const pool = objectOrNull3(call2(requireUi(), "get_eventPool"));
      if (pool === null)
        throw new Error("no UI event pool");
      call2(pool, "Emit", 2, member(UI_EVENT, "ON_TILE_CLICKED"), found);
    },
    clickTile(tile) {
      const battle = requireBattle();
      call2(battle, "OnTileClicked", 1, tileOf(battle, tile));
    },
    setSpeedLevel(level) {
      call2(topBar(requireUi()), "set_speedLevel", 1, member(SPEED_LEVEL, level));
    },
    setPaused(paused, quiet, force) {
      return call2(requireUi(), "SetPaused", 3, paused, quiet, force) === true;
    },
    syncPauseToggle() {
      const battle = requireBattle();
      const toggle = objectOrNull3(topBar(requireUi()).field("_pauseButton").value);
      if (toggle === null)
        throw new Error("no pause toggle");
      call2(toggle, "set_isOn", 1, call2(battle, "get_isPaused") === true);
    },
    isPaused() {
      return call2(requireBattle(), "get_isPaused") === true;
    }
  };
}

// src/assist/ops_cmd_nav.ts
var ops_cmd_nav_exports = {};
__export(ops_cmd_nav_exports, {
  LOCK_MEMBER: () => LOCK_MEMBER,
  ROUTE_TARGETS: () => ROUTE_TARGETS,
  commands: () => commands6
});
var ROUTE_TARGETS = [
  "HOME",
  "CHAR_REPO",
  "HANDBOOK",
  "STAGE",
  "BUILDING",
  "RECRUIT_GACHA",
  "RECRUIT_BUILD",
  "SHOP",
  "MISSION",
  "FRIEND",
  "BUILDING_MANUF",
  "BUILDING_WORKSHOP",
  "BUILDING_TRADE",
  "INFO_HOLDER"
];
var LOCK_MEMBER = {
  SHOP: "SHOP_ENTRY",
  FRIEND: "FRIEND_ENTRY",
  MISSION: "MISSION",
  HANDBOOK: "INFO_ENTRY",
  BUILDING: "BUILDING_ENTRY",
  BUILDING_MANUF: "BUILDING_ENTRY",
  BUILDING_WORKSHOP: "BUILDING_ENTRY",
  BUILDING_TRADE: "BUILDING_ENTRY"
};
var ASM8 = "Assembly-CSharp";
var UI3 = `${ASM8}:Torappu.UI`;
var FLOW2 = `${ASM8}:Torappu.GameFlowController`;
var PAGES2 = `${UI3}.UIPageController`;
var ROUTE = `${UI3}.UIRouteUtil`;
var TRANSIT_SYMBOLS = [
  `${FLOW2}::get_instanceOrNull/0`,
  `${FLOW2}::get_isTransiting/0`,
  `${PAGES2}::get_instanceOrNull/0`,
  `${PAGES2}::get_isTransiting/0`
];
var PAGE_LIST_SYMBOLS = [`${PAGES2}::get_instanceOrNull/0`, `${PAGES2}::m_router`];
function bad(reason, message2) {
  return new OpsError("bad_state", message2, { reason });
}
function transiting() {
  return bad("transiting", "the scene or the page is transiting");
}
var routeStage = {
  op: "route.stage",
  fidelity: "low",
  il2cpp: true,
  symbols: [...TRANSIT_SYMBOLS, `${ASM8}:Torappu.StageDataUtil::CheckIfPlayerStageAvail/1`, `${ROUTE}::RouteToStage/2`],
  parse(args) {
    onlyKeys(args, ["stage_id", "zone_id"]);
    return { stageId: argStr(args, "stage_id", 1, 64), zoneId: argStr(args, "zone_id", 1, 64) };
  },
  async run(ctx, params) {
    await ctx.main((game2) => {
      if (game2.transiting())
        throw transiting();
      if (!game2.stageAvailable(params.stageId))
        throw bad("stage_locked", `stage ${params.stageId} is not available`);
      game2.routeStage(params.zoneId, params.stageId);
    });
    return { routed: true };
  }
};
var routeActivity = {
  op: "route.activity",
  fidelity: "low",
  il2cpp: true,
  symbols: [...TRANSIT_SYMBOLS, `${UI3}.ActivityUtil::CheckIfActivityUnlocked/2`, `${ROUTE}::RouteToStageActivity/1`],
  parse(args) {
    onlyKeys(args, ["activity_id"]);
    return { activityId: argStr(args, "activity_id", 1, 64) };
  },
  async run(ctx, params) {
    await ctx.main((game2) => {
      if (game2.transiting())
        throw transiting();
      const alert = game2.activityLock(params.activityId);
      if (alert !== null)
        throw bad("locked", (alert === "" ? `activity ${params.activityId} is locked` : alert).slice(0, 300));
      game2.routeActivity(params.activityId);
    });
    return { routed: true };
  }
};
var routeTarget = {
  op: "route.target",
  fidelity: "low",
  il2cpp: true,
  symbols: [
    ...TRANSIT_SYMBOLS,
    `${UI3}.UIGuideController::CheckIfUnlocked/1`,
    `${ROUTE}::RouteToTarget/2`,
    `${UI3}.UIRouteTarget`,
    `${UI3}.UILockTarget`
  ],
  parse(args) {
    onlyKeys(args, ["target"]);
    return { target: argEnum(args, "target", ROUTE_TARGETS) };
  },
  async run(ctx, params) {
    const target = params.target;
    const routed = await ctx.main((game2) => {
      if (!game2.hasRouteTarget(target)) {
        throw new OpsError("unsupported", `UIRouteTarget::${target} is missing`, { missing: [`UIRouteTarget::${target}`] });
      }
      const lock = LOCK_MEMBER[target];
      const open = lock === void 0 ? true : game2.unlocked(lock);
      if (open === null) {
        throw new OpsError("unsupported", `UILockTarget::${lock} is missing`, { missing: [`UILockTarget::${lock}`] });
      }
      if (game2.transiting())
        throw transiting();
      if (!open)
        throw bad("locked", target);
      return game2.routeTarget(target);
    });
    return { routed };
  }
};
var routePage = {
  op: "route.page",
  fidelity: "medium",
  il2cpp: true,
  symbols: [...TRANSIT_SYMBOLS, ...PAGE_LIST_SYMBOLS, `${PAGES2}::OpenPage/1`],
  parse(args) {
    onlyKeys(args, ["name"]);
    return { name: argStr(args, "name", 1, 128) };
  },
  async run(ctx, params) {
    await ctx.main((game2) => {
      if (game2.transiting())
        throw transiting();
      if (!game2.hasPageController())
        throw bad("transiting", "there is no page controller");
      const names = game2.pageNames();
      if (names !== null && !names.includes(params.name)) {
        throw new OpsError("not_found", `no page named ${params.name}`, { what: "page" });
      }
      game2.openPage(params.name);
    });
    return { opened: true };
  }
};
var pages = {
  op: "pages",
  fidelity: "read",
  il2cpp: true,
  symbols: PAGE_LIST_SYMBOLS,
  parse(args) {
    onlyKeys(args, []);
    return null;
  },
  async run(ctx) {
    const names = await ctx.main((game2) => game2.pageNames());
    return { pages: names === null ? [] : [...names].sort() };
  }
};
var back = {
  op: "back",
  fidelity: "medium",
  il2cpp: true,
  symbols: [...TRANSIT_SYMBOLS, `${PAGES2}::m_pageStack`, `${PAGES2}::ClosePage/0`],
  parse(args) {
    onlyKeys(args, []);
    return null;
  },
  async run(ctx) {
    await ctx.main((game2) => {
      if (game2.transiting())
        throw transiting();
      const count = game2.pageStackCount();
      if (count === null || count < 2)
        throw bad("at_root", "there is no page to close");
      game2.closePage();
    });
    return { via: "close_page" };
  }
};
var commands6 = [routeStage, routeActivity, routeTarget, routePage, pages, back];

// src/assist/ops_game_nav.ts
var ASM9 = "Assembly-CSharp";
var UI4 = `${ASM9}:Torappu.UI`;
var FLOW3 = `${ASM9}:Torappu.GameFlowController`;
var PAGES3 = `${UI4}.UIPageController`;
var ROUTE2 = `${UI4}.UIRouteUtil`;
var GUIDE = `${UI4}.UIGuideController`;
var ACTIVITY = `${UI4}.ActivityUtil`;
var STAGE_UTIL = `${ASM9}:Torappu.StageDataUtil`;
var ROUTE_TARGET = `${UI4}.UIRouteTarget`;
var LOCK_TARGET = `${UI4}.UILockTarget`;
var MAX_PAGES = 5e3;
var classMethods = /* @__PURE__ */ new Map();
function live(value) {
  if (value === null || value === void 0 || typeof value !== "object")
    return null;
  const object = value;
  return object.handle.isNull() ? null : object;
}
function text2(value) {
  const object = live(value);
  return object === null ? null : object.content;
}
function str(content) {
  return Il2Cpp.string(content);
}
function methodOf2(classSymbol, name, arity) {
  const key = `${classSymbol}::${name}/${arity}`;
  let found = classMethods.get(key);
  if (found === void 0) {
    const klass = classOf(classSymbol);
    const method5 = klass === null ? null : findMethod(klass, name, arity);
    if (method5 === null)
      throw new Error(`method missing: ${key}`);
    found = method5;
    classMethods.set(key, found);
  }
  return found;
}
function callOnClass(classSymbol, name, arity, ...args) {
  const method5 = methodOf2(classSymbol, name, arity);
  if (method5.isStatic)
    return method5.invoke(...args);
  const receiver = singleton(classSymbol);
  if (receiver === null)
    throw new Error(`no instance for ${classSymbol}::${name}`);
  return method5.bind(receiver).invoke(...args);
}
function read(object, name, arity = 0) {
  const method5 = findMethod(object.class, name, arity);
  if (method5 === null)
    throw new Error(`method missing: ${object.class.name}::${name}/${arity}`);
  return method5.isStatic ? method5.invoke() : method5.bind(object).invoke();
}
function bySuffix(object, tail) {
  for (const level of object.class.hierarchy()) {
    for (const method5 of level.methods) {
      if (!method5.isStatic && method5.parameterCount === 0 && (method5.name === tail || method5.name.endsWith(`.${tail}`))) {
        return method5.bind(object);
      }
    }
  }
  throw new Error(`method missing: ${object.class.name}::${tail}`);
}
function readTrue(object, name) {
  return object !== null && read(object, name) === true;
}
function pageController() {
  return singleton(PAGES3);
}
function fieldObject(object, name) {
  const field2 = object.tryField(name);
  if (field2 === void 0)
    throw new Error(`field missing: ${object.class.name}.${name}`);
  return live(field2.value);
}
function enumeratePageNames(pages2) {
  const router = fieldObject(pages2, "m_router");
  if (router === null)
    return null;
  const iterable = live(bySuffix(router, "EnumPages").invoke());
  if (iterable === null)
    return null;
  const enumerator = live(bySuffix(iterable, "GetEnumerator").invoke());
  if (enumerator === null)
    return null;
  const next = bySuffix(enumerator, "MoveNext");
  const current = bySuffix(enumerator, "get_Current");
  const names = [];
  while (names.length < MAX_PAGES && next.invoke() === true) {
    const config = live(current.invoke());
    const name = config === null ? null : text2(read(config, "GetName"));
    if (name !== null)
      names.push(name);
  }
  return names;
}
function routeValue(name) {
  const value = enumMember(ROUTE_TARGET, name);
  if (value === null)
    throw new Error(`UIRouteTarget::${name} missing`);
  return value;
}
function adapter5() {
  return {
    // Reads of getters on null-checked singletons are exempt from D43.
    transiting: () => readTrue(singleton(FLOW3), "get_isTransiting") || readTrue(pageController(), "get_isTransiting"),
    hasPageController: () => pageController() !== null,
    // D43 arm 3: the body NRE-throws when the dungeon's `stages` or `mainlineBannedStages` is null (0x4909648); a logged-in player holds both.
    stageAvailable: (stageId) => callOnClass(STAGE_UTIL, "CheckIfPlayerStageAvail", 1, str(stageId)) === true,
    // D43 arm 3: `_PageStackParamToStage` was skimmed (0x36ed90c), not proven; the stage id is checked, the zone id is the host's.
    routeStage: (zoneId, stageId) => void callOnClass(ROUTE2, "RouteToStage", 2, str(zoneId), str(stageId)),
    activityLock(activityId) {
      const out = Il2Cpp.reference(str(""));
      const unlocked = callOnClass(ACTIVITY, "CheckIfActivityUnlocked", 2, str(activityId), out);
      return unlocked === true ? null : text2(out.value) ?? "";
    },
    // D43 arm 3 (D55): `RouteToStageActivity` (0x36ebe10) checks nothing; its policy builder is unread; the lock check above has run.
    routeActivity: (activityId) => void callOnClass(ROUTE2, "RouteToStageActivity", 1, str(activityId)),
    hasRouteTarget: (name) => enumMember(ROUTE_TARGET, name) !== null,
    unlocked(member2) {
      const value = enumMember(LOCK_TARGET, member2);
      return value === null ? null : callOnClass(GUIDE, "CheckIfUnlocked", 1, value) === true;
    },
    // D43 arm 3 (D55): `RouteToTarget` (0x36e9ce0); some scene callees are unread; the target is a closed enum member.
    routeTarget: (name) => callOnClass(ROUTE2, "RouteToTarget", 2, routeValue(name), NULL) === true,
    pageNames() {
      const pages2 = pageController();
      return pages2 === null ? null : enumeratePageNames(pages2);
    },
    // D43 arm 3: the name is checked against the page table when it is readable; a page that needs parameters is the caller's.
    openPage: (name) => void callOnClass(PAGES3, "OpenPage", 1, str(name)),
    pageStackCount() {
      const pages2 = pageController();
      if (pages2 === null)
        return null;
      const list3 = fieldObject(pages2, "m_pageStack");
      return list3 === null ? 0 : read(list3, "get_Count");
    },
    // D43 arm 2: 0x35d6fcc and 0x35d704c were read; with two pages or more nothing in the synchronous part throws.
    closePage: () => void callOnClass(PAGES3, "ClosePage", 0)
  };
}

// src/assist/ops_cmd_stage.ts
var ops_cmd_stage_exports = {};
__export(ops_cmd_stage_exports, {
  commands: () => commands7
});
var ASM10 = "Assembly-CSharp";
var CORE2 = "UnityEngine.CoreModule";
var UI5 = "UnityEngine.UI";
var PREVIEW = `${ASM10}:Torappu.UI.Stage.StagePreviewState`;
var SQUAD_HOME = `${ASM10}:Torappu.UI.Squad.SquadHomeState`;
var FRONT_SYMBOLS = [
  `${ASM10}:Torappu.UI.UIPageController::get_activePage/0`,
  `${ASM10}:Torappu.UI.StateEnginePage::get_stateEngine/0`,
  `${ASM10}:Torappu.UI.StateEngine::GetFrontState/0`,
  `${ASM10}:Torappu.UI.StateEngine::m_engineImpl`
];
var CLICK_SYMBOLS2 = [
  ...PRESS_SYMBOLS,
  `${UI5}:UnityEngine.UI.Button`,
  `${UI5}:UnityEngine.UI.Button::get_onClick/0`,
  `${CORE2}:UnityEngine.Component::get_gameObject/0`,
  `${CORE2}:UnityEngine.Component::get_transform/0`,
  `${CORE2}:UnityEngine.Transform::get_root/0`,
  `${CORE2}:UnityEngine.GameObject::GetComponentsInChildren/2`
];
var START_STAGE_SYMBOLS = [
  ...FRONT_SYMBOLS,
  `${PREVIEW}::OnStartBattleClick/0`,
  `${ASM10}:Torappu.UI.Stage.StagePreviewInfoBasicPanel`,
  ...CLICK_SYMBOLS2
];
var SELECT_SYMBOLS = [
  ...FRONT_SYMBOLS,
  `${SQUAD_HOME}::EventOnSquadTabClick/1`,
  `${SQUAD_HOME}::GetSquadGroupViewModel/0`,
  `${SQUAD_HOME}::_stateBean`,
  `${SQUAD_HOME}::_squadGroupController`,
  `${ASM10}:Torappu.UI.Squad.SquadGroupController::_tabs`,
  `${ASM10}:Torappu.UI.Squad.SquadGroupViewModel::squads`,
  `${ASM10}:Torappu.UI.Squad.SquadTabView::EventOnTabClick/0`,
  ...CLICK_SYMBOLS2
];
var START_SQUAD_SYMBOLS = [...FRONT_SYMBOLS, `${SQUAD_HOME}::EventOnStartBattleClick/0`, ...CLICK_SYMBOLS2];
function notOn(reason) {
  return new OpsError("bad_state", reason === "not_on_stage_preview" ? "the front state is not the stage preview" : "the front state is not the squad page", { reason });
}
function settle(op, outcome, reason) {
  if (outcome === "wrong_state")
    throw notOn(reason);
  if (outcome === "not_found")
    throw new OpsError("not_found", "no such squad", { what: "squad" });
  if (outcome === "direct")
    return;
  const refusal = pressRefusal(outcome, op);
  if (refusal !== null)
    throw refusal;
}
var startStage = {
  op: "stage.start",
  fidelity: "low",
  il2cpp: true,
  symbols: START_STAGE_SYMBOLS,
  parse(args) {
    onlyKeys(args, []);
    return null;
  },
  async run(ctx) {
    settle("stage.start", await ctx.main((game2) => game2.startStage()), "not_on_stage_preview");
    return { clicked: true };
  }
};
var selectSquad = {
  op: "squad.select",
  fidelity: "low",
  il2cpp: true,
  symbols: SELECT_SYMBOLS,
  parse(args) {
    onlyKeys(args, ["index"]);
    return { index: argInt(args, "index", 0, 3) };
  },
  async run(ctx, params) {
    settle("squad.select", await ctx.main((game2) => game2.selectSquad(params.index)), "not_on_squad_page");
    return { index: params.index };
  }
};
var startSquad = {
  op: "squad.start",
  fidelity: "low",
  il2cpp: true,
  symbols: START_SQUAD_SYMBOLS,
  parse(args) {
    onlyKeys(args, []);
    return null;
  },
  async run(ctx) {
    settle("squad.start", await ctx.main((game2) => game2.startSquad()), "not_on_squad_page");
    return { clicked: true };
  }
};
var commands7 = [startStage, selectSquad, startSquad];

// src/assist/ops_game_stage.ts
var ASM11 = "Assembly-CSharp";
var CORE3 = "UnityEngine.CoreModule";
var UI6 = "UnityEngine.UI";
var GAME_OBJECT2 = `${CORE3}:UnityEngine.GameObject`;
var COMPONENT = `${CORE3}:UnityEngine.Component`;
var PAGES4 = `${ASM11}:Torappu.UI.UIPageController`;
var ENGINE_PAGE = "Torappu.UI.StateEnginePage";
var PREVIEW_STATE = "Torappu.UI.Stage.StagePreviewState";
var PREVIEW_BASIC_PANEL = "Torappu.UI.Stage.StagePreviewInfoBasicPanel";
var SQUAD_STATE = "Torappu.UI.Squad.SquadHomeState";
var classes = /* @__PURE__ */ new Map();
var methods = /* @__PURE__ */ new Map();
function need(symbol) {
  let klass = classes.get(symbol);
  if (klass === void 0) {
    const found = classOf(symbol);
    if (found === null)
      throw new Error(`class missing: ${symbol}`);
    klass = found;
    classes.set(symbol, klass);
  }
  return klass;
}
function method(classSymbol, name, count, firstType) {
  const key = `${classSymbol}::${name}/${count}/${firstType ?? ""}`;
  let found = methods.get(key);
  if (found === void 0) {
    for (const level of need(classSymbol).hierarchy()) {
      found = level.methods.find((m) => m.name === name && m.parameterCount === count && (firstType === void 0 || m.parameters[0].type.name === firstType));
      if (found !== void 0)
        break;
    }
    if (found === void 0)
      throw new Error(`method missing: ${key}`);
    methods.set(key, found);
  }
  return found;
}
function on(target, instance) {
  return target.bind(instance);
}
function live2(value) {
  if (value === null || value === void 0 || typeof value !== "object")
    return null;
  const object = value;
  return object.handle.isNull() ? null : object;
}
function str2(value) {
  const text5 = value;
  return text5 === null || text5.handle.isNull() ? "" : text5.content ?? "";
}
function call3(object, name, arity = 0, ...args) {
  const found = findMethod(object.class, name, arity);
  if (found === null)
    throw new Error(`method missing: ${object.class.fullName}::${name}/${arity}`);
  return found.isStatic ? found.invoke(...args) : found.bind(object).invoke(...args);
}
function field(object, name) {
  return live2(object.tryField(name)?.value);
}
function isA(object, fullName) {
  for (const level of object.class.hierarchy()) {
    if (level.fullName === fullName)
      return true;
  }
  return false;
}
function frontState() {
  const pages2 = singleton(PAGES4);
  const page = pages2 === null ? null : live2(call3(pages2, "get_activePage"));
  const engine = page === null || !isA(page, ENGINE_PAGE) ? null : live2(call3(page, "get_stateEngine"));
  if (engine === null || field(engine, "m_engineImpl") === null)
    return null;
  return live2(call3(engine, "GetFrontState"));
}
function frontOf(fullName) {
  const front = frontState();
  return front !== null && isA(front, fullName) ? front : null;
}
function gameObjectOf(component) {
  const go = live2(call3(component, "get_gameObject"));
  if (go === null)
    throw new Error(`${component.class.name}: no game object`);
  return go;
}
function listensTo(button, matchesTarget, handler) {
  const onClick = live2(call3(button, "get_onClick"));
  const group = onClick === null ? null : field(onClick, "m_PersistentCalls");
  const calls = group === null ? null : field(group, "m_Calls");
  if (calls === null)
    return false;
  const count = call3(calls, "get_Count");
  for (let i = 0; i < count; i++) {
    const entry = live2(call3(calls, "get_Item", 1, i));
    if (entry === null)
      continue;
    const target = field(entry, "m_Target");
    if (target === null || !matchesTarget(target))
      continue;
    if (str2(entry.tryField("m_MethodName")?.value) === handler)
      return true;
  }
  return false;
}
var warned3 = /* @__PURE__ */ new Set();
function warnOnce3(error) {
  const text5 = error instanceof Error ? error.message : String(error);
  if (warned3.has(text5))
    return;
  warned3.add(text5);
  console.warn(`[ops] stage: reading a button's listeners failed: ${text5}`);
}
function buttonsIn(scope, matchesTarget, handler) {
  const type = need(`${UI6}:UnityEngine.UI.Button`).type.object;
  const found = method(GAME_OBJECT2, "GetComponentsInChildren", 2, "System.Type");
  const buttons = on(found, scope).invoke(type, true);
  const matching = [];
  for (const item of buttons) {
    const button = live2(item);
    if (button === null)
      continue;
    try {
      if (listensTo(button, matchesTarget, handler))
        matching.push(button);
    } catch (error) {
      warnOnce3(error);
    }
  }
  return matching;
}
function shown2(button) {
  return call3(gameObjectOf(button), "get_activeInHierarchy");
}
function pageRoot(go) {
  const transform = live2(call3(go, "get_transform"));
  const root = transform === null ? null : live2(call3(transform, "get_root"));
  return root === null ? null : gameObjectOf(root);
}
function findButton(owner, handler) {
  const own = gameObjectOf(owner);
  const matchesOwner = (target) => target.handle.equals(owner.handle);
  const found = buttonsIn(own, matchesOwner, handler);
  if (!found.some(shown2)) {
    const root = pageRoot(own);
    if (root !== null)
      found.push(...buttonsIn(root, matchesOwner, handler));
  }
  return found.find(shown2) ?? found[0] ?? null;
}
function click2(owner, handler, op, direct) {
  const button = findButton(owner, handler);
  if (button === null) {
    direct();
    return "direct";
  }
  return pressLike(gameObjectOf(button), { label: op }).route;
}
function requireField(object, name) {
  const value = field(object, name);
  if (value === null)
    throw new Error(`${object.class.name}.${name} is null`);
  return value;
}
function tabViews(state3) {
  const tabs = requireField(requireField(state3, "_squadGroupController"), "_tabs");
  const bean = field(state3, "_stateBean");
  const model = bean !== null && field(bean, "squadGroupProperty") !== null ? live2(call3(state3, "GetSquadGroupViewModel")) : null;
  const squads = model === null ? null : model.tryField("squads")?.value;
  const known = squads === void 0 || squads === null || squads.handle.isNull() ? tabs.length : squads.length;
  return { tabs, count: Math.min(known, tabs.length) };
}
function adapter6() {
  return {
    startStage() {
      const state3 = frontOf(PREVIEW_STATE);
      if (state3 === null)
        return "wrong_state";
      const root = pageRoot(gameObjectOf(state3));
      const buttons = root === null ? [] : buttonsIn(root, (target) => isA(target, PREVIEW_BASIC_PANEL), "OnStartBattle");
      const button = buttons.find(shown2) ?? buttons[0];
      if (button !== void 0)
        return pressLike(gameObjectOf(button), { label: "stage.start" }).route;
      requireField(state3, "_stateBean");
      noteDirect("stage.start");
      call3(state3, "OnStartBattleClick");
      return "direct";
    },
    selectSquad(index) {
      const state3 = frontOf(SQUAD_STATE);
      if (state3 === null)
        return "wrong_state";
      const { tabs, count } = tabViews(state3);
      if (index >= count)
        return "not_found";
      const tab = live2(tabs.get(index));
      if (tab === null)
        throw new Error(`squad tab ${index} is null`);
      return click2(tab, "EventOnTabClick", "squad.select", () => {
        requireField(state3, "_stateBean");
        noteDirect("squad.select");
        call3(state3, "EventOnSquadTabClick", 1, index);
      });
    },
    startSquad() {
      const state3 = frontOf(SQUAD_STATE);
      if (state3 === null)
        return "wrong_state";
      return click2(state3, "EventOnStartBattleClick", "squad.start", () => {
        requireField(state3, "_stateBean");
        noteDirect("squad.start");
        call3(state3, "EventOnStartBattleClick");
      });
    }
  };
}

// src/assist/ops_cmd_story.ts
var ops_cmd_story_exports = {};
__export(ops_cmd_story_exports, {
  MAX_SKIPS: () => MAX_SKIPS,
  STALL_MS: () => STALL_MS,
  commands: () => commands8,
  decide: () => decide,
  isLive: () => isLive,
  start: () => start2
});
function isLive(read2) {
  return read2 !== null && read2.running && read2.coroutine;
}
var ASM12 = "Assembly-CSharp";
var AVG2 = `${ASM12}:Torappu.AVG.AVGController`;
var DECISION_PANEL = `${ASM12}:Torappu.AVG.DecisionPanel`;
var DIALOG_PANEL = `${ASM12}:Torappu.Battle.Dialog.DialogPanel`;
var CORE4 = "UnityEngine.CoreModule";
var UI7 = "UnityEngine.UI";
var READ_SYMBOLS2 = [
  `${AVG2}::get_instanceOrNull/0`,
  `${AVG2}::get_isRunning/0`,
  `${AVG2}::get_isSkippable/0`,
  `${AVG2}::get_storyId/0`,
  `${AVG2}::m_coroutine`,
  `${AVG2}::m_currentDecisionCommand`,
  `${AVG2}::m_executeIndex`
];
var FIND_SYMBOLS = [
  `${CORE4}:UnityEngine.Object::FindObjectsOfType/1`,
  `${CORE4}:UnityEngine.Component::get_gameObject/0`,
  `${CORE4}:UnityEngine.GameObject::get_activeInHierarchy/0`
];
var CLICK_SYMBOLS3 = [...FIND_SYMBOLS, ...PRESS_SYMBOLS];
var OPTION_SYMBOLS = [
  ...FIND_SYMBOLS,
  `${DECISION_PANEL}::m_optionTexts`,
  `${DECISION_PANEL}::m_optionButtons`,
  `${UI7}:UnityEngine.UI.Text::get_text/0`
];
var ADVANCE_SYMBOLS = [...READ_SYMBOLS2, `${AVG2}::OnClickPress/0`];
var CHOOSE_SYMBOLS = [...READ_SYMBOLS2, ...OPTION_SYMBOLS, ...CLICK_SYMBOLS3];
var SKIP_SYMBOLS = [
  ...READ_SYMBOLS2,
  ...CLICK_SYMBOLS3,
  `${AVG2}::_skipBtn`,
  `${AVG2}::OnSkipBtnClicked/0`,
  `${CORE4}:UnityEngine.GameObject::GetComponentInChildren/1`,
  `${UI7}:UnityEngine.UI.Button`
];
var FORCE_SYMBOLS = [...READ_SYMBOLS2, `${AVG2}::SkipStory/0`, `${AVG2}::ResetDecisionCache/0`, `${AVG2}::m_decisionExecutors`];
var DIALOG_SYMBOLS = [
  ...CLICK_SYMBOLS3,
  `${DIALOG_PANEL}::_skipButton`,
  `${DIALOG_PANEL}::OnSkipClicked/0`
];
var advance = {
  op: "story.advance",
  fidelity: "low",
  il2cpp: true,
  symbols: ADVANCE_SYMBOLS,
  parse(args) {
    onlyKeys(args, ["steps", "interval_ms", "timeout_ms"]);
    return {
      steps: argInt(args, "steps", 1, 500, 1),
      intervalMs: argInt(args, "interval_ms", 0, 5e3, 150),
      timeoutMs: argInt(args, "timeout_ms", 100, 12e4, 3e4)
    };
  },
  async run(ctx, params) {
    const start4 = ctx.now();
    let steps = 0;
    for (; ; ) {
      const stop = await ctx.main((game2) => {
        const read2 = game2.read();
        if (!isLive(read2))
          return steps === 0 ? "not_running" : "end";
        if (read2.decision)
          return "decision";
        if (ctx.now() - start4 > params.timeoutMs)
          return "deadline";
        game2.press();
        return null;
      });
      if (stop !== null)
        return { steps, stopped: stop };
      if (++steps >= params.steps)
        return { steps, stopped: "steps" };
      if (params.intervalMs > 0)
        await ctx.sleep(params.intervalMs);
    }
  }
};
var options = {
  op: "story.options",
  fidelity: "read",
  il2cpp: true,
  symbols: [...READ_SYMBOLS2, ...OPTION_SYMBOLS],
  parse(args) {
    onlyKeys(args, []);
    return null;
  },
  async run(ctx) {
    return await ctx.main((game2) => {
      const decision = game2.read()?.decision === true;
      return { decision, options: decision ? game2.options() : [] };
    });
  }
};
var choose = {
  op: "story.choose",
  fidelity: "low",
  il2cpp: true,
  symbols: CHOOSE_SYMBOLS,
  parse(args) {
    onlyKeys(args, ["index"]);
    return { index: argInt(args, "index", 0, 15) };
  },
  async run(ctx, params) {
    const outcome = await ctx.main((game2) => game2.choose(params.index, "story.choose"));
    if (outcome === "no_decision")
      throw new OpsError("bad_state", "no decision is shown", { reason: "no_decision" });
    if (outcome === "no_option")
      throw new OpsError("not_found", `no option ${params.index}`, { what: "option" });
    const refusal = pressRefusal(outcome, "story.choose");
    if (refusal !== null)
      throw refusal;
    return { chosen: params.index };
  }
};
var skip = {
  op: "story.skip",
  fidelity: "low",
  il2cpp: true,
  symbols: SKIP_SYMBOLS,
  parse(args) {
    onlyKeys(args, []);
    return null;
  },
  async run(ctx) {
    const outcome = await ctx.main((game2) => {
      const read2 = game2.read();
      if (!isLive(read2))
        return "not_running";
      if (read2.skippable !== true)
        return "not_skippable";
      const route = game2.skip();
      return route === "inactive" ? "not_skippable" : route;
    });
    if (outcome === "not_running" || outcome === "not_skippable")
      throw new OpsError("bad_state", outcome, { reason: outcome });
    if (outcome !== "direct") {
      const refusal = pressRefusal(outcome, "story.skip");
      if (refusal !== null)
        throw refusal;
    }
    return { skipped: true };
  }
};
var skipForce = {
  op: "story.skip.force",
  fidelity: "high",
  il2cpp: true,
  symbols: FORCE_SYMBOLS,
  parse(args) {
    onlyKeys(args, []);
    return null;
  },
  async run(ctx) {
    const outcome = await ctx.main((game2) => game2.skipStory());
    if (outcome === "not_running")
      throw new OpsError("bad_state", "no story is running", { reason: "not_running" });
    return { skipped: true, non_human: true };
  }
};
var dialogSkip = {
  op: "battle.dialog.skip",
  fidelity: "low",
  il2cpp: true,
  symbols: DIALOG_SYMBOLS,
  parse(args) {
    onlyKeys(args, []);
    return null;
  },
  async run(ctx) {
    const route = await ctx.main((game2) => game2.dialogSkip());
    if (route === "none" || route === "inactive")
      throw new OpsError("bad_state", "no battle dialog is shown", { reason: "no_dialog" });
    const refusal = pressRefusal(route, "battle.dialog.skip");
    if (refusal !== null)
      throw refusal;
    return { skipped: true };
  }
};
var WATCH_MS = 100;
var STALL_MS = 3e4;
var MAX_SKIPS = 8;
function decide(look, prev, now, starts2) {
  if (look === null || !look.running)
    return { record: null, action: "none", idle: true, stalled: false };
  if (look.coroutine === null)
    return { record: prev, action: "none", idle: false, stalled: false };
  const key = `${look.storyId ?? ""}|${look.coroutine}|${starts2}`;
  const record2 = prev !== null && prev.key === key ? { ...prev } : { key, seen: 0, armed: true, skips: 0, forwarded: false, lastIndex: look.executeIndex, movedAt: now, stalled: false };
  record2.seen++;
  if (look.executeIndex === null || look.executeIndex !== record2.lastIndex) {
    record2.lastIndex = look.executeIndex;
    record2.movedAt = now;
    record2.stalled = false;
  }
  if (look.skippable === false)
    record2.armed = true;
  const verdict = (action, stalled = false) => ({ record: record2, action, idle: false, stalled });
  if (record2.seen < 2)
    return verdict("none");
  if (now - record2.movedAt >= STALL_MS) {
    const entered = !record2.stalled;
    record2.stalled = true;
    return verdict("none", entered);
  }
  if (look.skippable === true && record2.armed && record2.skips < MAX_SKIPS) {
    record2.armed = false;
    record2.skips++;
    return verdict("skip");
  }
  return verdict(look.decision ? "choose" : "press");
}
var autoOn = true;
var kept2 = null;
var watcher = false;
var hooked = false;
var awake = false;
var inflight = false;
var starts = 0;
var record = null;
var skippedStories = 0;
var forwardedStories = 0;
var skippedVideos = 0;
var reported = /* @__PURE__ */ new Set();
function countVideo() {
  skippedVideos++;
}
function markForwarded(ctx, id) {
  if (record === null || record.forwarded)
    return;
  record.forwarded = true;
  forwardedStories++;
  ctx.log("info", `autoskip: forwarded ${id}`);
}
function answerDecision(game2, ctx, id) {
  const result = game2.choose(0, "autoskip");
  if (result === "no_decision" || result === "no_option")
    return;
  if (pressDone(result))
    markForwarded(ctx, id);
  else
    reportOnce(ctx, `decision press: ${result}`);
}
function watchJob(game2, ctx) {
  const look = game2.look();
  const verdict = decide(look, record, ctx.now(), starts);
  record = verdict.record;
  const id = look?.storyId ?? "?";
  if (verdict.stalled)
    ctx.log("warn", `autoskip: ${id} stalled at index ${look?.executeIndex ?? "?"}`);
  if (verdict.action === "skip") {
    if (game2.skipStory() === "ended") {
      skippedStories++;
      ctx.log("info", `autoskip: skipped ${id}`);
    }
  } else if (verdict.action === "press") {
    game2.press();
    markForwarded(ctx, id);
  } else if (verdict.action === "choose") {
    answerDecision(game2, ctx, id);
  }
  return verdict.idle;
}
function reportOnce(ctx, error) {
  let message2;
  try {
    message2 = String(error instanceof Error ? error.message : error).slice(0, 160);
  } catch {
    message2 = "unprintable error";
  }
  if (reported.has(message2) || reported.size >= 50)
    return;
  reported.add(message2);
  ctx.log("error", `autoskip: ${message2}`);
}
function tick(ctx) {
  if (!autoOn || !awake || inflight)
    return;
  inflight = true;
  const before = starts;
  ctx.main((game2) => watchJob(game2, ctx)).then((idle) => {
    inflight = false;
    if (idle && starts === before && hooked)
      awake = false;
  }, (error) => {
    inflight = false;
    reportOnce(ctx, error);
  });
}
async function loop(ctx) {
  for (; ; ) {
    await ctx.sleep(WATCH_MS);
    try {
      tick(ctx);
    } catch (error) {
      inflight = false;
      reportOnce(ctx, error);
    }
  }
}
function start2(game2, ctx) {
  const lacking = game2.missing();
  if (lacking.length > 0) {
    ctx.log("warn", `autoskip: not armed, the client lacks ${lacking.join(", ")}`.slice(0, 300));
    return;
  }
  kept2 = game2;
  hooked = game2.onStoryStart(() => {
    starts++;
    awake = true;
  });
  awake = !hooked;
  if (autoOn)
    game2.setVideoSkip(true, countVideo);
  watcher = true;
  loop(ctx).catch((error) => reportOnce(ctx, error));
}
var AUTOSKIP_SYMBOLS = [
  `${AVG2}::SkipStory/0`,
  `${AVG2}::ResetDecisionCache/0`,
  `${AVG2}::OnClickPress/0`,
  `${AVG2}::get_isRunning/0`,
  `${AVG2}::get_isSkippable/0`,
  `${AVG2}::m_coroutine`
];
var autoskip = {
  op: "story.autoskip",
  fidelity: "medium",
  il2cpp: true,
  symbols: AUTOSKIP_SYMBOLS,
  parse(args) {
    onlyKeys(args, ["on"]);
    return { on: Object.prototype.hasOwnProperty.call(args, "on") ? argBool(args, "on") : null };
  },
  async run(_ctx, params) {
    if (params.on !== null) {
      const changed = params.on !== autoOn;
      autoOn = params.on;
      if (changed && kept2 !== null)
        kept2.setVideoSkip(autoOn, countVideo);
      if (changed && autoOn)
        record = null;
      if (autoOn)
        awake = true;
    }
    return {
      on: autoOn,
      watcher,
      video_hook: kept2 !== null && kept2.videoHook(),
      skipped_stories: skippedStories,
      forwarded_stories: forwardedStories,
      skipped_videos: skippedVideos
    };
  }
};
var commands8 = [advance, options, choose, skip, skipForce, dialogSkip, autoskip];

// src/assist/ops_game_story.ts
var ASM13 = "Assembly-CSharp";
var CORE5 = "UnityEngine.CoreModule";
var UI8 = "UnityEngine.UI";
var AVG3 = `${ASM13}:Torappu.AVG.AVGController`;
var VIDEO_PANEL = `${ASM13}:Torappu.AVG.AVGVideoPanel`;
var DECISION_PANEL2 = `${ASM13}:Torappu.AVG.DecisionPanel`;
var DIALOG_PANEL2 = `${ASM13}:Torappu.Battle.Dialog.DialogPanel`;
var COMPONENT2 = `${CORE5}:UnityEngine.Component`;
var GAME_OBJECT3 = `${CORE5}:UnityEngine.GameObject`;
var BUTTON2 = `${UI8}:UnityEngine.UI.Button`;
var TEXT = `${UI8}:UnityEngine.UI.Text`;
var classes2 = /* @__PURE__ */ new Map();
var methods2 = /* @__PURE__ */ new Map();
function need2(symbol) {
  let klass = classes2.get(symbol);
  if (klass === void 0) {
    const found = classOf(symbol);
    if (found === null)
      throw new Error(`class missing: ${symbol}`);
    klass = found;
    classes2.set(symbol, klass);
  }
  return klass;
}
function method2(classSymbol, name, count, firstType) {
  const key = `${classSymbol}::${name}/${count}/${firstType ?? ""}`;
  let found = methods2.get(key);
  if (found === void 0) {
    for (const level of need2(classSymbol).hierarchy()) {
      found = level.methods.find((m) => m.name === name && m.parameterCount === count && (firstType === void 0 || m.parameters[0].type.name === firstType));
      if (found !== void 0)
        break;
    }
    if (found === void 0)
      throw new Error(`method missing: ${key}`);
    methods2.set(key, found);
  }
  return found;
}
function on2(target, instance) {
  return target.bind(instance);
}
function live3(value) {
  if (value === null || value === void 0 || typeof value !== "object")
    return null;
  const object = value;
  return object.handle.isNull() ? null : object;
}
var members = /* @__PURE__ */ new Map();
function call4(object, name, count = 0) {
  const key = `${object.class.handle}|${name}|${count}`;
  let found = members.get(key);
  if (found === void 0) {
    found = findMethod(object.class, name, count);
    members.set(key, found);
  }
  if (found === null)
    throw new Error(`method missing: ${object.class.name}::${name}/${count}`);
  return found.isStatic ? found.invoke() : on2(found, object).invoke();
}
function fieldObject2(object, name) {
  const field2 = object.tryField(name);
  if (field2 === void 0)
    throw new Error(`field missing: ${object.class.name}.${name}`);
  return live3(field2.value);
}
function text3(value) {
  const object = live3(value);
  return object === null ? null : object.content;
}
function singletonOrNull() {
  return singleton(AVG3);
}
function gameObjectOf2(component) {
  return on2(method2(COMPONENT2, "get_gameObject", 0), component).invoke();
}
function activeInHierarchy(go) {
  return on2(method2(GAME_OBJECT3, "get_activeInHierarchy", 0), go).invoke();
}
function buttonTarget(go) {
  const button = live3(on2(method2(GAME_OBJECT3, "GetComponentInChildren", 1, "System.Type"), go).invoke(need2(BUTTON2).type.object));
  return button === null ? go : gameObjectOf2(button);
}
function hasCoroutine(avg) {
  return fieldObject2(avg, "m_coroutine") !== null;
}
function isRunning(avg) {
  return call4(avg, "get_isRunning") === true;
}
function decisionShown2(avg) {
  return fieldObject2(avg, "m_currentDecisionCommand") !== null;
}
function shownOptions() {
  const shown3 = [];
  for (const panel of findObjectsOfType(DECISION_PANEL2)) {
    const buttons = fieldObject2(panel, "m_optionButtons");
    const texts = fieldObject2(panel, "m_optionTexts");
    for (let i = 0; buttons !== null && i < buttons.length; i++) {
      const button = live3(buttons.get(i));
      if (button === null)
        continue;
      const go = gameObjectOf2(button);
      if (!activeInHierarchy(go))
        continue;
      const label = texts !== null && i < texts.length ? live3(texts.get(i)) : null;
      shown3.push({ text: label === null ? "" : text3(on2(method2(TEXT, "get_text", 0), label).invoke()) ?? "", go });
    }
    if (shown3.length > 0)
      break;
  }
  return shown3;
}
var warned4 = /* @__PURE__ */ new Set();
function warnOnce4(name, error) {
  if (warned4.has(name))
    return;
  warned4.add(name);
  console.warn(`[ops] story ${name}: ${String(error)}`.slice(0, 200));
}
var STORY_HALF = [
  `${AVG3}::get_instanceOrNull/0`,
  `${AVG3}::get_isRunning/0`,
  `${AVG3}::get_isSkippable/0`,
  `${AVG3}::get_storyId/0`,
  `${AVG3}::OnClickPress/0`,
  `${AVG3}::SkipStory/0`,
  `${AVG3}::ResetDecisionCache/0`,
  `${AVG3}::m_coroutine`,
  `${AVG3}::m_executeIndex`,
  `${AVG3}::m_currentDecisionCommand`,
  `${AVG3}::m_decisionExecutors`
];
var videoReplacement = null;
var videoTarget = null;
function resetDecisionCache(avg) {
  if (fieldObject2(avg, "m_decisionExecutors") !== null)
    call4(avg, "ResetDecisionCache");
}
function adapter7() {
  return {
    read() {
      const avg = singletonOrNull();
      if (avg === null)
        return null;
      const index = avg.tryField("m_executeIndex")?.value;
      const skippable = call4(avg, "get_isSkippable");
      return {
        running: isRunning(avg),
        coroutine: hasCoroutine(avg),
        skippable: typeof skippable === "boolean" ? skippable : null,
        decision: decisionShown2(avg),
        executeIndex: typeof index === "number" ? index : null,
        storyId: text3(call4(avg, "get_storyId"))
      };
    },
    options() {
      return shownOptions().map((option) => option.text);
    },
    press() {
      const avg = singletonOrNull();
      if (avg === null)
        throw new Error("no AVGController");
      call4(avg, "OnClickPress");
    },
    choose(index, label) {
      const avg = singletonOrNull();
      if (avg === null || !decisionShown2(avg))
        return "no_decision";
      const shown3 = shownOptions();
      if (index >= shown3.length)
        return "no_option";
      return pressLike(shown3[index].go, { label }).route;
    },
    skip() {
      const avg = singletonOrNull();
      if (avg === null)
        throw new Error("no AVGController");
      const button = fieldObject2(avg, "_skipBtn");
      if (button !== null)
        return pressLike(buttonTarget(button), { label: "story.skip" }).route;
      noteDirect("story.skip");
      call4(avg, "OnSkipBtnClicked");
      return "direct";
    },
    skipStory() {
      const avg = singletonOrNull();
      if (avg === null || !isRunning(avg) || !hasCoroutine(avg))
        return "not_running";
      call4(avg, "SkipStory");
      if (!hasCoroutine(avg))
        return "ended";
      resetDecisionCache(avg);
      return "jumped";
    },
    dialogSkip() {
      let hidden = false;
      for (const panel of findObjectsOfType(DIALOG_PANEL2)) {
        const button = fieldObject2(panel, "_skipButton");
        if (button === null)
          continue;
        const route = pressLike(gameObjectOf2(button), { label: "battle.dialog.skip" }).route;
        if (route !== "inactive")
          return route;
        hidden = true;
      }
      return hidden ? "inactive" : "none";
    },
    look() {
      const avg = singletonOrNull();
      if (avg === null)
        return null;
      const running = isRunning(avg);
      const coroutine = fieldObject2(avg, "m_coroutine");
      const index = avg.tryField("m_executeIndex")?.value;
      const skippable = call4(avg, "get_isSkippable");
      return {
        running,
        coroutine: coroutine === null ? null : coroutine.handle.toString(),
        storyId: text3(call4(avg, "get_storyId")),
        skippable: typeof skippable === "boolean" ? skippable : null,
        decision: decisionShown2(avg),
        executeIndex: typeof index === "number" ? index : null
      };
    },
    missing() {
      return STORY_HALF.filter((symbol) => !resolveSymbol(symbol));
    },
    onStoryStart(cb) {
      try {
        const klass = need2(AVG3);
        const target = findMethod(klass, "RunStory", 1);
        if (target === null)
          throw new Error("RunStory/1 not found");
        Interceptor.attach(target.virtualAddress, {
          onEnter() {
            try {
              cb();
            } catch (error) {
              warnOnce4("RunStory callback", error);
            }
          }
        });
        return true;
      } catch (error) {
        warnOnce4("RunStory hook not installed", error);
        return false;
      }
    },
    setVideoSkip(on5, count) {
      if (on5 === (videoTarget !== null))
        return;
      try {
        if (on5) {
          const target = findMethod(need2(VIDEO_PANEL), "_PlayVideo", 2);
          if (target === null)
            throw new Error("_PlayVideo/2 not found");
          videoReplacement = new NativeCallback(() => {
            try {
              count();
            } catch (error) {
              warnOnce4("video count", error);
            }
            return 0;
          }, "int", ["pointer", "pointer", "pointer", "pointer"]);
          Interceptor.replace(target.virtualAddress, videoReplacement);
          videoTarget = target.virtualAddress;
        } else {
          Interceptor.revert(videoTarget);
          videoTarget = null;
        }
      } catch (error) {
        warnOnce4(`video replacement ${on5 ? "not installed" : "not reverted"}`, error);
      }
    },
    videoHook() {
      return videoTarget !== null;
    }
  };
}

// src/assist/ops_cmd_popup.ts
var ops_cmd_popup_exports = {};
__export(ops_cmd_popup_exports, {
  DISMISS_KINDS: () => DISMISS_KINDS,
  commands: () => commands9
});
var DISMISS_KINDS = ["gain_items", "battle_finish", "level_up"];
var ASM14 = "Assembly-CSharp";
var CORE6 = "UnityEngine.CoreModule";
var UI9 = "UnityEngine.UI";
var GAIN = `${ASM14}:Torappu.UI.UIGainItemFloatPanelBase`;
var HOME = `${ASM14}:Torappu.UI.BattleFinish.BattleFinishHomeView`;
var LEVEL_UP = `${ASM14}:Torappu.UI.BattleFinish.BattleFinishLevelUpView`;
var COMMON4 = `${ASM14}:Torappu.UI.CommonDialog`;
var JUDGE = `${ASM14}:Torappu.UI.UIJudgeDialog`;
var BOOT = `${ASM14}:Torappu.UI.HotUpdate.HotUpdateViewController`;
var FIND_SYMBOLS2 = [
  `${CORE6}:UnityEngine.Object::FindObjectsOfType/1`,
  `${CORE6}:UnityEngine.Component::get_gameObject/0`,
  `${CORE6}:UnityEngine.GameObject::get_activeInHierarchy/0`
];
var CLICK_SYMBOLS4 = [
  ...PRESS_SYMBOLS,
  `${CORE6}:UnityEngine.GameObject::GetComponentsInChildren/2`,
  `${UI9}:UnityEngine.UI.Button`
];
var PANEL_SYMBOLS = [...FIND_SYMBOLS2, GAIN, HOME, LEVEL_UP];
var LIST_SYMBOLS2 = [
  ...PANEL_SYMBOLS,
  `${COMMON4}::get_isShowing/0`,
  `${COMMON4}::get_message/0`,
  `${BOOT}::_panelComplete`,
  `${CORE6}:UnityEngine.GameObject::get_activeSelf/0`
];
var DISMISS_SYMBOLS = [
  ...PANEL_SYMBOLS,
  ...CLICK_SYMBOLS4,
  `${GAIN}::EventOnConfirmClicked/0`,
  `${HOME}::EventOnViewClicked/0`,
  `${LEVEL_UP}::EventOnCloseClicked/0`,
  `${CORE6}:UnityEngine.Time::get_unscaledTime/0`
];
var DIALOG_SYMBOLS2 = [
  ...FIND_SYMBOLS2,
  ...CLICK_SYMBOLS4,
  `${COMMON4}::get_isShowing/0`,
  JUDGE,
  `${JUDGE}::_OnBackPressed/0`
];
var BOOT_SYMBOLS = [
  ...FIND_SYMBOLS2,
  ...CLICK_SYMBOLS4,
  `${BOOT}::_panelComplete`,
  `${BOOT}::OnPanelFinishClick/0`,
  `${CORE6}:UnityEngine.GameObject::get_activeSelf/0`
];
function refuse(via, op) {
  if (via === "called")
    return;
  const refusal = pressRefusal(via, op);
  if (refusal !== null)
    throw refusal;
}
var list2 = {
  op: "popup.list",
  fidelity: "read",
  il2cpp: true,
  symbols: LIST_SYMBOLS2,
  parse(args) {
    onlyKeys(args, []);
    return {};
  },
  async run(ctx) {
    const popups = await ctx.main((game2) => game2.list());
    return { popups: popups.map((popup) => ({ kind: popup.kind, text: popup.text })) };
  }
};
var dismiss = {
  op: "popup.dismiss",
  fidelity: "low",
  il2cpp: true,
  symbols: DISMISS_SYMBOLS,
  parse(args) {
    onlyKeys(args, ["kind"]);
    return { kind: argEnum(args, "kind", DISMISS_KINDS) };
  },
  async run(ctx, params) {
    const via = await ctx.main((game2) => game2.dismiss(params.kind));
    if (via === null)
      throw new OpsError("not_found", "no such popup", { what: "popup" });
    if (via === "not_ready") {
      throw new OpsError("bad_state", "popup.dismiss: the result view ignores clicks until its show animation ends and 2 s pass", { reason: "click_ignored" });
    }
    refuse(via, "popup.dismiss");
    return { dismissed: params.kind };
  }
};
var closeDialog = {
  op: "dialog.close",
  fidelity: "low",
  il2cpp: true,
  symbols: DIALOG_SYMBOLS2,
  parse(args) {
    onlyKeys(args, []);
    return {};
  },
  async run(ctx) {
    const outcome = await ctx.main((game2) => game2.closeDialog());
    if (outcome === "no_dialog" || outcome === "no_cancel") {
      throw new OpsError("bad_state", outcome, { reason: outcome });
    }
    refuse(outcome, "dialog.close");
    return { closed: true };
  }
};
var bootContinue = {
  op: "boot.continue",
  fidelity: "low",
  il2cpp: true,
  symbols: BOOT_SYMBOLS,
  parse(args) {
    onlyKeys(args, []);
    return {};
  },
  async run(ctx) {
    const via = await ctx.main((game2) => game2.bootContinue());
    if (via === null)
      throw new OpsError("bad_state", "no_boot_panel", { reason: "no_boot_panel" });
    refuse(via, "boot.continue");
    return { continued: true };
  }
};
var commands9 = [list2, dismiss, closeDialog, bootContinue];

// src/assist/ops_game_popup.ts
var ASM15 = "Assembly-CSharp";
var CORE7 = "UnityEngine.CoreModule";
var UI10 = "UnityEngine.UI";
var GAIN2 = `${ASM15}:Torappu.UI.UIGainItemFloatPanelBase`;
var HOME2 = `${ASM15}:Torappu.UI.BattleFinish.BattleFinishHomeView`;
var LEVEL_UP2 = `${ASM15}:Torappu.UI.BattleFinish.BattleFinishLevelUpView`;
var COMMON5 = `${ASM15}:Torappu.UI.CommonDialog`;
var BOOT2 = `${ASM15}:Torappu.UI.HotUpdate.HotUpdateViewController`;
var JUDGE_NAME = "Torappu.UI.UIJudgeDialog";
var GAME_OBJECT4 = `${CORE7}:UnityEngine.GameObject`;
var COMPONENT3 = `${CORE7}:UnityEngine.Component`;
var TIME = `${CORE7}:UnityEngine.Time`;
var BUTTON3 = `${UI10}:UnityEngine.UI.Button`;
var classes3 = /* @__PURE__ */ new Map();
var methods3 = /* @__PURE__ */ new Map();
function need3(symbol) {
  let klass = classes3.get(symbol);
  if (klass === void 0) {
    const found = classOf(symbol);
    if (found === null)
      throw new Error(`class missing: ${symbol}`);
    klass = found;
    classes3.set(symbol, klass);
  }
  return klass;
}
function method3(classSymbol, name, count, firstType) {
  const key = `${classSymbol}::${name}/${count}/${firstType ?? ""}`;
  let found = methods3.get(key);
  if (found === void 0) {
    for (const level of need3(classSymbol).hierarchy()) {
      found = level.methods.find((m) => m.name === name && m.parameterCount === count && (firstType === void 0 || m.parameters[0].type.name === firstType));
      if (found !== void 0)
        break;
    }
    if (found === void 0)
      throw new Error(`method missing: ${key}`);
    methods3.set(key, found);
  }
  return found;
}
function on3(target, instance) {
  return target.bind(instance);
}
function live4(value) {
  if (value === null || value === void 0 || typeof value !== "object")
    return null;
  const object = value;
  return object.handle.isNull() ? null : object;
}
var members2 = /* @__PURE__ */ new Map();
function call5(object, name, count = 0) {
  const key = `${object.class.handle}|${name}|${count}`;
  let found = members2.get(key);
  if (found === void 0) {
    found = findMethod(object.class, name, count);
    members2.set(key, found);
  }
  if (found === null)
    throw new Error(`method missing: ${object.class.name}::${name}/${count}`);
  return found.isStatic ? found.invoke() : on3(found, object).invoke();
}
function fieldObject3(object, name) {
  const field2 = object.tryField(name);
  if (field2 === void 0)
    throw new Error(`field missing: ${object.class.name}.${name}`);
  return live4(field2.value);
}
function text4(value) {
  const object = live4(value);
  return object === null ? null : object.content;
}
function gameObjectOf3(component) {
  return on3(method3(COMPONENT3, "get_gameObject", 0), component).invoke();
}
function activeInHierarchy2(go) {
  return on3(method3(GAME_OBJECT4, "get_activeInHierarchy", 0), go).invoke();
}
function activeSelf(go) {
  return on3(method3(GAME_OBJECT4, "get_activeSelf", 0), go).invoke();
}
var warnedReads = /* @__PURE__ */ new Set();
function warnRead(what, error) {
  const line = `[ops] popup ${what}: ${String(error)}`.slice(0, 200);
  if (warnedReads.has(line))
    return;
  warnedReads.add(line);
  console.warn(line);
}
function listenersOf(button) {
  try {
    const event = live4(call5(button, "get_onClick"));
    const group = event === null ? null : fieldObject3(event, "m_PersistentCalls");
    const calls = group === null ? null : fieldObject3(group, "m_Calls");
    if (calls === null)
      return [];
    const names = [];
    const count = calls.method("get_Count").invoke();
    for (let i = 0; i < count; i++) {
      const persistent = live4(calls.method("get_Item", 1).invoke(i));
      const name = persistent === null ? null : text4(persistent.tryField("m_MethodName")?.value);
      if (name !== null)
        names.push(name);
    }
    return names;
  } catch (error) {
    warnRead("listeners", error);
    return [];
  }
}
function buttonFor(root, handler) {
  const found = on3(method3(GAME_OBJECT4, "GetComponentsInChildren", 2, "System.Type"), root).invoke(need3(BUTTON3).type.object, true);
  let hidden = null;
  for (const button of found) {
    const object = live4(button);
    if (object === null || !listenersOf(object).includes(handler))
      continue;
    const go = gameObjectOf3(object);
    if (activeInHierarchy2(go))
      return go;
    if (hidden === null)
      hidden = go;
  }
  return hidden;
}
function reach(root, handler, owner, label) {
  const button = buttonFor(root, handler);
  if (button !== null)
    return pressLike(button, { label }).route;
  noteDirect(label);
  call5(owner, handler);
  return "called";
}
function showing(symbol) {
  return findObjectsOfType(symbol).filter((object) => activeInHierarchy2(gameObjectOf3(object)));
}
function resultReady(view) {
  try {
    const ended = view.tryField("m_isLoadingAnimEnd")?.value;
    if (typeof ended !== "boolean")
      throw new Error("unreadable m_isLoadingAnimEnd");
    if (!ended)
      return false;
    const endTime = view.tryField("m_animEndTime")?.value;
    if (typeof endTime !== "number" || !Number.isFinite(endTime))
      throw new Error("unreadable m_animEndTime");
    const now = method3(TIME, "get_unscaledTime", 0).invoke();
    if (typeof now !== "number" || !Number.isFinite(now))
      throw new Error("unreadable Time.unscaledTime");
    return now - endTime >= 2;
  } catch (error) {
    warnRead("battle_finish readiness", error);
    return true;
  }
}
function showingDialogs() {
  return findObjectsOfType(COMMON5).filter((dialog) => call5(dialog, "get_isShowing") === true);
}
function bootPanel() {
  for (const controller of findObjectsOfType(BOOT2)) {
    const panel = fieldObject3(controller, "_panelComplete");
    if (panel !== null && activeSelf(panel))
      return { controller, panel };
  }
  return null;
}
function isJudge(dialog) {
  for (const level of dialog.class.hierarchy()) {
    if (level.type.name === JUDGE_NAME)
      return true;
  }
  return false;
}
function hasOpenerBack(dialog) {
  try {
    const options2 = dialog.field("m_options").value;
    return live4(options2.field("onBackPressed").value) !== null;
  } catch (error) {
    warnRead("m_options", error);
    return true;
  }
}
var DISMISS = {
  gain_items: { symbol: GAIN2, handler: "EventOnConfirmClicked" },
  battle_finish: { symbol: HOME2, handler: "EventOnViewClicked" },
  level_up: { symbol: LEVEL_UP2, handler: "EventOnCloseClicked" }
};
function adapter8() {
  return {
    list() {
      const entries = [];
      for (const _ of showing(GAIN2))
        entries.push({ kind: "gain_items", text: null });
      for (const dialog of showingDialogs())
        entries.push({ kind: "dialog", text: text4(call5(dialog, "get_message")) });
      for (const _ of showing(HOME2))
        entries.push({ kind: "battle_finish", text: null });
      for (const _ of showing(LEVEL_UP2))
        entries.push({ kind: "level_up", text: null });
      if (bootPanel() !== null)
        entries.push({ kind: "boot_panel", text: null });
      return entries;
    },
    dismiss(kind) {
      const spec = DISMISS[kind];
      const panel = showing(spec.symbol)[0];
      if (panel === void 0)
        return null;
      if (kind === "battle_finish" && !resultReady(panel))
        return "not_ready";
      return reach(gameObjectOf3(panel), spec.handler, panel, "popup.dismiss");
    },
    closeDialog() {
      const dialog = showingDialogs()[0];
      if (dialog === void 0)
        return "no_dialog";
      if (!isJudge(dialog))
        return "no_cancel";
      if (!hasOpenerBack(dialog)) {
        const button = buttonFor(gameObjectOf3(dialog), "EventOnNegative");
        if (button !== null)
          return pressLike(button, { label: "dialog.close" }).route;
      }
      noteDirect("dialog.close");
      call5(dialog, "_OnBackPressed");
      return "called";
    },
    bootContinue() {
      const boot = bootPanel();
      return boot === null ? null : reach(boot.panel, "OnPanelFinishClick", boot.controller, "boot.continue");
    }
  };
}

// src/assist/ops_cmd_ui.ts
var ops_cmd_ui_exports = {};
__export(ops_cmd_ui_exports, {
  MAX_RESULT_BYTES: () => MAX_RESULT_BYTES,
  commands: () => commands10,
  formatPath: () => formatPath,
  parsePath: () => parsePath
});
var MAX_RESULT_BYTES = 9e5;
var MAX_INDEX = 2147483647;
function formatPath(segments) {
  return segments.map((segment) => `${segment.name.replace(/[\\/#]/g, "\\$&")}#${segment.index}`).join("/");
}
function parsePath(text5) {
  const segments = [];
  let name = "";
  let index = "";
  let inIndex = false;
  const close = () => {
    if (!/^(0|[1-9][0-9]*)$/.test(index) || Number(index) > MAX_INDEX)
      return false;
    segments.push({ name, index: Number(index) });
    name = "";
    index = "";
    inIndex = false;
    return true;
  };
  for (let i = 0; i < text5.length; i++) {
    const c = text5[i];
    if (c === "\\") {
      const next = text5[++i];
      if (inIndex || next !== "\\" && next !== "/" && next !== "#")
        return null;
      name += next;
    } else if (c === "/") {
      if (!inIndex || !close())
        return null;
    } else if (c === "#") {
      if (inIndex)
        return null;
      inIndex = true;
    } else if (inIndex) {
      index += c;
    } else {
      name += c;
    }
  }
  return inIndex && close() ? segments : null;
}
function utf8Length3(text5) {
  let bytes = 0;
  for (let i = 0; i < text5.length; i++) {
    const c = text5.charCodeAt(i);
    if (c < 128)
      bytes += 1;
    else if (c < 2048)
      bytes += 2;
    else if (c >= 55296 && c <= 56319 && i + 1 < text5.length && (text5.charCodeAt(i + 1) & 64512) === 56320) {
      bytes += 4;
      i++;
    } else
      bytes += 3;
  }
  return bytes;
}
function collect(game2, maxNodes, buttonsOnly) {
  const screen = game2.screen();
  const nodes = [];
  let truncated = false;
  let used = utf8Length3(`{"screen":${JSON.stringify(screen)},"nodes":[],"truncated":false}`);
  const stack = [];
  game2.walk((visit) => {
    stack.length = visit.depth;
    stack.push({ name: visit.name, index: visit.index });
    if (buttonsOnly && !visit.button)
      return true;
    if (nodes.length >= maxNodes) {
      truncated = true;
      return false;
    }
    const node = {
      path: formatPath(stack),
      text: visit.text(),
      button: visit.button,
      interactable: visit.interactable,
      rect: visit.rect()
    };
    const added = utf8Length3(JSON.stringify(node)) + (nodes.length > 0 ? 1 : 0);
    if (used + added > MAX_RESULT_BYTES) {
      truncated = true;
      return false;
    }
    used += added;
    nodes.push(node);
    return true;
  });
  return { screen, nodes, truncated };
}
var CORE8 = "UnityEngine.CoreModule";
var UI11 = "UnityEngine.UI";
var UI_MODULE = "UnityEngine.UIModule";
var EVENTS2 = `${UI11}:UnityEngine.EventSystems`;
var WALK_SYMBOLS = [
  `${CORE8}:UnityEngine.Object::FindObjectsOfType/1`,
  `${CORE8}:UnityEngine.Object::get_name/0`,
  `${CORE8}:UnityEngine.Component::get_gameObject/0`,
  `${CORE8}:UnityEngine.Component::get_transform/0`,
  `${CORE8}:UnityEngine.GameObject::get_activeInHierarchy/0`,
  `${CORE8}:UnityEngine.GameObject::GetComponent/1`,
  `${CORE8}:UnityEngine.Transform::get_root/0`,
  `${CORE8}:UnityEngine.Transform::get_childCount/0`,
  `${CORE8}:UnityEngine.Transform::GetChild/1`,
  `${CORE8}:UnityEngine.Transform::GetSiblingIndex/0`,
  `${UI_MODULE}:UnityEngine.Canvas`,
  `${UI11}:UnityEngine.UI.Button`,
  `${UI11}:UnityEngine.UI.Selectable::IsInteractable/0`,
  `${EVENTS2}.UIBehaviour::IsActive/0`
];
var SCREEN_SYMBOLS = [
  `${CORE8}:UnityEngine.Screen::get_width/0`,
  `${CORE8}:UnityEngine.Screen::get_height/0`
];
var RECT_SYMBOLS = [
  `${CORE8}:UnityEngine.GameObject::GetComponentInParent/1`,
  `${CORE8}:UnityEngine.RectTransform::GetWorldCorners/1`,
  `${CORE8}:UnityEngine.Camera::WorldToScreenPoint/1`,
  `${CORE8}:UnityEngine.Vector3`,
  `${UI_MODULE}:UnityEngine.Canvas::get_rootCanvas/0`,
  `${UI_MODULE}:UnityEngine.Canvas::get_renderMode/0`,
  `${UI_MODULE}:UnityEngine.Canvas::get_worldCamera/0`
];
var TREE_SYMBOLS = [
  ...WALK_SYMBOLS,
  ...SCREEN_SYMBOLS,
  ...RECT_SYMBOLS,
  `${UI11}:UnityEngine.UI.Text::get_text/0`
];
var CLICK_SYMBOLS5 = [...WALK_SYMBOLS, ...PRESS_SYMBOLS].filter((symbol, i, all) => all.indexOf(symbol) === i);
var TAP_SYMBOLS2 = [
  ...SCREEN_SYMBOLS,
  ...PRESS_SYMBOLS,
  `${CORE8}:UnityEngine.Object::get_name/0`,
  `${CORE8}:UnityEngine.Transform::get_parent/0`,
  `${CORE8}:UnityEngine.Transform::GetSiblingIndex/0`,
  `${EVENTS2}.EventSystem::RaycastAll/2`,
  `${EVENTS2}.RaycastResult::get_gameObject/0`
];
var tree = {
  op: "ui.tree",
  fidelity: "read",
  il2cpp: true,
  symbols: TREE_SYMBOLS,
  parse(args) {
    onlyKeys(args, ["max_nodes", "buttons_only"]);
    return { maxNodes: argInt(args, "max_nodes", 1, 5e3, 500), buttonsOnly: argBool(args, "buttons_only", false) };
  },
  async run(ctx, params) {
    return ctx.main((game2) => collect(game2, params.maxNodes, params.buttonsOnly));
  }
};
function noEventSystem() {
  return new OpsError("bad_state", "no current EventSystem (a scene is loading; retry later)", { reason: "no_event_system" });
}
var click3 = {
  op: "ui.click",
  fidelity: "medium",
  il2cpp: true,
  symbols: CLICK_SYMBOLS5,
  parse(args) {
    onlyKeys(args, ["path"]);
    return { path: parsePath(argStr(args, "path", 1, 1024)) };
  },
  async run(ctx, params) {
    const path = params.path;
    const notFound2 = () => new OpsError("not_found", "no such object", { what: "path" });
    if (path === null)
      throw notFound2();
    const outcome = await ctx.main((game2) => game2.click(path));
    if (outcome === "not_found")
      throw notFound2();
    if (outcome === "not_button" || outcome === "not_interactable")
      throw new OpsError("bad_state", outcome, { reason: outcome });
    if (outcome === "no_event_system")
      throw noEventSystem();
    const refusal = pressRefusal(outcome, "ui.click");
    if (refusal !== null)
      throw refusal;
    return { clicked: true };
  }
};
var tap2 = {
  op: "ui.tap",
  fidelity: "low",
  il2cpp: true,
  symbols: TAP_SYMBOLS2,
  parse(args) {
    onlyKeys(args, ["x", "y"]);
    return { x: argNum(args, "x", -1e9, 1e9), y: argNum(args, "y", -1e9, 1e9) };
  },
  async run(ctx, params) {
    const outcome = await ctx.main((game2) => {
      const [width, height] = game2.screen();
      if (!(params.x >= 0 && params.x < width))
        return { bad: "x" };
      if (!(params.y >= 0 && params.y < height))
        return { bad: "y" };
      return game2.tap(params.x, params.y);
    });
    if (outcome === "no_event_system")
      throw noEventSystem();
    if ("bad" in outcome)
      throw new OpsError("bad_args", `${outcome.bad}: range`, { field: outcome.bad, reason: "range" });
    return { hit: outcome.hit === null ? null : formatPath(outcome.hit), clicked: outcome.route !== null && pressDone(outcome.route), route: outcome.route };
  }
};
var commands10 = [tree, click3, tap2];

// src/assist/ops_game_ui.ts
var CORE9 = "UnityEngine.CoreModule";
var UI12 = "UnityEngine.UI";
var UI_MODULE2 = "UnityEngine.UIModule";
var EVENTS3 = `${UI12}:UnityEngine.EventSystems`;
var OBJECT2 = `${CORE9}:UnityEngine.Object`;
var COMPONENT4 = `${CORE9}:UnityEngine.Component`;
var GAME_OBJECT5 = `${CORE9}:UnityEngine.GameObject`;
var TRANSFORM = `${CORE9}:UnityEngine.Transform`;
var CANVAS2 = `${UI_MODULE2}:UnityEngine.Canvas`;
var SELECTABLE2 = `${UI12}:UnityEngine.UI.Selectable`;
var classes4 = /* @__PURE__ */ new Map();
var methods4 = /* @__PURE__ */ new Map();
function need4(symbol) {
  let klass = classes4.get(symbol);
  if (klass === void 0) {
    const found = classOf(symbol);
    if (found === null)
      throw new Error(`class missing: ${symbol}`);
    klass = found;
    classes4.set(symbol, klass);
  }
  return klass;
}
function method4(classSymbol, name, count, firstType) {
  const key = `${classSymbol}::${name}/${count}/${firstType ?? ""}`;
  let found = methods4.get(key);
  if (found === void 0) {
    for (const level of need4(classSymbol).hierarchy()) {
      found = level.methods.find((m) => m.name === name && m.parameterCount === count && (firstType === void 0 || m.parameters[0].type.name === firstType));
      if (found !== void 0)
        break;
    }
    if (found === void 0)
      throw new Error(`method missing: ${key}`);
    methods4.set(key, found);
  }
  return found;
}
function on4(target, instance) {
  return target.bind(instance);
}
function live5(value) {
  if (value === null || value === void 0 || typeof value !== "object")
    return null;
  const object = value;
  return object.handle.isNull() ? null : object;
}
function eventSystemLive() {
  const system = live5(method4(`${EVENTS3}.EventSystem`, "get_current", 0).invoke());
  if (system === null)
    return false;
  const cached = system.tryField("m_CachedPtr")?.value;
  return !(cached instanceof NativePointer && cached.isNull());
}
function str3(value) {
  const text5 = value;
  return text5 === null || text5.handle.isNull() ? "" : text5.content ?? "";
}
function enumNumber(value) {
  return typeof value === "number" ? value : value.field("value__").value;
}
function getComponent(go, type) {
  return live5(on4(method4(GAME_OBJECT5, "GetComponent", 1, "System.Type"), go).invoke(type));
}
function gameObjectOf4(transform) {
  return on4(method4(COMPONENT4, "get_gameObject", 0), transform).invoke();
}
function isActive(go) {
  return on4(method4(GAME_OBJECT5, "get_activeInHierarchy", 0), go).invoke();
}
function nameOf(transform) {
  return str3(on4(method4(OBJECT2, "get_name", 0), transform).invoke());
}
function siblingOf(transform) {
  return on4(method4(TRANSFORM, "GetSiblingIndex", 0), transform).invoke();
}
function childCount(transform) {
  return on4(method4(TRANSFORM, "get_childCount", 0), transform).invoke();
}
function childAt(transform, index) {
  return live5(on4(method4(TRANSFORM, "GetChild", 1), transform).invoke(index));
}
function parentOf(transform) {
  return live5(on4(method4(TRANSFORM, "get_parent", 0), transform).invoke());
}
function interactableOf2(button) {
  const active = method4(`${EVENTS3}.UIBehaviour`, "IsActive", 0);
  const interactable = method4(SELECTABLE2, "IsInteractable", 0);
  return button.virtualMethod(active).invoke() && button.virtualMethod(interactable).invoke();
}
function screenSize() {
  const screen = `${CORE9}:UnityEngine.Screen`;
  return [method4(screen, "get_width", 0).invoke(), method4(screen, "get_height", 0).invoke()];
}
function roots() {
  const seen = /* @__PURE__ */ new Set();
  const found = [];
  for (const canvas of findObjectsOfType(CANVAS2)) {
    const own = live5(on4(method4(COMPONENT4, "get_transform", 0), canvas).invoke());
    const top = own === null ? null : live5(on4(method4(TRANSFORM, "get_root", 0), own).invoke());
    if (top === null || seen.has(top.handle.toString()))
      continue;
    seen.add(top.handle.toString());
    found.push({ transform: top, name: nameOf(top), index: siblingOf(top) });
  }
  found.sort((a, b2) => a.name < b2.name ? -1 : a.name > b2.name ? 1 : a.index - b2.index);
  return found.map((entry) => entry.transform);
}
function resolve(path) {
  let current = roots().find((root) => nameOf(root) === path[0].name && siblingOf(root) === path[0].index) ?? null;
  for (let i = 1; current !== null && i < path.length; i++) {
    const child = path[i].index < childCount(current) ? childAt(current, path[i].index) : null;
    current = child !== null && nameOf(child) === path[i].name ? child : null;
  }
  return current !== null && isActive(gameObjectOf4(current)) ? current : null;
}
function segmentsOf(transform) {
  const path = [];
  for (let at = transform; at !== null; at = parentOf(at)) {
    path.unshift({ name: nameOf(at), index: siblingOf(at) });
  }
  return path;
}
var Env = class {
  screen = screenSize();
  cameras = /* @__PURE__ */ new Map();
  pinned = [];
  buttonObject = null;
  textObject = null;
  canvasObject = null;
  get buttonType() {
    return this.buttonObject ??= need4(`${UI12}:UnityEngine.UI.Button`).type.object;
  }
  get textType() {
    return this.textObject ??= need4(`${UI12}:UnityEngine.UI.Text`).type.object;
  }
  get canvasType() {
    return this.canvasObject ??= need4(CANVAS2).type.object;
  }
  hold(object) {
    this.pinned.push(object.ref(false));
    return object;
  }
  release() {
    for (const handle of this.pinned.splice(0))
      handle.free();
  }
  /** The camera of the canvas above `go`, or null when its pixels are already screen pixels. */
  cameraOf(go) {
    const canvas = live5(on4(method4(GAME_OBJECT5, "GetComponentInParent", 1, "System.Type"), go).invoke(this.canvasType));
    const root = canvas === null ? null : live5(on4(method4(CANVAS2, "get_rootCanvas", 0), canvas).invoke()) ?? canvas;
    if (root === null)
      return null;
    const key = root.handle.toString();
    if (!this.cameras.has(key)) {
      const mode = enumNumber(on4(method4(CANVAS2, "get_renderMode", 0), root).invoke());
      this.cameras.set(key, mode === 0 ? null : live5(on4(method4(CANVAS2, "get_worldCamera", 0), root).invoke()));
    }
    return this.cameras.get(key) ?? null;
  }
  /** The screen rect with the origin at the top left, or null for a plain Transform. */
  rect(transform, go) {
    if (transform.class.name !== "RectTransform")
      return null;
    const camera = this.cameraOf(go);
    const corners = Il2Cpp.array(need4(`${CORE9}:UnityEngine.Vector3`), 4);
    const pin = corners.object.ref(false);
    try {
      on4(method4(`${CORE9}:UnityEngine.RectTransform`, "GetWorldCorners", 1), transform).invoke(corners);
      let left = Infinity, right = -Infinity, bottom = Infinity, top = -Infinity;
      for (let i = 0; i < 4; i++) {
        const corner = camera === null ? corners.get(i) : on4(method4(`${CORE9}:UnityEngine.Camera`, "WorldToScreenPoint", 1), camera).invoke(corners.get(i));
        const x = corner.field("x").value;
        const y = corner.field("y").value;
        left = Math.min(left, x);
        right = Math.max(right, x);
        bottom = Math.min(bottom, y);
        top = Math.max(top, y);
      }
      const x0 = Math.round(left);
      const y0 = Math.round(this.screen[1] - top);
      const rect = [x0, y0, Math.round(right) - x0, Math.round(this.screen[1] - bottom) - y0];
      return rect.every(Number.isFinite) ? rect : null;
    } finally {
      pin.free();
    }
  }
  /** A position-only pointer event at the given Unity (bottom-left origin) position, for `RaycastAll`; it presses nothing. */
  pointerEvent(x, y) {
    const system = live5(method4(`${EVENTS3}.EventSystem`, "get_current", 0).invoke());
    if (system === null)
      throw new Error("no current EventSystem");
    const position = this.hold(need4(`${CORE9}:UnityEngine.Vector2`).alloc()).unbox();
    position.field("x").value = x;
    position.field("y").value = y;
    const event = this.hold(need4(`${EVENTS3}.PointerEventData`).alloc());
    on4(method4(`${EVENTS3}.PointerEventData`, ".ctor", 1), event).invoke(system);
    on4(method4(`${EVENTS3}.PointerEventData`, "set_position", 1), event).invoke(position);
    return { system, event };
  }
};
function adapter9() {
  return {
    screen: screenSize,
    walk(visit) {
      const env = new Env();
      const go = (transform, depth, index) => {
        const object = gameObjectOf4(transform);
        if (!isActive(object))
          return true;
        const button = getComponent(object, env.buttonType);
        const keep = visit({
          depth,
          index,
          name: nameOf(transform),
          button: button !== null,
          interactable: button === null ? null : interactableOf2(button),
          text: () => {
            const text5 = getComponent(object, env.textType);
            return text5 === null ? null : str3(on4(method4(`${UI12}:UnityEngine.UI.Text`, "get_text", 0), text5).invoke());
          },
          rect: () => env.rect(transform, object)
        });
        if (!keep)
          return false;
        const count = childCount(transform);
        for (let i = 0; i < count; i++) {
          const child = childAt(transform, i);
          if (child !== null && !go(child, depth + 1, i))
            return false;
        }
        return true;
      };
      for (const root of roots()) {
        if (!go(root, 0, siblingOf(root)))
          return;
      }
    },
    click(path) {
      const transform = resolve(path);
      if (transform === null)
        return "not_found";
      const object = gameObjectOf4(transform);
      if (getComponent(object, need4(`${UI12}:UnityEngine.UI.Button`).type.object) === null)
        return "not_button";
      if (!eventSystemLive())
        return "no_event_system";
      return pressLike(object, { label: "ui.click" }).route;
    },
    tap(x, y) {
      if (!eventSystemLive())
        return "no_event_system";
      const env = new Env();
      try {
        const point = { x, y: env.screen[1] - y };
        const { system, event } = env.pointerEvent(point.x, point.y);
        const raycastAll = method4(`${EVENTS3}.EventSystem`, "RaycastAll", 2);
        const results = env.hold(raycastAll.parameters[1].type.class.new());
        on4(raycastAll, system).invoke(event, results);
        const count = results.method("get_Count").invoke();
        for (let i = 0; i < count; i++) {
          const result = results.method("get_Item", 1).invoke(i);
          const object = live5(result.method("get_gameObject").invoke());
          if (object === null)
            continue;
          const hit = segmentsOf(on4(method4(GAME_OBJECT5, "get_transform", 0), object).invoke());
          const target = clickTargetOf(object);
          if (target === null)
            return { hit, route: "no_handler" };
          return { hit, route: pressLike(target, { label: "ui.tap", at: point, under: object, raycast: result }).route };
        }
        return { hit: null, route: null };
      } finally {
        env.release();
      }
    }
  };
}

// src/assist/ops_cmd_debug.ts
var ops_cmd_debug_exports = {};
__export(ops_cmd_debug_exports, {
  boundedJson: () => boundedJson,
  commands: () => commands11,
  start: () => start3
});
var MAX_DEPTH = 32;
var MESSAGE_CUT = 2e3;
var STACK_CUT = 8e3;
var LAST_ERROR_CUT = 300;
var THEN_MESSAGE = 'debug.eval: a main-thread body must not return a promise; use thread "js" to await';
var UNREADABLE = "[unreadable]";
var vars = {};
var hooks = /* @__PURE__ */ new Map();
var nextHandle = 1;
var evalCount = 0;
var bound4 = null;
function start3(game2) {
  bound4 = game2;
}
function isObjectLike(value) {
  return value !== null && (typeof value === "object" || typeof value === "function");
}
function isThenable2(value) {
  return isObjectLike(value) && typeof value.then === "function";
}
function utf8Length4(text5) {
  let bytes = 0;
  for (let i = 0; i < text5.length; i++) {
    const unit = text5.charCodeAt(i);
    if (unit < 128)
      bytes += 1;
    else if (unit < 2048)
      bytes += 2;
    else if (unit >= 55296 && unit < 56320 && i + 1 < text5.length && (text5.charCodeAt(i + 1) & 64512) === 56320) {
      bytes += 4;
      i++;
    } else
      bytes += 3;
  }
  return bytes;
}
function boundedJson(value, maxBytes, describe6) {
  const parts = [];
  let used = 0;
  let closers = 0;
  let truncated = false;
  const path = [];
  const room = () => maxBytes - used - closers;
  const emit = (text5, bytes) => {
    parts.push(text5);
    used += bytes;
  };
  const put = (text5) => {
    const bytes = utf8Length4(text5);
    if (bytes > room()) {
      truncated = true;
      return false;
    }
    emit(text5, bytes);
    return true;
  };
  const putString = (lead, text5) => {
    const leadBytes = utf8Length4(lead);
    if (text5.length + 2 <= room() - leadBytes) {
      const whole = JSON.stringify(text5);
      if (utf8Length4(whole) <= room() - leadBytes)
        return put(lead + whole);
    }
    truncated = true;
    if (leadBytes + 2 > room())
      return false;
    let budget = room() - leadBytes - 2;
    let kept3 = "";
    for (const point of text5) {
      const escaped = JSON.stringify(point).slice(1, -1);
      const bytes = utf8Length4(escaped);
      if (bytes > budget)
        break;
      budget -= bytes;
      kept3 += escaped;
    }
    put(`${lead}"${kept3}"`);
    return false;
  };
  const open = (lead, bracket) => {
    const bytes = utf8Length4(lead) + 1;
    if (bytes + 1 > room()) {
      truncated = true;
      return false;
    }
    emit(lead + bracket, bytes);
    closers++;
    return true;
  };
  const close = (bracket) => {
    closers--;
    emit(bracket, 1);
  };
  const walk = (raw, lead, depth, offer) => {
    let current = raw;
    if (offer && isObjectLike(current)) {
      try {
        const described = describe6(current);
        if (described !== null)
          return walk(described.json, lead, depth, false);
      } catch {
        current = UNREADABLE;
      }
    }
    switch (typeof current) {
      case "string":
        return putString(lead, current);
      case "number":
        return put(lead + (Number.isFinite(current) ? JSON.stringify(current) : "null"));
      case "boolean":
        return put(lead + String(current));
      case "bigint":
        return putString(lead, current.toString());
      case "symbol":
        return putString(lead, String(current));
      case "undefined":
        return put(`${lead}null`);
      case "function": {
        let name = "";
        try {
          const read2 = current.name;
          if (typeof read2 === "string")
            name = read2;
        } catch {
          name = "";
        }
        return putString(lead, name === "" ? "[function]" : `[function ${name}]`);
      }
    }
    if (current === null)
      return put(`${lead}null`);
    const container = current;
    if (path.includes(container))
      return putString(lead, "[circular]");
    if (depth > MAX_DEPTH) {
      truncated = true;
      return putString(lead, "[depth]");
    }
    let isArray;
    let keys = [];
    let length = 0;
    try {
      isArray = Array.isArray(container);
      if (isArray)
        length = container.length;
      else
        keys = Object.keys(container);
    } catch {
      return putString(lead, UNREADABLE);
    }
    if (!open(lead, isArray ? "[" : "{"))
      return false;
    path.push(container);
    let more = true;
    if (isArray) {
      for (let i = 0; more && i < length; i++) {
        let item;
        try {
          item = container[i];
        } catch {
          item = UNREADABLE;
        }
        more = walk(item, i === 0 ? "" : ",", depth + 1, true);
      }
    } else {
      let first = true;
      for (const key of keys) {
        if (!more)
          break;
        let member2;
        try {
          member2 = container[key];
        } catch {
          member2 = UNREADABLE;
        }
        if (member2 === void 0)
          continue;
        const prefix = `${first ? "" : ","}${JSON.stringify(key)}:`;
        if (utf8Length4(prefix) + 2 > room()) {
          truncated = true;
          more = false;
          break;
        }
        more = walk(member2, prefix, depth + 1, true);
        first = false;
      }
    }
    path.pop();
    close(isArray ? "]" : "}");
    return more;
  };
  walk(value, "", 1, true);
  return { value: JSON.parse(parts.join("")), truncated };
}
function cut2(text5, limit) {
  return text5.length > limit ? text5.slice(0, limit) : text5;
}
function printable(value) {
  try {
    return String(value);
  } catch {
    return "unprintable thrown value";
  }
}
function errorObject(thrown) {
  try {
    if (isObjectLike(thrown) && typeof thrown.message === "string") {
      const error = thrown;
      return {
        name: typeof error.name === "string" ? error.name : null,
        message: cut2(error.message, MESSAGE_CUT),
        stack: typeof error.stack === "string" ? cut2(error.stack, STACK_CUT) : null
      };
    }
  } catch {
  }
  return { name: null, message: cut2(printable(thrown), MESSAGE_CUT), stack: null };
}
function errorLine(thrown) {
  const error = errorObject(thrown);
  return cut2(error.name === null ? String(error.message) : `${String(error.name)}: ${String(error.message)}`, LAST_ERROR_CUT);
}
function failure(phase, error) {
  return { threw: true, phase, value: null, type: null, truncated: false, error };
}
function success(value, maxBytes, describe6) {
  const type = typeof value;
  const bounded = boundedJson(value, maxBytes, describe6);
  return { threw: false, phase: null, value: bounded.value, type, truncated: bounded.truncated, error: null };
}
function logPart(part) {
  try {
    return String(part);
  } catch {
    return "[unprintable]";
  }
}
function logParts(parts) {
  return parts.map(logPart).join(" ");
}
function needGame() {
  if (bound4 === null)
    throw new OpsError("not_ready", "debug: the game seam is not bound");
  return bound4;
}
function readCallbacks(callbacks) {
  if (!isObjectLike(callbacks))
    throw new TypeError("debug: callbacks must be an object with onEnter or onLeave");
  const given = callbacks;
  const found = {};
  for (const name of ["onEnter", "onLeave"]) {
    const fn = given[name];
    if (fn === void 0)
      continue;
    if (typeof fn !== "function")
      throw new TypeError(`debug: ${name} must be a function`);
    found[name] = fn;
  }
  if (found.onEnter === void 0 && found.onLeave === void 0)
    throw new TypeError("debug: callbacks must have onEnter or onLeave");
  return found;
}
function readOptions(options2) {
  if (options2 === void 0 || options2 === null)
    return { label: null, rate: 20 };
  if (!isObjectLike(options2))
    throw new TypeError("debug: options must be an object");
  const given = options2;
  let label = null;
  if (given.label !== void 0) {
    if (typeof given.label !== "string" || given.label.length < 1 || given.label.length > 64) {
      throw new RangeError("debug: label must be a string of 1-64 characters");
    }
    label = given.label;
  }
  let rate = 20;
  if (given.rate !== void 0) {
    if (typeof given.rate !== "number" || !Number.isInteger(given.rate) || given.rate < 1 || given.rate > 1e3) {
      throw new RangeError("debug: rate must be an integer in 1-1000");
    }
    rate = given.rate;
  }
  return { label, rate };
}
function attachHook2(game2, ctx, target, callbacks, options2) {
  const given = readCallbacks(callbacks);
  const { label, rate } = readOptions(options2);
  const handle = nextHandle;
  const names = ["onEnter", "onLeave"].filter((name) => given[name] !== void 0);
  const record2 = {
    handle,
    label: label ?? "",
    address: "",
    callbacks: [...names],
    created_ms: ctx.now(),
    calls: 0,
    errors: 0,
    last_error: null,
    logged: 0,
    suppressed: 0
  };
  let windowStart = null;
  let inWindow = 0;
  let noticed = false;
  const log3 = (...parts) => {
    const now = ctx.now();
    if (windowStart === null || now - windowStart >= 1e3) {
      windowStart = now;
      inWindow = 0;
      noticed = false;
    }
    if (inWindow < rate) {
      inWindow++;
      record2.logged++;
      ctx.log("info", `debug h${handle}: ${logParts(parts)}`);
      return;
    }
    record2.suppressed++;
    if (!noticed) {
      noticed = true;
      ctx.log("info", `debug h${handle}: rate limit ${rate}/s reached; the rest of this second is counted in debug.hooks`);
    }
  };
  const hk = { handle, vars, log: log3 };
  const wrapped = {};
  const threw = (error) => {
    try {
      record2.errors++;
      record2.last_error = errorLine(error);
      log3(`callback threw: ${record2.last_error}`);
    } catch {
    }
  };
  for (const name of names) {
    const fn = given[name];
    const counted = name === names[0];
    const guarded = function(argument) {
      try {
        if (counted)
          record2.calls++;
        const returned = fn.call(this, argument, hk);
        if (isThenable2(returned))
          returned.then(void 0, threw);
      } catch (error) {
        threw(error);
      }
    };
    wrapped[name] = guarded;
  }
  const attached = game2.attach(target, wrapped);
  record2.address = attached.address;
  record2.label = label ?? attached.label;
  nextHandle = handle + 1;
  hooks.set(handle, { record: record2, detach: attached.detach });
  return handle;
}
function removeHook(handle) {
  const hook = hooks.get(handle);
  if (hook === void 0)
    return false;
  hook.detach();
  hooks.delete(handle);
  return true;
}
function listHooks() {
  return [...hooks.values()].map((hook) => ({ ...hook.record, callbacks: [...hook.record.callbacks] })).sort((a, b2) => a.handle - b2.handle);
}
function buildKit(game2, ctx, thread, n) {
  const h = { ...game2.kit() };
  h.thread = thread;
  h.vars = vars;
  h.log = (...parts) => {
    ctx.log("info", `debug eval${n}: ${logParts(parts)}`);
  };
  h.hook = (target, callbacks, options2) => attachHook2(game2, ctx, target, callbacks, options2);
  h.unhook = (handle) => typeof handle === "number" && removeHook(handle);
  h.hooks = () => listHooks();
  if (thread === "js") {
    h.main = (fn) => ctx.main(() => fn());
    h.sleep = (ms) => ctx.sleep(ms);
  } else {
    delete h.main;
    delete h.sleep;
  }
  return h;
}
var evalCommand = {
  op: "debug.eval",
  fidelity: "high",
  il2cpp: true,
  symbols: [],
  parse(args) {
    onlyKeys(args, ["code", "thread", "timeout_ms", "max_bytes"]);
    const code = argStr(args, "code", 1, 65536);
    const thread = argEnum(args, "thread", ["main", "js"], "main");
    if (Object.prototype.hasOwnProperty.call(args, "timeout_ms") && thread !== "js") {
      throw new OpsError("bad_args", "thread/timeout_ms: conflict", { field: "thread/timeout_ms", reason: "conflict" });
    }
    const timeoutMs = argInt(args, "timeout_ms", 100, 6e4, 5e3);
    const maxBytes = argInt(args, "max_bytes", 1024, 9e5, 65536);
    return { code, thread, timeoutMs, maxBytes };
  },
  async run(ctx, params) {
    const game2 = needGame();
    const started2 = ctx.now();
    const n = ++evalCount;
    const source = params.thread === "js" ? `(async function (h) {
${params.code}
})` : `(function (h) {
${params.code}
})`;
    let body;
    try {
      body = game2.compile(`/debug/eval-${n}.js`, source);
    } catch (error) {
      return finish(failure("compile", errorObject(error)), ctx, started2);
    }
    if (typeof body !== "function") {
      const error = { name: "TypeError", message: "debug.eval: the code did not compile to a function body", stack: null };
      return finish(failure("compile", error), ctx, started2);
    }
    const h = buildKit(game2, ctx, params.thread, n);
    const call6 = body;
    const describe6 = (value) => game2.describe(value);
    if (params.thread === "main") {
      const outcome = await ctx.main(() => runMain(call6, h, params.maxBytes, describe6));
      return finish(outcome, ctx, started2);
    }
    const settled = await Promise.race([
      game2.onJs(() => runJs(call6, h, params.maxBytes, describe6)).then((outcome) => ({ outcome }), (error) => ({ outcome: failure("run", errorObject(error)) })),
      ctx.sleep(params.timeoutMs).then(() => null)
    ]);
    if (settled === null) {
      throw new OpsError("timeout", `debug.eval: the snippet did not settle in ${params.timeoutMs} ms and may still be running`);
    }
    return finish(settled.outcome, ctx, started2);
  }
};
function finish(outcome, ctx, started2) {
  return { ...outcome, elapsed_ms: Math.max(0, Math.round(ctx.now() - started2)), non_human: true };
}
function runMain(call6, h, maxBytes, describe6) {
  try {
    const value = call6(h);
    if (isThenable2(value)) {
      value.then(void 0, () => {
      });
      return failure("run", { name: "Error", message: THEN_MESSAGE, stack: null });
    }
    return success(value, maxBytes, describe6);
  } catch (error) {
    return failure("run", errorObject(error));
  }
}
async function runJs(call6, h, maxBytes, describe6) {
  try {
    return success(await call6(h), maxBytes, describe6);
  } catch (error) {
    return failure("run", errorObject(error));
  }
}
var hooksCommand = {
  op: "debug.hooks",
  fidelity: "read",
  il2cpp: false,
  symbols: [],
  parse(args) {
    onlyKeys(args, []);
    return null;
  },
  async run() {
    return { hooks: listHooks() };
  }
};
var unhookCommand = {
  op: "debug.unhook",
  fidelity: "high",
  il2cpp: false,
  symbols: [],
  parse(args) {
    onlyKeys(args, ["handle", "all"]);
    const key = exactlyOne(args, ["handle", "all"]);
    return key === "handle" ? { handle: argInt(args, "handle", 1, 9007199254740991), all: false } : { handle: null, all: argBool(args, "all") };
  },
  async run(_ctx, params) {
    const removed = [];
    if (params.handle !== null) {
      if (!hooks.has(params.handle))
        throw new OpsError("not_found", "no such hook", { what: "hook" });
      removeHook(params.handle);
      removed.push(params.handle);
    } else if (params.all) {
      for (const handle of [...hooks.keys()].sort((a, b2) => a - b2)) {
        removeHook(handle);
        removed.push(handle);
      }
    }
    return { removed, non_human: true };
  }
};
var commands11 = [evalCommand, hooksCommand, unhookCommand];

// src/assist/ops_game_debug.ts
function nameOf2(symbol) {
  return typeof symbol === "string" ? symbol : typeof symbol;
}
function missing(symbol) {
  return new Error(`debug: no ${nameOf2(symbol)}`);
}
function requireMain(key) {
  const current = Il2Cpp.currentThread;
  if (current === null || !current.handle.equals(Il2Cpp.mainThread.handle)) {
    throw new Error(`debug: ${key} calls the game: run it on the main thread (thread "main", or inside h.main)`);
  }
}
function guard(key, fn) {
  return function(...args) {
    requireMain(key);
    return fn.apply(this, args);
  };
}
function guardAll(prefix, source) {
  const copy = {};
  for (const [key, value] of Object.entries(source)) {
    copy[key] = typeof value === "function" ? guard(`${prefix}${key}`, value) : value;
  }
  return copy;
}
function classByName(symbol) {
  return (typeof symbol === "string" ? classOf(symbol) : null) ?? (() => {
    throw missing(symbol);
  })();
}
function methodByName(symbol) {
  const parsed = typeof symbol === "string" ? parseSymbol(symbol) : null;
  const klass = parsed !== null && parsed.kind === "method" ? findClass(parsed.assembly, parsed.path) : null;
  return (parsed === null || klass === null ? null : findMethod(klass, parsed.member, parsed.arity)) ?? (() => {
    throw missing(symbol);
  })();
}
function fieldByName(symbol) {
  const parsed = typeof symbol === "string" ? parseSymbol(symbol) : null;
  const klass = parsed !== null && parsed.kind === "field" ? findClass(parsed.assembly, parsed.path) : null;
  return (parsed === null || klass === null ? null : findField(klass, parsed.member)) ?? (() => {
    throw missing(symbol);
  })();
}
var runtimeInvoke = null;
function runtimeInvokeFunction() {
  if (runtimeInvoke === null) {
    const address = Process.getModuleByName("libil2cpp.so").getExportByName("il2cpp_runtime_invoke");
    runtimeInvoke = new NativeFunction(address, "pointer", ["pointer", "pointer", "pointer", "pointer"]);
  }
  return runtimeInvoke;
}
function bridge() {
  return Il2Cpp;
}
function isValueTypeKind(type) {
  const kinds = Il2Cpp.Type.Enum;
  return type.enumValue === kinds.VALUE_TYPE || type.enumValue === kinds.GENERIC_INSTANCE && type.class.isValueType;
}
function isNumber(value) {
  return typeof value === "number" && Number.isFinite(value);
}
function marshal(type, arg, index, keep, pins) {
  const kinds = Il2Cpp.Type.Enum;
  const reject = (why) => {
    throw new TypeError(`debug: invoke argument ${index} (${type.name}): ${why}`);
  };
  if (type.isByReference)
    reject("ref and out parameters are not supported");
  let kind = type.enumValue;
  let valueType = type;
  if (isValueTypeKind(type)) {
    if (type.class.isEnum) {
      valueType = type.class.baseType;
      kind = valueType.enumValue;
      if (!isNumber(arg))
        reject("an enum takes a number");
    } else {
      if ((type.class.fullName === "System.IntPtr" || type.class.fullName === "System.UIntPtr") && !(arg instanceof Il2Cpp.ValueType)) {
        kind = kinds.NINT;
      } else {
        if (!(arg instanceof Il2Cpp.ValueType) || !arg.type.class.handle.equals(type.class.handle))
          reject("expected a value of that struct");
        return arg.handle;
      }
    }
  }
  switch (kind) {
    case kinds.STRING:
    case kinds.OBJECT:
    case kinds.CLASS:
    case kinds.GENERIC_INSTANCE:
    case kinds.ARRAY:
    case kinds.NARRAY:
      if (arg === null)
        return NULL;
      if (typeof arg === "string" && kind === kinds.STRING) {
        const created = Il2Cpp.string(arg);
        pins.push(created.object.ref(false));
        return created.handle;
      }
      if (arg instanceof Il2Cpp.Object || arg instanceof Il2Cpp.String || arg instanceof Il2Cpp.Array) {
        if (!arg.handle.isNull()) {
          const argClass = (arg instanceof Il2Cpp.Object ? arg : arg.object).class;
          if (!type.class.isAssignableFrom(argClass))
            reject(`expected a ${type.class.fullName}, got a ${argClass.fullName}`);
        }
        return arg.handle;
      }
      return reject("expected an Il2Cpp object, string, array or null");
  }
  const buffer = Memory.alloc(8);
  keep.push(buffer);
  const wide = () => {
    if (!(isNumber(arg) && Number.isInteger(arg) || arg instanceof Int64 || arg instanceof UInt64))
      reject("expected an integer number, Int64 or UInt64");
    return arg;
  };
  switch (kind) {
    case kinds.BOOLEAN:
      if (typeof arg !== "boolean")
        reject("expected a boolean");
      buffer.writeU8(arg ? 1 : 0);
      return buffer;
    case kinds.BYTE:
    case kinds.UBYTE:
    case kinds.SHORT:
    case kinds.USHORT:
    case kinds.CHAR:
    case kinds.INT:
    case kinds.UINT:
      if (!isNumber(arg) || !Number.isInteger(arg))
        reject("expected an integer");
      bridge().write(buffer, arg, valueType);
      return buffer;
    case kinds.FLOAT:
    case kinds.DOUBLE:
      if (!isNumber(arg))
        reject("expected a number");
      bridge().write(buffer, arg, valueType);
      return buffer;
    case kinds.LONG: {
      const value = wide();
      buffer.writeS64(value instanceof UInt64 ? int64(value.toString()) : value);
      return buffer;
    }
    case kinds.ULONG: {
      const value = wide();
      buffer.writeU64(value instanceof Int64 ? uint64(value.toString()) : value);
      return buffer;
    }
    case kinds.NINT:
    case kinds.NUINT:
      if (!(arg instanceof NativePointer || isNumber(arg) && Number.isInteger(arg)))
        reject("expected an integer number or a NativePointer");
      buffer.writePointer(arg instanceof NativePointer ? arg : ptr(arg));
      return buffer;
  }
  return reject("this parameter type is not supported");
}
function unboxed(returned) {
  return new Il2Cpp.Object(returned).unbox();
}
function resultOf(type, returned) {
  const kinds = Il2Cpp.Type.Enum;
  if (type.enumValue === kinds.VOID)
    return void 0;
  if (returned.isNull())
    return null;
  if (isValueTypeKind(type))
    return unboxed(returned);
  switch (type.enumValue) {
    case kinds.STRING:
      return new Il2Cpp.String(returned);
    case kinds.ARRAY:
    case kinds.NARRAY:
      return new Il2Cpp.Array(returned);
    case kinds.OBJECT:
    case kinds.CLASS:
    case kinds.GENERIC_INSTANCE:
      return new Il2Cpp.Object(returned);
  }
  return bridge().read(unboxed(returned).handle, type);
}
function managedException(exception) {
  const thrown = new Il2Cpp.Object(exception);
  const message2 = thrown.tryField("_message")?.value;
  const text5 = message2 === void 0 || message2.handle.isNull() ? null : message2.content;
  const named = thrown.class.fullName;
  const error = new Error(text5 === null || text5 === "" ? named : `${named}: ${text5}`);
  error.name = "ManagedException";
  return error;
}
function invoke(method5, instance, ...args) {
  if (!(method5 instanceof Il2Cpp.Method))
    throw new TypeError("debug: invoke needs an Il2Cpp.Method");
  if (method5.isGeneric && !method5.isInflated)
    throw new TypeError("debug: invoke does not take a generic method definition");
  const parameters = method5.parameters;
  if (parameters.some((parameter) => parameter.type.isByReference))
    throw new TypeError("debug: invoke does not take ref or out parameters");
  if (method5.virtualAddress.isNull())
    throw new TypeError(`debug: ${method5.class.fullName}::${method5.name} has no code to invoke`);
  let receiver = NULL;
  if (method5.isStatic) {
    if (instance !== null)
      throw new TypeError("debug: a static method takes a null instance");
  } else {
    if (method5.class.isValueType)
      throw new TypeError("debug: invoke does not take an instance method of a value type");
    if (!(instance instanceof Il2Cpp.Object || instance instanceof Il2Cpp.String || instance instanceof Il2Cpp.Array) || instance.handle.isNull()) {
      throw new TypeError("debug: an instance method takes a non-null Il2Cpp.Object, Il2Cpp.String or Il2Cpp.Array");
    }
    const object = instance instanceof Il2Cpp.Object ? instance : instance.object;
    const wanted = method5.class.handle;
    if (![...object.class.hierarchy({ includeCurrent: true })].some((klass) => klass.handle.equals(wanted))) {
      throw new TypeError(`debug: the instance is a ${object.class.fullName}, not a ${method5.class.fullName}`);
    }
    receiver = instance.handle;
  }
  if (args.length !== parameters.length)
    throw new TypeError(`debug: ${method5.name} takes ${parameters.length} argument(s), not ${args.length}`);
  const keep = [];
  const pins = [];
  try {
    const values = Memory.alloc(Math.max(1, args.length) * Process.pointerSize);
    keep.push(values);
    args.forEach((arg, index) => {
      values.add(index * Process.pointerSize).writePointer(marshal(parameters[index].type, arg, index, keep, pins));
    });
    const slot = Memory.alloc(Process.pointerSize);
    slot.writePointer(NULL);
    const returned = runtimeInvokeFunction()(method5.handle, receiver, values, slot);
    const exception = slot.readPointer();
    if (!exception.isNull())
      throw managedException(exception);
    return resultOf(method5.returnType, returned);
  } finally {
    for (const handle of pins)
      handle.free();
  }
}
function handleOf2(value) {
  return value.handle.toString();
}
function describe5(value) {
  if (value === Il2Cpp || value === Il2Cpp.application)
    return { json: "[Il2Cpp]" };
  if (value instanceof Il2Cpp.String)
    return { json: value.handle.isNull() ? null : value.content };
  if (value instanceof Il2Cpp.Array) {
    if (value.handle.isNull())
      return { json: null };
    return { json: { $il2cpp: "array", class: value.elementType.class.fullName, length: value.length, handle: handleOf2(value) } };
  }
  if (value instanceof Il2Cpp.Object) {
    if (value.handle.isNull())
      return { json: null };
    return { json: { $il2cpp: "object", class: value.class.fullName, handle: handleOf2(value) } };
  }
  if (value instanceof Il2Cpp.ValueType) {
    return { json: { $il2cpp: "struct", class: value.type.class.fullName, value: enumValue(value), handle: handleOf2(value) } };
  }
  if (value instanceof Il2Cpp.Class) {
    return { json: { $il2cpp: "class", class: value.fullName, assembly: value.assemblyName, handle: handleOf2(value) } };
  }
  if (value instanceof Il2Cpp.Method) {
    return {
      json: {
        $il2cpp: "method",
        class: value.class.fullName,
        name: value.name,
        arity: value.parameterCount,
        static: value.isStatic,
        address: value.virtualAddress.toString()
      }
    };
  }
  if (value instanceof Il2Cpp.Field) {
    return { json: { $il2cpp: "field", class: value.class.fullName, name: value.name, static: value.isStatic, type: value.type.name } };
  }
  if (value instanceof NativePointer || value instanceof Int64 || value instanceof UInt64)
    return { json: value.toString() };
  return null;
}
function attach(target, callbacks) {
  let label;
  let address;
  if (target instanceof Il2Cpp.Method) {
    label = `${target.class.fullName}::${target.name}/${target.parameterCount}`;
    address = target.virtualAddress;
  } else if (typeof target === "string") {
    label = target;
    address = methodByName(target).virtualAddress;
  } else if (target instanceof NativePointer) {
    label = target.toString();
    address = target;
  } else {
    throw new TypeError("debug: a hook target is an Il2Cpp.Method, a method symbol string or a NativePointer");
  }
  if (address.isNull())
    throw new Error(`debug: ${label} has no code to hook`);
  const listener = Interceptor.attach(address, callbacks);
  return { label, address: address.toString(), detach: () => listener.detach() };
}
var ADAPTERS = {
  readback: adapter,
  units: adapter2,
  mech17: adapter3,
  battle: adapter4,
  nav: adapter5,
  stage: adapter6,
  popup: adapter8,
  story: adapter7,
  ui: adapter9
};
function adaptersView() {
  const view = {};
  for (const [name, build2] of Object.entries(ADAPTERS)) {
    let built = null;
    Object.defineProperty(view, name, {
      enumerable: true,
      get: () => built ??= guardAll(`adapters.${name}.`, build2())
    });
  }
  return view;
}
function kit() {
  return {
    Il2Cpp,
    cls: classByName,
    method: methodByName,
    field: fieldByName,
    enumMember,
    enumValue,
    singleton: guard("singleton", singleton),
    find: guard("find", findObjectsOfType),
    call: guard("call", call2),
    battle: guard("battle", battleController),
    units: guard("units", () => {
      const battle = battleController();
      return battle === null ? [] : allUnits(battle);
    }),
    unit: guard("unit", (uid) => {
      const battle = battleController();
      return battle === null ? null : unitByUid(battle, uid);
    }),
    adapters: adaptersView(),
    common: guardAll("common.", ops_game_common_exports),
    invoke: guard("invoke", invoke)
  };
}
function adapter10() {
  return {
    compile: (name, source) => Script.evaluate(name, source),
    onJs: (fn) => Il2Cpp.perform(fn),
    kit,
    describe: describe5,
    attach
  };
}

// src/assist/ops_registry.ts
function domain(name, module, adapter11) {
  return { domain: name, commands: module.commands, adapter: adapter11, start: module.start };
}
function registrations() {
  return [
    { domain: "core", commands, adapter: () => ({}) },
    domain("readback", ops_cmd_readback_exports, adapter),
    domain("units", ops_cmd_units_exports, adapter2),
    domain("mech17", ops_cmd_mech17_exports, adapter3),
    domain("battle", ops_cmd_battle_exports, adapter4),
    domain("nav", ops_cmd_nav_exports, adapter5),
    domain("stage", ops_cmd_stage_exports, adapter6),
    domain("story", ops_cmd_story_exports, adapter7),
    domain("popup", ops_cmd_popup_exports, adapter8),
    domain("ui", ops_cmd_ui_exports, adapter9),
    domain("debug", ops_cmd_debug_exports, adapter10)
  ];
}

// src/assist/ops_server.ts
var READ_BYTES = 4096;
var ACCEPT_RETRY_MS = 500;
function listenLoopback(port) {
  return Socket.listen({ family: "ipv4", host: "127.0.0.1", port, backlog: 4 });
}
function transportFor(connection, log3, onBroken) {
  let tail = Promise.resolve();
  let broken = false;
  return {
    write(bytes) {
      const data = bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength);
      tail = tail.then(async () => {
        if (!broken)
          await connection.output.writeAll(data);
      }).catch((error) => {
        broken = true;
        log3("warn", `connection write failed: ${error}`.slice(0, 160));
        onBroken();
      });
      return tail;
    },
    close() {
      tail = tail.then(() => connection.close()).catch((error) => {
        log3("warn", `connection close failed: ${error}`.slice(0, 160));
      });
    }
  };
}
async function serve(connection, engine, log3) {
  let session = null;
  session = engine.accept(transportFor(connection, log3, () => session?.peerClosed()));
  if (session === null)
    return;
  try {
    for (; ; ) {
      const chunk = await connection.input.read(READ_BYTES);
      if (chunk.byteLength === 0)
        break;
      await session.feed(new Uint8Array(chunk));
    }
  } catch (error) {
    log3("warn", `connection read ended: ${error}`.slice(0, 160));
  } finally {
    session.peerClosed();
  }
}
function startAccepting(listener, engine, log3) {
  let stopped = false;
  const loop2 = async () => {
    let failing = false;
    while (!stopped) {
      try {
        const connection = await listener.accept();
        failing = false;
        serve(connection, engine, log3).catch((error) => log3("error", `connection failed: ${error}`.slice(0, 160)));
      } catch (error) {
        if (stopped)
          return;
        if (!failing)
          log3("error", `accept failed: ${error}`.slice(0, 160));
        failing = true;
        await new Promise((resolve2) => setTimeout(resolve2, ACCEPT_RETRY_MS));
      }
    }
  };
  loop2();
  return () => {
    stopped = true;
    listener.close().catch((error) => log3("warn", `listener close failed: ${error}`.slice(0, 160)));
  };
}

// src/assist/ops_runtime.ts
var IL2CPP_WAIT_TRIES = 600;
var IL2CPP_READY_MS = 1e4;
var HOST_FILE_NAME = "auto-ops.json";
var timers = {
  now: () => Date.now(),
  setTimeout: (fn, ms) => setTimeout(fn, ms),
  clearTimeout: (handle) => clearTimeout(handle)
};
var ring2 = new LogRing(timers);
var started = false;
var startFailed = false;
var runner = null;
var ops = /* @__PURE__ */ new Map();
var registered = [];
var resolved = false;
var clientVersion = null;
var versionRead = "none";
var versionWarned = false;
function opsLog(level, text5) {
  const line = `[ops] ${text5}`;
  if (level === "info")
    console.log(line);
  else if (level === "warn")
    console.warn(line);
  else
    console.error(line);
}
function formatArg(value) {
  if (typeof value === "string")
    return value;
  try {
    return String(value);
  } catch {
    return "[unprintable]";
  }
}
function installConsoleCapture() {
  const wrap2 = (level, original) => (...args) => {
    ring2.add(level, args.map(formatArg).join(" "));
    original(...args);
  };
  console.log = wrap2("info", console.log.bind(console));
  console.warn = wrap2("warn", console.warn.bind(console));
  console.error = wrap2("error", console.error.bind(console));
}
function sleep(ms) {
  return new Promise((resolve2) => setTimeout(resolve2, ms));
}
function message(error) {
  return String(error instanceof Error ? error.message : error);
}
var coreGame = {
  uptimeMs: () => Date.now() - startedAt,
  client: () => {
    if (versionRead === "failed")
      readClientVersion();
    return clientVersion;
  },
  ready: () => resolved,
  opRows: () => [...ops.values()].map((entry) => ({
    op: entry.command.op,
    status: entry.status,
    missing: entry.missing,
    fidelity: entry.command.fidelity
  })),
  readLog: (after, limit) => ring2.read(after, limit)
};
function packageName() {
  try {
    const bytes = new Uint8Array(File.readAllBytes("/proc/self/cmdline"));
    const end = bytes.indexOf(0);
    const name = String.fromCharCode(...bytes.subarray(0, end < 0 ? bytes.length : end)).split(":")[0];
    return name === "" ? GAME_PACKAGE : name;
  } catch (error) {
    opsLog("warn", `package name unreadable, using ${GAME_PACKAGE}: ${message(error)}`.slice(0, 160));
    return GAME_PACKAGE;
  }
}
async function writeHostFile(content, boundAt) {
  const mkdir = new SystemFunction(Module.getGlobalExportByName("mkdir"), "int", ["pointer", "int"]);
  const rename = new SystemFunction(Module.getGlobalExportByName("rename"), "int", ["pointer", "pointer"]);
  const directory = `/sdcard/Android/data/${packageName()}/files`;
  const target = `${directory}/${HOST_FILE_NAME}`;
  const temp = `${target}.tmp`;
  let retried = false;
  for (; ; ) {
    const made = mkdir(Memory.allocUtf8String(directory), 511);
    const step = hostFileStep(made.value, made.errno, Date.now() - boundAt);
    if (step === "write") {
      try {
        File.writeAllText(temp, content());
        const moved = rename(Memory.allocUtf8String(temp), Memory.allocUtf8String(target));
        if (moved.value !== 0)
          throw new Error(`rename failed, errno ${moved.errno}`);
      } catch (error) {
        return { ok: false, reason: `ops hostfile: ${message(error)}`, missingDir: false };
      }
      if (retried)
        opsLog("info", "game directory appeared, the token file is written");
      return { ok: true };
    }
    if (step === "fail") {
      const missingDir = made.errno === ERRNO_ENOENT;
      return {
        ok: false,
        missingDir,
        reason: missingDir ? "ops hostfile: game directory missing" : `ops hostfile: mkdir failed, errno ${made.errno}`
      };
    }
    if (!retried)
      opsLog("info", `game directory missing, retrying every ${HOSTFILE_RETRY_MS} ms`);
    retried = true;
    await sleep(HOSTFILE_RETRY_MS);
  }
}
function drawToken() {
  const file = new File("/dev/urandom", "rb");
  try {
    return tokenFromBytes(new Uint8Array(file.readBytes(TOKEN_BYTES)));
  } finally {
    file.close();
  }
}
function validPort(value) {
  return typeof value === "number" && Number.isInteger(value) && value >= 1024 && value <= 65535;
}
async function failStart(listener, reason, writeError) {
  startFailed = true;
  status.err = reason.slice(0, 160);
  opsLog("error", status.err);
  if (listener !== null)
    await listener.close().catch((error) => opsLog("warn", `listener close failed: ${message(error)}`.slice(0, 160)));
  if (!writeError)
    return;
  const written = await writeHostFile(() => hostFileError(reason, Date.now()), Date.now());
  if (!written.ok)
    opsLog("warn", `${written.reason}: the error file is not written`.slice(0, 160));
}
async function startListener(rawPort) {
  if (!validPort(rawPort)) {
    await failStart(null, "ops config invalid", true);
    return;
  }
  let listener;
  try {
    listener = await listenLoopback(rawPort);
  } catch (error) {
    await failStart(null, `ops listen: ${message(error)}`, true);
    return;
  }
  const boundAt = Date.now();
  let token;
  try {
    token = drawToken();
  } catch (error) {
    await failStart(listener, `ops token: ${message(error)}`, true);
    return;
  }
  const written = await writeHostFile(() => hostFileSuccess(rawPort, token, Date.now()), boundAt);
  if (!written.ok) {
    await failStart(listener, written.reason, !written.missingDir);
    return;
  }
  const engine = new OpsEngine({ token, timers, limits: LIMITS, ops, log: opsLog });
  startAccepting(listener, engine, opsLog);
  opsLog("info", `listening on 127.0.0.1:${rawPort}`);
}
function markUnresolvable(reason) {
  for (const entry of ops.values()) {
    if (entry.status !== "pending")
      continue;
    entry.status = "unsupported";
    entry.missing = entry.command.symbols.slice();
  }
  opsLog("error", `symbol resolution failed: ${reason}`.slice(0, 160));
}
async function waitForIl2Cpp() {
  for (let attempt = 0; attempt < IL2CPP_WAIT_TRIES; attempt++) {
    if (Process.findModuleByName("libil2cpp.so") !== null) {
      const remaining = IL2CPP_READY_MS - (Date.now() - startedAt);
      if (remaining > 0)
        await sleep(remaining);
      return true;
    }
    await sleep(100);
  }
  return false;
}
function resolveOps() {
  try {
    runner = createGameRunner((text5) => opsLog("error", text5));
  } catch (error) {
    markUnresolvable(message(error));
    return;
  }
  try {
    const cache = /* @__PURE__ */ new Map();
    for (const entry of ops.values()) {
      if (entry.status !== "pending")
        continue;
      entry.missing = missingSymbols(entry.command, cache);
      entry.status = entry.missing.length === 0 ? "ok" : "unsupported";
    }
  } catch (error) {
    markUnresolvable(message(error));
    return;
  }
  if (!startFailed)
    runStarts(registered, ops, opsLog);
  readClientVersion();
}
function readClientVersion() {
  if (runner === null)
    return;
  versionRead = "reading";
  runner.main(() => applicationVersion()).then((version) => {
    clientVersion = version;
    versionRead = "done";
  }, (error) => {
    if (!versionWarned)
      opsLog("warn", `client version unreadable: ${message(error)}`.slice(0, 160));
    versionWarned = true;
    versionRead = "failed";
  });
}
async function resolveWhenReady() {
  if (!await waitForIl2Cpp()) {
    markUnresolvable("libil2cpp.so not found after 60 s");
  } else if (startFailed) {
    return;
  } else {
    await Il2Cpp.perform(resolveOps);
  }
  resolved = true;
  opsLog("info", "symbols resolved");
}
function startOps(rawPort) {
  if (started)
    return;
  started = true;
  installConsoleCapture();
  registered = registrations();
  ops = buildOpTable(registered, { runner: () => runner, timers, log: opsLog });
  bindCoreGame(coreGame);
  startListener(rawPort).catch((error) => {
    startFailed = true;
    status.err = `ops runtime: ${message(error)}`.slice(0, 160);
    opsLog("error", status.err);
  });
  resolveWhenReady().catch((error) => {
    markUnresolvable(message(error));
    resolved = true;
  });
}

// src/assist/index.ts
var POLL_TIMEOUT_MS = 3e3;
var IL2CPP_WAIT_TRIES2 = 600;
var HOOK_START_MS = 1e4;
var installed2 = /* @__PURE__ */ new Set();
var bad2 = /* @__PURE__ */ new Set();
var failedFor = /* @__PURE__ */ new Map();
var pollTimer = null;
var pollBusy = false;
var pollOk = null;
function log2(message2) {
  console.log(`[assist] ${message2}`);
}
function fail(where, error) {
  status.err = `${where}: ${error}`.slice(0, 160);
  log2(`err ${status.err}`);
}
function sleep2(ms) {
  return new Promise((resolve2) => setTimeout(resolve2, ms));
}
function statusQuery() {
  const hooks2 = status.hooks.concat(KEYS.filter((key) => installed2.has(key)));
  const fields = {
    v: SCRIPT_VERSION,
    stage: status.stage,
    il2cpp: status.il2cpp ? 1 : 0,
    hooks: hooks2.join(","),
    bad: KEYS.filter((key) => bad2.has(key)).join(","),
    battle: status.battle ?? "none",
    wins: status.wins,
    last_win: status.lastWin,
    rev: status.rev,
    rva: status.rva,
    err: status.err,
    up: Math.round((Date.now() - startedAt) / 1e3)
  };
  return Object.entries(fields).map(([name, value]) => `${name}=${encodeURIComponent(String(value))}`).join("&");
}
function needsWork(feature) {
  const want = settings.flags[feature.key];
  return want !== installed2.has(feature.key) && failedFor.get(feature.key) !== want;
}
function reconcileOne(feature) {
  if (!needsWork(feature))
    return;
  const want = settings.flags[feature.key];
  try {
    if (want) {
      try {
        feature.install();
      } catch (error) {
        try {
          feature.revert();
        } catch (cleanupError) {
          log2(`cleanup ${feature.key}: ${cleanupError}`);
        }
        throw error;
      }
      installed2.add(feature.key);
      log2(`${feature.key} installed`);
    } else {
      feature.revert();
      installed2.delete(feature.key);
      log2(`${feature.key} reverted`);
    }
    failedFor.delete(feature.key);
    bad2.delete(feature.key);
  } catch (error) {
    failedFor.set(feature.key, want);
    bad2.add(feature.key);
    fail(`${want ? "install" : "revert"} ${feature.key}`, error);
  }
}
function reconcile() {
  for (const [key, want] of failedFor) {
    if (settings.flags[key] !== want)
      failedFor.delete(key);
  }
  if (!status.il2cpp || !FEATURES.some(needsWork))
    return;
  Il2Cpp.perform(() => {
    for (const feature of FEATURES)
      reconcileOne(feature);
  }).catch((error) => fail("features", error));
}
var coreListener = {
  ready() {
    log2(`hooks ready ${status.rva}`);
    reconcile();
  },
  won(level, seconds) {
    log2(`auto-win: FinishGame(WIN, false, null) level=${level} t=${seconds.toFixed(1)}s wins=${status.wins}`);
  },
  failed(error) {
    fail("win", error);
  }
};
async function poll() {
  if (pollBusy)
    return;
  pollBusy = true;
  try {
    const state3 = await httpGet(settings.control_url, `/obc/assist/state?${statusQuery()}`, POLL_TIMEOUT_MS, settings.poll_ms);
    if (pollOk !== true)
      log2(`control reachable at ${settings.control_url}`);
    pollOk = true;
    applyState(state3);
    reconcile();
  } catch (error) {
    if (pollOk !== false)
      fail("poll", error);
    pollOk = false;
  } finally {
    pollBusy = false;
  }
}
function startPolling() {
  if (pollTimer !== null || !settings.control_url)
    return;
  poll();
  pollTimer = setInterval(poll, settings.poll_ms);
}
async function waitForIl2Cpp2() {
  for (let attempt = 0; attempt < IL2CPP_WAIT_TRIES2; attempt++) {
    if (Process.findModuleByName("libil2cpp.so") !== null) {
      const remaining = HOOK_START_MS - (Date.now() - startedAt);
      if (remaining > 0)
        await sleep2(remaining);
      return true;
    }
    await sleep2(100);
  }
  return false;
}
rpc.exports = {
  init(stage, parameters) {
    status.stage = String(stage);
    const values = parameters ?? {};
    const url = values.control_url;
    if (typeof url === "string" && url !== "") {
      if (isSupportedUrl(url))
        settings.control_url = url;
      else
        status.err = "unsupported control_url";
    }
    const pollMs = values.poll_ms;
    settings.poll_ms = typeof pollMs === "number" && pollMs >= 250 && pollMs <= 6e4 ? pollMs : DEFAULT_POLL_MS;
    if (values.ops_port !== void 0)
      startOps(values.ops_port);
    log2(`v${SCRIPT_VERSION} init stage=${stage} control_url=${settings.control_url || "(none)"}`);
    startPolling();
  }
};
waitForIl2Cpp2().then((found) => {
  if (!found) {
    fail("load", "libil2cpp.so not found after 60 s");
    return;
  }
  Il2Cpp.perform(() => installCoreHooks(coreListener)).catch((error) => fail("hooks", error));
});
