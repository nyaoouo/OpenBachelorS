"use strict";
(() => {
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
    function unityEngineCall(method) {
      const handle2 = Il2Cpp3.exports.resolveInternalCall(Memory.allocUtf8String("UnityEngine.Application::" + method));
      const nativeFunction = new NativeFunction(handle2, "pointer", []);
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
      const handle2 = Il2Cpp3.$config.exports?.[exportName]?.() ?? Il2Cpp3.module.findExportByName(exportName) ?? Il2Cpp3.memorySnapshotExports[exportName];
      const target = new NativeFunction(handle2 ?? NULL, retType, argTypes);
      return target.isNull() ? new Proxy(target, {
        get(value, name) {
          const property = value[name];
          return typeof property === "function" ? property.bind(value) : property;
        },
        apply() {
          if (handle2 == null) {
            raise(`couldn't resolve export ${exportName}`);
          } else if (handle2.isNull()) {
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
          const state = Il2Cpp3.exports.livenessCalculationBegin(klass, 0, chooseCallback, NULL, onWorld, onWorld);
          Il2Cpp3.exports.livenessCalculationFromStatics(state);
          Il2Cpp3.exports.livenessCalculationEnd(state);
        } else {
          const realloc = (handle2, size) => {
            if (!handle2.isNull() && size.compare(0) == 0) {
              Il2Cpp3.free(handle2);
              return NULL;
            } else {
              return Il2Cpp3.alloc(size);
            }
          };
          const reallocCallback = new NativeCallback(realloc, "pointer", ["pointer", "size_t", "pointer"]);
          this.stopWorld();
          const state = Il2Cpp3.exports.livenessAllocateStruct(klass, 0, chooseCallback, NULL, reallocCallback);
          Il2Cpp3.exports.livenessCalculationFromStatics(state);
          Il2Cpp3.exports.livenessFinalize(state);
          this.startWorld();
          Il2Cpp3.exports.livenessFreeStruct(state);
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
      const handle2 = Process.findModuleByName("libc.so")?.findExportByName("__system_property_get");
      if (handle2) {
        const __system_property_get = new NativeFunction(handle2, "void", ["pointer", "pointer"]);
        const value = Memory.alloc(92).writePointer(NULL);
        __system_property_get(Memory.allocUtf8String(name), value);
        return value.readCString() ?? void 0;
      }
    }
  })(Android || (Android = {}));
  function raise(message) {
    const error = new Error(message);
    error.name = "Il2CppError";
    error.stack = error.stack?.replace(/^(Il2Cpp)?Error/, "\x1B[0m\x1B[38;5;9mil2cpp\x1B[0m")?.replace(/\n    at (.+) \((.+):(.+)\)/, "\x1B[3m\x1B[2m")?.concat("\x1B[0m");
    throw error;
  }
  function warn(message) {
    globalThis.console.log(`\x1B[38;5;11mil2cpp\x1B[0m: ${message}`);
  }
  function ok(message) {
    globalThis.console.log(`\x1B[38;5;10mil2cpp\x1B[0m: ${message}`);
  }
  function inform(message) {
    globalThis.console.log(`\x1B[38;5;12mil2cpp\x1B[0m: ${message}`);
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
  function cyrb53(str) {
    let h1 = 3735928559;
    let h2 = 1103547991;
    for (let i = 0, ch; i < str.length; i++) {
      ch = str.charCodeAt(i);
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
    return cyrb53(module.enumerateExports().sort((a, b) => a.name.localeCompare(b.name)).map((_) => _.name + _.address.sub(module.base)).join(""));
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
    let handle2 = block(iterator);
    while (!handle2.isNull()) {
      array.push(handle2);
      handle2 = block(iterator);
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
        const handle2 = argArray[0].toUInt32();
        if (!this.cache.has(handle2)) {
          this.cache.set(handle2, new Target(argArray[0]));
        }
        return this.cache.get(handle2);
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
    function gte(a, b) {
      return compare(a, b) >= 0;
    }
    UnityVersion2.gte = gte;
    function lt(a, b) {
      return compare(a, b) < 0;
    }
    UnityVersion2.lt = lt;
    function compare(a, b) {
      const aMatches = a.match(pattern);
      const bMatches = b.match(pattern);
      for (let i = 1; i <= 3; i++) {
        const a2 = Number(aMatches?.[i] ?? -1);
        const b2 = Number(bMatches?.[i] ?? -1);
        if (a2 > b2)
          return 1;
        else if (a2 < b2)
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
    function read(pointer, type) {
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
    Il2Cpp3.read = read;
    function write2(pointer, value, type) {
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
    Il2Cpp3.write = write2;
    function fromFridaValue(value, type) {
      if (globalThis.Array.isArray(value)) {
        const handle2 = Memory.alloc(type.class.valueTypeSize);
        const fields = type.class.fields.filter((_) => !_.isStatic);
        for (let i = 0; i < fields.length; i++) {
          const convertedValue = fromFridaValue(value[i], fields[i].type);
          write2(handle2.add(fields[i].offset).sub(Il2Cpp3.Object.headerSize), convertedValue, fields[i].type);
        }
        return new Il2Cpp3.ValueType(handle2, type);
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
      const module = tryModule() ?? await new Promise((resolve) => {
        const [moduleName, fallbackModuleName] = getExpectedModuleNames();
        const timeout = setTimeout(() => {
          warn(`after 10 seconds, IL2CPP module '${moduleName}' has not been loaded yet, is the app running?`);
        }, 1e4);
        const moduleObserver = Process.attachModuleObserver({
          onAdded(module2) {
            if (module2.name == moduleName || fallbackModuleName && module2.name == fallbackModuleName) {
              clearTimeout(timeout);
              setImmediate(() => {
                resolve(module2);
                moduleObserver.detach();
              });
            }
          }
        });
      });
      Reflect.defineProperty(Il2Cpp3, "module", { value: module });
      if (Il2Cpp3.exports.getCorlib().isNull()) {
        return await new Promise((resolve) => {
          const timeout = setTimeout(() => {
            if (!Il2Cpp3.exports.getCorlib().isNull()) {
              warn(`resuming execution despite IL2CPP initialization not being captured in time, please open an issue as this is suboptimal`);
              interceptor.detach();
              resolve(false);
            }
          }, 1e3);
          const interceptor = Interceptor.attach(Il2Cpp3.exports.initialize, {
            onEnter() {
              clearTimeout(timeout);
            },
            onLeave() {
              interceptor.detach();
              blocking ? resolve(true) : setImmediate(() => resolve(false));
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
        const result2 = block();
        return result2 instanceof Promise ? await result2 : result2;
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
            const message = `
${this.#state.buffer.join("\n")}
`;
            if (this.#verbose) {
              inform(message);
            } else {
              const hash = cyrb53(message);
              if (!this.#state.history.has(hash)) {
                this.#state.history.add(hash);
                inform(message);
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
      classes(...classes) {
        this.#classes = classes;
        return this;
      }
      /** Sets the passed `methods` as the target methods. */
      methods(...methods) {
        this.#methods = methods;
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
        const filterMethod = (method) => {
          if (this.#parameterFilter == void 0) {
            this.#targets.push(method);
            return;
          }
          for (const parameter of method.parameters) {
            if (this.#parameterFilter(parameter)) {
              this.#targets.push(method);
              break;
            }
          }
        };
        const filterMethods = (values) => {
          for (const method of values) {
            filterMethod(method);
          }
        };
        const filterClass = (klass) => {
          if (this.#methodFilter == void 0) {
            filterMethods(klass.methods);
            return;
          }
          for (const method of klass.methods) {
            if (this.#methodFilter(method)) {
              filterMethod(method);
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
        const filterDomain = (domain) => {
          if (this.#assemblyFilter == void 0) {
            filterAssemblies(domain.assemblies);
            return;
          }
          for (const assembly of domain.assemblies) {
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
    function trace(parameters2 = false) {
      const applier = () => (method, state, threadId) => {
        const paddedVirtualAddress = method.relativeVirtualAddress.toString(16).padStart(8, "0");
        Interceptor.attach(method.virtualAddress, {
          onEnter() {
            if (this.threadId == threadId) {
              state.buffer.push(`\x1B[2m0x${paddedVirtualAddress}\x1B[0m ${`\u2502 `.repeat(state.depth++)}\u250C\u2500\x1B[35m${method.class.type.name}::\x1B[1m${method.name}\x1B[0m\x1B[0m`);
            }
          },
          onLeave() {
            if (this.threadId == threadId) {
              state.buffer.push(`\x1B[2m0x${paddedVirtualAddress}\x1B[0m ${`\u2502 `.repeat(--state.depth)}\u2514\u2500\x1B[33m${method.class.type.name}::\x1B[1m${method.name}\x1B[0m\x1B[0m`);
              state.flush();
            }
          }
        });
      };
      const applierWithParameters = () => (method, state, threadId) => {
        const paddedVirtualAddress = method.relativeVirtualAddress.toString(16).padStart(8, "0");
        const startIndex = +!method.isStatic | +Il2Cpp3.unityVersionIsBelow201830;
        const callback = function(...args) {
          if (this.threadId == threadId) {
            const thisParameter = method.isStatic ? void 0 : new Il2Cpp3.Parameter("this", -1, method.class.type);
            const parameters3 = thisParameter ? [thisParameter].concat(method.parameters) : method.parameters;
            state.buffer.push(`\x1B[2m0x${paddedVirtualAddress}\x1B[0m ${`\u2502 `.repeat(state.depth++)}\u250C\u2500\x1B[35m${method.class.type.name}::\x1B[1m${method.name}\x1B[0m\x1B[0m(${parameters3.map((e) => `\x1B[32m${e.name}\x1B[0m = \x1B[31m${Il2Cpp3.fromFridaValue(args[e.position + startIndex], e.type)}\x1B[0m`).join(", ")})`);
          }
          const returnValue = method.nativeFunction(...args);
          if (this.threadId == threadId) {
            state.buffer.push(`\x1B[2m0x${paddedVirtualAddress}\x1B[0m ${`\u2502 `.repeat(--state.depth)}\u2514\u2500\x1B[33m${method.class.type.name}::\x1B[1m${method.name}\x1B[0m\x1B[0m${returnValue == void 0 ? "" : ` = \x1B[36m${Il2Cpp3.fromFridaValue(returnValue, method.returnType)}`}\x1B[0m`);
            state.flush();
          }
          return returnValue;
        };
        method.revert();
        const nativeCallback = new NativeCallback(callback, method.returnType.fridaAlias, method.fridaSignature);
        Interceptor.replace(method.virtualAddress, nativeCallback);
      };
      return new Il2Cpp3.Tracer(parameters2 ? applierWithParameters() : applier());
    }
    Il2Cpp3.trace = trace;
    function backtrace(mode) {
      const methods = Il2Cpp3.domain.assemblies.flatMap((_) => _.image.classes.flatMap((_2) => _2.methods.filter((_3) => !_3.virtualAddress.isNull()))).sort((_, __) => _.virtualAddress.compare(__.virtualAddress));
      const searchInsert = (target) => {
        let left = 0;
        let right = methods.length - 1;
        while (left <= right) {
          const pivot = Math.floor((left + right) / 2);
          const comparison = methods[pivot].virtualAddress.compare(target);
          if (comparison == 0) {
            return methods[pivot];
          } else if (comparison > 0) {
            right = pivot - 1;
          } else {
            left = pivot + 1;
          }
        }
        return methods[right];
      };
      const applier = () => (method, state, threadId) => {
        Interceptor.attach(method.virtualAddress, function() {
          if (this.threadId == threadId) {
            const handles = globalThis.Thread.backtrace(this.context, mode);
            handles.unshift(method.virtualAddress);
            for (const handle2 of handles) {
              if (handle2.compare(Il2Cpp3.module.base) > 0 && handle2.compare(Il2Cpp3.module.base.add(Il2Cpp3.module.size)) < 0) {
                const method2 = searchInsert(handle2);
                if (method2) {
                  const offset = handle2.sub(method2.virtualAddress);
                  if (offset.compare(4095) < 0) {
                    state.buffer.push(`\x1B[2m0x${method2.relativeVirtualAddress.toString(16).padStart(8, "0")}\x1B[0m\x1B[2m+0x${offset.toString(16).padStart(3, `0`)}\x1B[0m ${method2.class.type.name}::\x1B[1m${method2.name}\x1B[0m`);
                  }
                }
              }
            }
            state.flush();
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
      *hierarchy(options) {
        let klass = options?.includeCurrent ?? true ? this : this.parent;
        while (klass) {
          yield klass;
          klass = klass.parent;
        }
      }
      /** Builds a generic instance of the current generic class. */
      inflate(...classes) {
        if (!this.isGeneric) {
          raise(`cannot inflate class ${this.type.name} as it has no generic parameters`);
        }
        if (this.generics.length != classes.length) {
          raise(`cannot inflate class ${this.type.name} as it needs ${this.generics.length} generic parameter(s), not ${classes.length}`);
        }
        const types = classes.map((_) => _.type.object);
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
        const handle2 = Memory.alloc(Process.pointerSize);
        Il2Cpp3.exports.fieldGetStaticValue(this.handle, handle2);
        return Il2Cpp3.read(handle2, this.type);
      }
      /** Sets the value of this field. Thread static or literal values cannot be altered yet. */
      set value(value) {
        if (!this.isStatic) {
          raise(`cannot access instance field ${this.class.type.name}::${this.name} from a class, use an object instead`);
        }
        if (this.isThreadStatic || this.isLiteral) {
          raise(`cannot write the value of field ${this.name} as it's thread static or literal`);
        }
        const handle2 = (
          // pointer-like values should be passed as-is, but boxed
          // value types (primitives included) must be unboxed first
          value instanceof Il2Cpp3.Object && this.type.class.isValueType ? value.unbox() : value instanceof NativeStruct ? value.handle : value instanceof NativePointer ? value : Il2Cpp3.write(Memory.alloc(this.type.class.valueTypeSize), value, this.type)
        );
        Il2Cpp3.exports.fieldSetStaticValue(this.handle, handle2);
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
      constructor(handle2) {
        this.handle = handle2;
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
          const classes = globalThis.Array.from(types, (_) => new Il2Cpp3.Class(Il2Cpp3.exports.classFromObject(_)));
          const Module = this.tryClass("<Module>");
          if (Module) {
            classes.unshift(Module);
          }
          return classes;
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
      constructor(handle2 = Il2Cpp3.exports.memorySnapshotCapture()) {
        super(handle2);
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
      const result2 = block(memorySnapshot2);
      memorySnapshot2.free();
      return result2;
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
      inflate(...classes) {
        if (!this.isGeneric || this.generics.length != classes.length) {
          for (const method of this.overloads()) {
            if (method.isGeneric && method.generics.length == classes.length) {
              return method.inflate(...classes);
            }
          }
          raise(`could not find inflatable signature of method ${this.name} with ${classes.length} generic parameter(s)`);
        }
        const types = classes.map((_) => _.type.object);
        const typeArray = Il2Cpp3.array(Il2Cpp3.corlib.class("System.Type"), types);
        const inflatedMethodObject = this.object.method("MakeGenericMethod", 1).invoke(typeArray);
        return new Il2Cpp3.Method(inflatedMethodObject.field("mhandle").value);
      }
      /** Invokes this method. */
      invoke(...parameters2) {
        if (!this.isStatic) {
          raise(`cannot invoke non-static method ${this.name} as it must be invoked throught a Il2Cpp.Object, not a Il2Cpp.Class`);
        }
        return this.invokeRaw(NULL, ...parameters2);
      }
      /** @internal */
      invokeRaw(instance, ...parameters2) {
        const allocatedParameters = parameters2.map(Il2Cpp3.toFridaValue);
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
              raise(`couldn't invoke method ${this.name} as it needs ${this.parameterCount} parameter(s), not ${parameters2.length}`);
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
        const method = this.tryOverload(...typeNamesOrClasses);
        return method ?? raise(`couldn't find overloaded method ${this.name}(${typeNamesOrClasses.map((_) => _ instanceof Il2Cpp3.Class ? _.type.name : _)})`);
      }
      /** @internal */
      *overloads() {
        for (const klass of this.class.hierarchy()) {
          for (const method of klass.methods) {
            if (this.name == method.name) {
              yield method;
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
        loop: for (const method of this.overloads()) {
          if (method.parameterCount != typeNamesOrClasses.length)
            continue;
          let score = 0;
          let i = 0;
          for (const parameter of method.parameters) {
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
            return method;
          } else if (candidate == void 0 || score > candidate[0]) {
            candidate = [score, method];
          } else if (score == candidate[0]) {
            let i2 = 0;
            for (const parameter of candidate[1].parameters) {
              if (parameter.type.class.isAssignableFrom(method.parameters[i2].type.class)) {
                candidate = [score, method];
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
                const handle2 = instance instanceof Il2Cpp3.ValueType ? target.class.isValueType ? instance.handle.sub(structMethodsRequireObjectInstances() ? Il2Cpp3.Object.headerSize : 0) : raise(`cannot invoke method ${target.class.type.name}::${target.name} against a value type, you must box it first`) : target.class.isValueType ? instance.handle.add(structMethodsRequireObjectInstances() ? 0 : Il2Cpp3.Object.headerSize) : instance.handle;
                return target.invokeRaw.bind(target, handle2);
              case "overloads":
                return function* () {
                  for (const method of target[property]()) {
                    if (!method.isStatic) {
                      yield method;
                    }
                  }
                };
              case "inflate":
              case "overload":
              case "tryOverload":
                const member = Reflect.get(target, property).bind(receiver);
                return function(...args) {
                  return member(...args)?.bind(instance);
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
          const parameters2 = this.parameters.map((_, i) => Il2Cpp3.fromFridaValue(args[i + startIndex], _.type));
          const result2 = block.call(thisObject, ...parameters2);
          return Il2Cpp3.toFridaValue(result2);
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
      const result2 = object.method("Equals", 1).overload(object.class).invokeRaw(object, 3735928559);
      return (structMethodsRequireObjectInstances = () => result2)();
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
      virtualMethod(method) {
        return new Il2Cpp3.Method(Il2Cpp3.exports.objectGetVirtualMethod(this, method)).bind(this);
      }
      /** Gets the non-static field with the given name of the current class hierarchy, if it exists. */
      tryField(name) {
        const field = this.class.tryField(name);
        if (field?.isStatic) {
          for (const klass of this.class.hierarchy({ includeCurrent: false })) {
            for (const field2 of klass.fields) {
              if (field2.name == name && !field2.isStatic) {
                return field2.bind(this);
              }
            }
          }
          return void 0;
        }
        return field?.bind(this);
      }
      /** Gets the non-static method with the given name (and optionally parameter count) of the current class hierarchy, if it exists. */
      tryMethod(name, parameterCount = -1) {
        const method = this.class.tryMethod(name, parameterCount);
        if (method?.isStatic) {
          for (const klass of this.class.hierarchy()) {
            for (const method2 of klass.methods) {
              if (method2.name == name && !method2.isStatic && (parameterCount < 0 || method2.parameterCount == parameterCount)) {
                return method2.bind(this);
              }
            }
          }
          return void 0;
        }
        return method?.bind(this);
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
        constructor(handle2) {
          this.handle = handle2;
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
      constructor(handle2, type) {
        super(handle2);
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
      constructor(handle2, type) {
        super(handle2);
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
      const handle2 = Memory.alloc(Process.pointerSize);
      switch (typeof value) {
        case "boolean":
          return new Il2Cpp3.Reference(handle2.writeS8(+value), Il2Cpp3.corlib.class("System.Boolean").type);
        case "number":
          switch (type?.enumValue) {
            case Il2Cpp3.Type.Enum.UBYTE:
              return new Il2Cpp3.Reference(handle2.writeU8(value), type);
            case Il2Cpp3.Type.Enum.BYTE:
              return new Il2Cpp3.Reference(handle2.writeS8(value), type);
            case Il2Cpp3.Type.Enum.CHAR:
            case Il2Cpp3.Type.Enum.USHORT:
              return new Il2Cpp3.Reference(handle2.writeU16(value), type);
            case Il2Cpp3.Type.Enum.SHORT:
              return new Il2Cpp3.Reference(handle2.writeS16(value), type);
            case Il2Cpp3.Type.Enum.UINT:
              return new Il2Cpp3.Reference(handle2.writeU32(value), type);
            case Il2Cpp3.Type.Enum.INT:
              return new Il2Cpp3.Reference(handle2.writeS32(value), type);
            case Il2Cpp3.Type.Enum.ULONG:
              return new Il2Cpp3.Reference(handle2.writeU64(value), type);
            case Il2Cpp3.Type.Enum.LONG:
              return new Il2Cpp3.Reference(handle2.writeS64(value), type);
            case Il2Cpp3.Type.Enum.FLOAT:
              return new Il2Cpp3.Reference(handle2.writeFloat(value), type);
            case Il2Cpp3.Type.Enum.DOUBLE:
              return new Il2Cpp3.Reference(handle2.writeDouble(value), type);
          }
        case "object":
          if (value instanceof Il2Cpp3.ValueType || value instanceof Il2Cpp3.Pointer) {
            return new Il2Cpp3.Reference(value.handle, value.type);
          } else if (value instanceof Il2Cpp3.Object) {
            return new Il2Cpp3.Reference(handle2.writePointer(value), value.class.type);
          } else if (value instanceof Il2Cpp3.String || value instanceof Il2Cpp3.Array) {
            return new Il2Cpp3.Reference(handle2.writePointer(value), value.object.class.type);
          } else if (value instanceof NativePointer) {
            switch (type?.enumValue) {
              case Il2Cpp3.Type.Enum.NUINT:
              case Il2Cpp3.Type.Enum.NINT:
                return new Il2Cpp3.Reference(handle2.writePointer(value), type);
            }
          } else if (value instanceof Int64) {
            return new Il2Cpp3.Reference(handle2.writeS64(value), Il2Cpp3.corlib.class("System.Int64").type);
          } else if (value instanceof UInt64) {
            return new Il2Cpp3.Reference(handle2.writeU64(value), Il2Cpp3.corlib.class("System.UInt64").type);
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
        return new Promise((resolve) => {
          const delegate = Il2Cpp3.delegate(Il2Cpp3.corlib.class("System.Threading.SendOrPostCallback"), () => {
            const result2 = block();
            setImmediate(() => resolve(result2));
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
                const handle2 = matches[0].address.sub(matches[0].size * threads.length).readPointer();
                if (handle2.isNull() || !handle2.readPointer().equals(currentThreadHandle.readPointer())) {
                  break;
                }
                threads.unshift(new Il2Cpp3.Thread(handle2));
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
        const handle2 = Il2Cpp3.exports.typeGetName(this);
        try {
          return handle2.readUtf8String();
        } finally {
          Il2Cpp3.free(handle2);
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
      constructor(handle2, type) {
        super(handle2);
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
        const field = this.type.class.tryField(name);
        if (field?.isStatic) {
          for (const klass of this.type.class.hierarchy()) {
            for (const field2 of klass.fields) {
              if (field2.name == name && !field2.isStatic) {
                return field2.bind(this);
              }
            }
          }
          return void 0;
        }
        return field?.bind(this);
      }
      /** Gets the non-static method with the given name (and optionally parameter count) of the current class hierarchy, if it exists. */
      tryMethod(name, parameterCount = -1) {
        const method = this.type.class.tryMethod(name, parameterCount);
        if (method?.isStatic) {
          for (const klass of this.type.class.hierarchy()) {
            for (const method2 of klass.methods) {
              if (method2.name == name && !method2.isStatic && (parameterCount < 0 || method2.parameterCount == parameterCount)) {
                return method2.bind(this);
              }
            }
          }
          return void 0;
        }
        return method?.bind(this);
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
  function utf8Length(text) {
    let bytes = 0;
    for (let i = 0; i < text.length; i++) {
      const code = text.charCodeAt(i);
      if (code < 128)
        bytes += 1;
      else if (code < 2048)
        bytes += 2;
      else if (code >= 55296 && code < 56320 && i + 1 < text.length && (text.charCodeAt(i + 1) & 64512) === 56320) {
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
      const text = error instanceof Error ? `${error.name}: ${error.message}` : `Error: ${String(error)}`;
      return text.replace(/[\r\n]+/g, " ");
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
    let text = "";
    for (let i = 0; i < bytes.length && bytes[i] !== 0; i++)
      text += String.fromCharCode(bytes[i]);
    return text;
  }
  function errnoOf(result2) {
    return result2.errno;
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
          const result2 = lib.mkdir(Memory.allocUtf8String(prefix), 511);
          ok2 = result2.value === 0 || errnoOf(result2) === EEXIST;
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
        write(text) {
          if (lib.fputs(Memory.allocUtf8String(text), fp) < 0)
            throw new Error(`fputs failed: ${path}`);
          written += utf8Length(text);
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
        const result2 = lib.unlink(Memory.allocUtf8String(path));
        return result2.value === 0 || errnoOf(result2) === ENOENT;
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
    const packageName = given.packageName ?? readPackage;
    const cap = CAPS[source] ?? DEFAULT_CAP;
    let buffer = [];
    let bufferedBytes = 0;
    let started = false;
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
    function render2(level, tag2, text, time, offset, pid, thread, user) {
      const prefix = `${stamp(time, offset)} ${pid} ${thread} ${level} ${tag2}: `;
      let lines = text.split(/\r\n|\n|\r/);
      if (lines.length > MAX_RECORD_LINES) {
        const extra = lines.length - MAX_RECORD_LINES;
        lines = lines.slice(0, MAX_RECORD_LINES);
        lines.push(`\u2026[+${extra} lines]`);
      }
      let bytes = 0;
      const out = lines.map((line) => {
        const cut = line.length > MAX_LINE_CHARS ? `${line.slice(0, MAX_LINE_CHARS)} \u2026[+${line.length - MAX_LINE_CHARS} chars]` : line;
        const full = prefix + cut;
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
      const text = `(previous line repeated ${repeats} more times, last at ${stamp(lastTime, lastOffset)})`;
      push(render2(keyLevel, `OBC-${source}`, text, lastTime, lastOffset, lastPid, lastTid, true));
      repeats = 0;
    }
    function closeTarget() {
      if (target !== null)
        target.handle.close();
      target = null;
    }
    function fail(error, count) {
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
        pkg = normalizePackage(packageName());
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
        const startEntry = startPending ? render2("I", "OBC-Log", `start source=${source} pid=${pid} dir=${t.dir}`, time, offset, pid, thread, false) : null;
        if (startEntry !== null)
          entries.push(startEntry);
        const carried = dropped;
        const droppedEntry = carried > 0 ? render2("W", "OBC-Log", `dropped ${carried} records (${reason ?? "queue full"})`, time, offset, pid, thread, false) : null;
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
            const lineBytes = utf8Length(line) + 1;
            if (chunk.length > 0 && chunkBytes + lineBytes > CHUNK_BYTES)
              emit();
            chunk.push(line);
            chunkBytes += lineBytes;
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
        fail(error, batch.length - written);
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
      started = true;
      try {
        timer(() => flushNow(), FLUSH_MS);
      } catch {
      }
      try {
        bindUnload(() => flushNow());
      } catch {
      }
    }
    function add(level, text) {
      try {
        if (!started)
          begin();
        const letter = level === "W" || level === "E" ? level : "I";
        let body;
        try {
          body = String(text);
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
          if (push(render2(letter, `OBC-${source}`, body, time, offset, pid, thread, true))) {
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

  // src/resident/log.ts
  var TAG = "OBC-resident";
  var ANDROID_LOG_INFO = 4;
  var fileLog = createFileLog("resident");
  var write = null;
  var tag = null;
  try {
    const address = Process.getModuleByName("liblog.so").getExportByName("__android_log_write");
    write = new NativeFunction(address, "int", ["int", "pointer", "pointer"]);
    tag = Memory.allocUtf8String(TAG);
  } catch (error) {
    write = null;
    console.log(`[resident] no logcat sink: ${error}`);
  }
  function log(message) {
    try {
      console.log(`[resident] ${message}`);
      if (write !== null && tag !== null)
        write(ANDROID_LOG_INFO, tag, Memory.allocUtf8String(message));
    } catch (error) {
    }
    fileLog.add("I", message);
  }

  // src/resident/java-hooks.ts
  var parameters = {};
  function localServer() {
    return parameters.no_proxy ? void 0 : parameters.proxy_url?.replace(/\/+$/, "");
  }
  function proxyUrl(url) {
    if (!parameters.proxy_url || parameters.no_proxy || !url.startsWith("https://") && !url.startsWith("http://")) {
      return url;
    }
    const path = url.indexOf("/", url.indexOf("://") + 3);
    return path === -1 ? parameters.proxy_url : parameters.proxy_url + url.substring(path);
  }
  function needsHttpsTlsBypass() {
    return !parameters.no_proxy && Boolean(parameters.proxy_url && /^https:\/\//i.test(parameters.proxy_url));
  }
  var classInitThread = null;
  var classInitSkipLogged = false;
  function limitClassInitProbe(java) {
    const env = java.vm.getEnv();
    const proto = Object.getPrototypeOf(env);
    const getFieldId = proto.getFieldId;
    proto.getFieldId = function(klass, name, signature) {
      if (name === "x" && signature === "Z" && Process.getCurrentThreadId() !== classInitThread) {
        if (!classInitSkipLogged) {
          classInitSkipLogged = true;
          log(`Java class init probe skipped on thread ${Process.getCurrentThreadId()}`);
        }
        return NULL;
      }
      return getFieldId.call(this, klass, name, signature);
    };
  }
  function installJavaHooks() {
    const java = obcJavaBridge;
    try {
      limitClassInitProbe(java);
    } catch (error) {
      log(`Java class init guard skipped: ${error}`);
    }
    classInitThread = Process.getCurrentThreadId();
    const hooks = [
      () => {
        java.use("com.hypergryph.eventlog.utils.Utils")._GetOAID.implementation = () => {
        };
      },
      () => {
        java.use("com.hypergryph.gamebi.Utils")._GetOAID.implementation = () => {
        };
      },
      () => {
        java.use("com.reyun.tracking.sdk.Tracking").activation.implementation = () => {
        };
      },
      () => {
        java.use("com.hypergryph.platform.hgsdk.common.utils.Util").check.implementation = () => true;
      },
      () => {
        java.use("com.hypergryph.gameupdate.utils.OkHttpUtils$TrustAllCerts").checkServerTrusted.implementation = () => {
        };
      },
      () => {
        java.use("com.hypergryph.platform.hgsdk.http.NetworkService$TrustAllCerts").checkServerTrusted.implementation = () => {
        };
      },
      () => {
        const get = java.use("okhttp3.HttpUrl").get.overload("java.lang.String");
        get.implementation = function(url) {
          return get.call(this, proxyUrl(url));
        };
      },
      () => {
        java.use("com.hg.sdk.MTPProxyApplication").onProxyCreate.implementation = () => {
        };
      },
      () => {
        java.use("com.hg.sdk.MTPDetection").onUserLogin.implementation = () => {
        };
      },
      () => {
        java.use("libcore.net.NetworkSecurityPolicy").setInstance.implementation = () => {
        };
      },
      () => {
        java.use("android.security.net.config.ConfigNetworkSecurityPolicy").isCleartextTrafficPermitted.overload().implementation = () => true;
      },
      () => {
        java.use("android.security.net.config.ConfigNetworkSecurityPolicy").isCleartextTrafficPermitted.overload("java.lang.String").implementation = () => true;
      }
    ];
    if (needsHttpsTlsBypass()) {
      hooks.push(() => {
        const ArrayList = java.use("java.util.ArrayList");
        const Arrays = java.use("java.util.Arrays");
        const certExceptionClass = java.use("java.security.cert.CertificateException").class;
        java.use("java.util.List");
        java.use("java.util.Collection");
        java.use("java.security.cert.X509Certificate");
        const asList = Arrays.asList.overload("[Ljava.lang.Object;");
        const newList = ArrayList.$new.overload("java.util.Collection");
        const checkTrusted = java.use("com.android.org.conscrypt.TrustManagerImpl").checkTrusted.overload("[Ljava.security.cert.X509Certificate;", "[B", "[B", "java.lang.String", "java.lang.String", "boolean");
        checkTrusted.implementation = function(chain, ocspData, tlsSctData, authType, host, clientAuth) {
          try {
            return checkTrusted.call(this, chain, ocspData, tlsSctData, authType, host, clientAuth);
          } catch (error) {
            const handle2 = error?.$h;
            const env = java.vm.getEnv();
            if (handle2 && !handle2.isNull() && env.isInstanceOf(handle2, certExceptionClass.$h) && chain && chain.length > 0) {
              return newList.call(ArrayList, asList.call(Arrays, chain));
            }
            throw error;
          }
        };
      });
    } else {
      log(`TrustManagerImpl.checkTrusted hook skipped (${parameters.no_proxy ? "no_proxy" : "non-https proxy_url"})`);
    }
    let installed = 0;
    let skipped = 0;
    for (const install4 of hooks) {
      try {
        install4();
        installed++;
      } catch (error) {
        skipped++;
        log(`Java hook skipped: ${error}`);
      }
    }
    classInitThread = null;
    log(`Java hooks: ${installed} installed, ${skipped} skipped`);
  }
  rpc.exports = {
    init(_stage, config) {
      try {
        parameters = config;
        const java = obcJavaBridge;
        java.performNow(() => {
          try {
            java.deoptimizeEverything();
          } catch (error) {
            log(`Java deoptimization skipped: ${error}`);
          }
        });
        java.perform(installJavaHooks);
      } catch (error) {
        log(`init failed: ${error}`);
      }
    }
  };

  // src/resident/enemy_numbers.ts
  var ratings = [
    ["_hp", "maxHp"],
    ["_attack", "atk"],
    ["_defence", "def"],
    ["_magDef", "magicResistance"],
    ["_moveSpeed", "moveSpeed"],
    ["_atkSpeed", "baseAttackTime"],
    ["_enemyDamageRes", "epDamageResistance"],
    ["_enemyRes", "epResistance"]
  ];
  function applyRaid(runes, id, values) {
    if (!runes)
      return null;
    const out = values.slice();
    const keys = ["max_hp", "atk", "def", "magic_resistance", "move_speed", "", "", "", "attack_speed"];
    const used = /* @__PURE__ */ new Map();
    for (const { key, board } of runes) {
      if (/^(char_|cbuff_|gbuff_|global_|level_(hidden_group_|predefines_)|enemy_(attackradius_|weight_|skill_(cd_|radius_|init_cd_|sp_))|ebuff_(attack_radius|weight|skill_cd|skill_radius))/.test(key))
        continue;
      if (/^(env_system_new|map_tile_blackb_)/.test(key) && ![...board.keys()].some((k) => /(^|\.)(atk|def|max_hp|magic_resistance|move_speed|attack_speed|base_attack_time|ep_resistance|ep_damage_resistance|speed_scale)$/.test(k)))
        continue;
      if (key === "level_enemy_replace")
        return null;
      const targets = String(board.get("enemy") ?? "").split("|");
      if (board.has("enemy") && !targets.every((t) => /^enemy_\w+$/.test(t)))
        return null;
      if (board.has("enemy") && !targets.includes(id))
        continue;
      const excluded = String(board.get("enemy_exclude") ?? "").split("|");
      if (board.has("enemy_exclude") && !excluded.every((t) => /^enemy_\w+$/.test(t)))
        return null;
      if (excluded.includes(id))
        continue;
      if (key !== "enemy_attribute_mul" && key !== "enemy_attribute_add")
        return null;
      for (const [stat, value] of board) {
        if (["enemy", "enemy_exclude", "mass_level"].includes(stat))
          continue;
        const i = keys.indexOf(stat);
        if (!stat || i < 0 || typeof value !== "number" || !Number.isFinite(value) || used.has(i) && used.get(i) !== key || i === 8 && value < 0)
          return null;
        used.set(i, key);
        const v = Math.fround(key.endsWith("_mul") ? out[i] * value : out[i] + value);
        out[i] = i >= 3 ? v : v % 2 === 0.5 ? Math.floor(v) : Math.round(v);
      }
    }
    return out.some((v, i) => Number.isFinite(v) && v !== values[i]) ? out : void 0;
  }
  var formulas = /* @__PURE__ */ new Map();
  for (const [attr, op, prefixes] of [
    ["atk", "scale", "RayTile RayTileM2"],
    ["def", "scale", "RayTile RayTileM2"],
    ["magic_resistance", "scale", "RayTile RayTileM2"],
    ["def", "add", "reduce_def MarkStunAttack_S1 MarkStunAttack_S2"],
    ["def", "percent", "trap_debuff"],
    ["atk", "add", "AttriUp SameTargetAtkUp gems growth.enemy_xdseal_t[stack]"],
    ["atk", "percent", "Advance AfterReborn Animal Atkup Attack AttackUp Aura Debuff Doom Duel_S1 Eat Killed"],
    ["atk", "percent", "LevelUp M2 M2BuffAura M2LimitCrazyBonus Overload P2Buff P3_Passive Passive2 PassiveM2"],
    ["atk", "percent", "PowerHit Rage S2Passive Steal Swim Sword Talent1 atkUp atkup aura"],
    ["atk", "percent", "aura.enemy_dsuply_2_t[attr_buff] aura.enemy_dsuply_t[attr_buff] basic config get_frgzac"],
    ["atk", "percent", "liberty p1_growth reborn strength t trap_debuff triggerrage"],
    ["atk", "scale", "AtkDesWeaken CheckStun SandStorm"],
    ["attack_speed", "add", "AcidRain AfterReborn ArcticBlast AttackSpeedUp AttackUp AuraAttributeUp Berserk Blink"],
    ["attack_speed", "add", "BlockCtrl BlockedBoom BloodFog Bound ChainBuff Charge DeadBoom Die Guide M0CrazyBonus"],
    ["attack_speed", "add", "M0Shield M2GainAttribute Mode_A Passive Rage Reborn Roar S2Passive SelfBuff Sneak"],
    ["attack_speed", "add", "Summon Turret Victory absorb_fireseed atkspeedup atkup attackSpeed buff confinement"],
    ["attack_speed", "add", "courage enhance low_hp multiAttack over_energy reborn refracting selfbuff shield"],
    ["attack_speed", "add", "strength traitAbility triggerrage"],
    ["attack_speed", "percent", "AttackSelf EnrichEnemys Talent1 atkSpeedDown buffEnemy"],
    ["attack_speed", "scale", "PetrifiedRay"],
    ["def", "add", "AgpackCarry Armor AtkUp Attack Berserk CrossAttack Def DefReduce PassiveP2 PowerAttack Reborn"],
    ["def", "add", "Stronger Victory Weak auraDefup confinement defup enhance growth.enemy_xdseal_t[stack] reborn"],
    ["def", "add", "strength takeDamage"],
    ["def", "percent", "AttriUp AttributeUP Awake Buff ChargeRift DefDesc Devour Eat HitDown PassiveM2 PassiveM4"],
    ["def", "percent", "Shiled advance config halfhp haveEquip p1_growth"],
    ["def", "scale", "BringDown debuff over_energy"],
    ["magic_resistance", "add", "AuraAttributeUp HitDown MagicResistance MagicResitance PassiveM2 PassiveP2 Shiled"],
    ["magic_resistance", "add", "Victory Weak advance buff config enhance growth.enemy_xdseal_t[stack] liberty"],
    ["magic_resistance", "add", "over_energy reborn takeDamage"],
    ["magic_resistance", "percent", "AttriUp halfhp rage"],
    ["magic_resistance", "scale", "BringDown"],
    ["max_hp", "percent", "Aura Devour HPAura HpAura reborn shield"],
    ["move_speed", "add", "ModeCtrl MoveCheck score"],
    ["move_speed", "percent", "AirSupSpeedUp DemonBuff NightBuff P1AuraBuff Rush Stronger WarningTalent WindMove"],
    ["move_speed", "percent", "courage speedUp"],
    ["move_speed", "scale", "Animal Die IntoFire Overload StartRun movespeedup speed speedup"]
  ]) {
    for (const prefix of prefixes.split(" "))
      formulas.set(prefix + "." + attr, op);
  }
  function modifier(group, attr, value, duration, grenade) {
    if (!value || !Number.isFinite(value))
      return null;
    const key = group + "." + attr;
    switch (key) {
      case "MoveSpeedUp.move_speed":
        return duration === grenade ? null : duration ? "scale" : "percent";
      case "DefDown.def":
        return value < 0 ? "add" : value < 1 ? "scale" : null;
      case "shield.def":
      case "shield.magic_resistance":
      case "buff.def":
      case "AtkUp.atk":
      case "Reborn.atk":
      case "enhance.atk":
        return value >= 30 ? "add" : value > 0 && value <= 3 ? "percent" : null;
      default:
        return formulas.get(key) ?? null;
    }
  }
  var attributes = [
    ["atk", "\u653B\u51FB\u529B", /攻击力/],
    ["def", "\u9632\u5FA1\u529B", /防御力?/],
    ["magic_resistance", "\u6CD5\u672F\u6297\u6027", /法术抗性|法抗/],
    ["move_speed", "\u79FB\u52A8\u901F\u5EA6", /移动速度|移速/],
    ["attack_speed", "\u653B\u51FB\u901F\u5EA6", /攻击速度|攻速/],
    ["max_hp", "\u751F\u547D\u4E0A\u9650", /最大生命|生命值?上限/]
  ];
  function abilityNotes(lines, board, skills, move) {
    const notes = /* @__PURE__ */ new Map();
    const groups = /* @__PURE__ */ new Map();
    for (const [key, value] of board) {
      const dot = key.lastIndexOf(".");
      if (dot < 1)
        continue;
      const prefix = key.slice(0, dot);
      if (!groups.has(prefix))
        groups.set(prefix, /* @__PURE__ */ new Map());
      groups.get(prefix).set(key.slice(dot + 1), value);
    }
    const sources = [...Array.from(groups, ([key, board2]) => ({ key, board: board2 })), ...skills];
    const pretty = (n) => Number(n.toFixed(4));
    const clauses = lines.map((line) => line.split(/[，。；但]/));
    for (const [index, line] of lines.entries()) {
      if (lines.indexOf(line) !== index || lines.lastIndexOf(line) !== index)
        continue;
      const parts = [];
      const matched = /* @__PURE__ */ new Set();
      for (const clause of clauses[index]) {
        const sign = /提升|提高|增加|上升|加快|加速|强化|增强|升高|变快/.test(clause);
        if (sign === /降低|减少|下降|减慢|减速|削弱|变慢/.test(clause))
          continue;
        const named = attributes.filter(([, , pattern]) => pattern.test(clause)).sort((a, b) => clause.search(a[2]) - clause.search(b[2]));
        const joint = sources.filter((s) => named.every(([attr]) => s.board.has(attr)));
        for (const [attr, title, pattern] of named) {
          if (clauses[index].some((other) => other !== clause && pattern.test(other)))
            continue;
          const candidates = named.length > 1 && joint.length === 1 ? joint : sources.filter((s) => s.board.has(attr));
          const hits = [];
          for (const source of candidates) {
            const v = pretty(Number(source.board.get(attr)));
            const op = modifier(source.key, attr, v, source.board.has("speed_up_duration"), board.has("Combat.attack@atk_scale"));
            if (!op) {
              hits.length = 0;
              break;
            }
            const scale = op === "scale" && v > 0;
            const delta = scale ? v - 1 : v;
            if (!delta || delta > 0 !== sign)
              continue;
            const number = op === "add" && attr === "move_speed" ? (v > 0 ? "+" : "") + pretty(v * move) + "\u683C/\u79D2" : scale ? "\xD7" + v : (v > 0 ? "+" : "") + (op === "add" ? v : pretty(v * 100) + "%");
            hits.push({ source, number });
          }
          if (hits.length !== 1 || lines.some((other) => other !== line && pattern.test(other) && (sign ? /提升|提高|增加|加快/ : /减少|降低|下降/).test(other)))
            continue;
          parts.push(title + " " + hits[0].number);
          matched.add(hits[0].source.board);
        }
      }
      if (matched.size === 1) {
        const [data] = matched;
        const duration = Number(data.get("duration"));
        const stacks = Number(data.get("max_stack_cnt"));
        if (/一段时间|一定时间/.test(line) && duration > 0)
          parts.push(`\u6301\u7EED ${pretty(duration)}\u79D2`);
        if (/层|叠加|逐渐|有上限/.test(line) && stacks > 0)
          parts.push(`\u6700\u591A ${stacks} \u5C42`);
      }
      if (line.includes("\u6298\u5C04") && board.has("refracting.magic_resistance")) {
        parts.push(`\u6CD5\u672F\u6297\u6027 +${board.get("refracting.magic_resistance")}`);
      }
      if (/闪避/.test(line) && !/[%％]/.test(line) && lines.filter((s) => /闪避/.test(s)).length === 1 && board.has("Evade.prob")) {
        parts.push(`\u95EA\u907F\u6982\u7387 ${pretty(Number(board.get("Evade.prob")) * 100)}%`);
      }
      if (parts.length)
        notes.set(line, [...new Set(parts)].join("\uFF0C"));
    }
    return notes;
  }
  function install() {
    const image = Il2Cpp.domain.assembly("Assembly-CSharp").image;
    const book = (suffix) => image.class("Torappu.UI.EnemyHandBook.EnemyHandBook" + suffix);
    const model = book("EverViewModel");
    const detail = book("DetailView");
    const scroll = book("ScrollView");
    const attrs = image.class("Torappu.EnemyDatabase").nested("AttributesData");
    const text = Il2Cpp.domain.assembly("UnityEngine.UI").image.class("UnityEngine.UI.Text");
    function method(cls, name, result2, ...params) {
      const m = cls.method(name, params.length);
      if (m.isStatic || m.returnType.class.name !== result2 || m.virtualAddress.isNull() || m.parameters.some(({ type }, i) => type.class.name + (type.isByReference ? "&" : "") !== params[i])) {
        throw new Error(`unexpected signature ${m}`);
      }
      return m;
    }
    const compute = method(image.class("Torappu.EnemyDB"), "_ComputeEnemyHBData", "InternalEnemyHBData", "EnemyData", "EnemyData", "Boolean&");
    const ability = image.class("Torappu.EnemyHandBookData").nested("Abilty");
    const description = method(image.class("Torappu.UI.EnemyHandBook.EnemyHandbookDetailDescItem"), "Render", "Void", ability.name);
    ability.field("text");
    ability.field("textFormat");
    for (const [, key] of ratings)
      compute.returnType.class.field(key);
    const row = method(book("ItemView"), "Render", "Void", "Int32", model.name, "Boolean");
    const changed = method(scroll, "OnValueChanged", "Void", "EnemyHandBookShowProperty");
    const selected = method(book("ShowViewModel"), "TryGetSelectEnemy", "Boolean", model.name + "&");
    const init = method(detail, "Init", "Void", model.name);
    const enter = method(book("State"), "OnEnter", "Void");
    const source = compute.parameters[1].type.class.field("attributes");
    if (!source.type.class.handle.equals(attrs.handle))
      throw new Error(`unexpected ${source}`);
    for (const field of ["unlockType", "isInStage", "invisible"])
      model.field(field);
    model.field("enemyData");
    scroll.field("_detailView");
    scroll.field("_emptyView");
    for (const [field] of ratings)
      detail.field(field);
    method(text, "set_text", "Void", "String");
    method(text, "get_fontSize", "Int32");
    method(text, "set_resizeTextForBestFit", "Void", "Boolean");
    method(text, "get_preferredWidth", "Single");
    method(text, "set_fontSize", "Void", "Int32");
    method(text, "set_alignment", "Void", "TextAnchor");
    method(text, "set_supportRichText", "Void", "Boolean");
    const rect = Il2Cpp.domain.assembly("UnityEngine.CoreModule").image.class("UnityEngine.RectTransform");
    method(rect, "get_offsetMin", "Vector2");
    method(rect, "get_offsetMax", "Vector2");
    method(rect, "set_offsetMin", "Void", "Vector2");
    const ctor = method(model, ".ctor", "Void", "EnemyHandBookData", "Boolean");
    const stageCtor = method(model, ".ctor", "Void", "EnemyDataDbReference", "EnemyHandBookData", "Boolean");
    const load = image.class("Torappu.Battle.LevelUtils").method("LoadLevel", 1);
    if (!load.isStatic || load.parameters[0].type.class.name !== "String" || load.returnType.class.name !== "LevelData" || load.virtualAddress.isNull())
      throw new Error(`unexpected ${load}`);
    load.returnType.class.field("enemyDbRefs");
    const pages = [
      method(book("StateBean"), "LoadDataFromStageId", "Void", "String"),
      method(image.class("Torappu.UI.ActivityStage.TemplateActivitySpecialZoneState"), "_OnJumpToEnemyHandbook", "Void", "IStateBean"),
      method(image.class("Torappu.Activity.Act24side.Act24sideQuestState"), "_OnJumpToEnemyHandbook", "Void", "IStateBean"),
      method(image.class("Torappu.Activity.Act1Lock.UI.Act1LockMapState"), "_OnJumpToEnemyHandBook", "Void", "IStateBean"),
      method(image.class("Torappu.Activity.Act5D1.Act5D1RuneStageState"), "OnClickToEnemyHandBook", "Void")
    ];
    const previews = [
      method(image.class("Torappu.UI.Stage.StagePreviewState"), "_OnJumpToEnemyHandBook", "Void", "IStateBean"),
      method(image.class("Torappu.UI.ActivityStage.TemplateActivityMapPreviewView"), "OnOpenEnemyClick", "Void")
    ];
    for (const page of previews)
      method(page.class, "_GetCurrentSelectedStageViewModel", "StageViewModel");
    const four = image.class("Torappu.LevelData").nested("Difficulty").field("FOUR_STAR").value.field("value__").value;
    const enumValue = (obj, name) => obj.field(name).value.field("value__").value;
    const pagesByThread = /* @__PURE__ */ new Map();
    const handbook = image.class("Torappu.StageDataUtil").method("LoadEnemyHandbook", 2);
    const byId = image.class("Torappu.Battle.BattleDataConverter").method("LoadEnemyList", 1);
    for (const loader of [handbook, byId]) {
      if (!loader.isStatic || loader.parameters[0].type.class.name !== "String" || loader.virtualAddress.isNull()) {
        throw new Error(`unexpected stage id in ${loader}`);
      }
    }
    function readRunes(level) {
      const rules = [];
      const list = level.field("runes").value;
      if (list.isNull())
        return null;
      for (const rune of list) {
        if ((enumValue(rune, "difficultyMask") & four) !== four)
          continue;
        const rawKey = rune.field("key").value.content;
        const key = rawKey === "ebuff_attribute" ? "enemy_attribute_mul" : rawKey;
        if (key?.startsWith("enemy_attribute_") && (enumValue(rune, "professionMask") !== 1023 || enumValue(rune, "buildableMask") !== 3))
          return null;
        if (!key)
          return null;
        rules.unshift({ key, board: readBoard(rune.field("blackboard").value.handle, true) });
      }
      return rules;
    }
    const input = compute.parameters[1].type.class;
    input.field("talentBlackboard");
    input.field("skills");
    const speed = attrs.field("attackSpeed").offset;
    const raw = attrs.field("attackSpeed").type.class;
    const status = raw.field("m_defined");
    const value = raw.field("m_value");
    if (!raw.isValueType || status.type.class.name !== "Boolean" || status.offset !== Il2Cpp.Object.headerSize || value.offset !== status.offset + 4 || value.type.class.name !== "Single") {
      throw new Error(`unexpected speed layout ${raw}`);
    }
    const common = Il2Cpp.domain.assembly("Torappu.Common").image;
    const defaults = common.class("Torappu.SharedConsts");
    const defaultSpeed = defaults.field("DEFAULT_ATTACK_SPEED").value;
    const boardClass = image.class("Torappu.Blackboard");
    const count = boardClass.field("_size").offset;
    const items = boardClass.field("_items").offset;
    const pair = boardClass.nested("DataPair");
    const width = pair.valueTypeSize;
    const header = Il2Cpp.Array.headerSize;
    const keyOffset = pair.field("key").offset - Il2Cpp.Object.headerSize;
    const numberOffset = pair.field("value").offset - Il2Cpp.Object.headerSize;
    const stringOffset = pair.field("valueStr").offset - Il2Cpp.Object.headerSize;
    if (!pair.isValueType || keyOffset < 0 || numberOffset < 0 || stringOffset < 0 || stringOffset >= width) {
      throw new Error(`unexpected pair layout ${pair}`);
    }
    function readBoard(board, rune = false) {
      const result2 = /* @__PURE__ */ new Map();
      if (board.isNull())
        return result2;
      const size = board.add(count).readS32();
      const data = board.add(items).readPointer().add(header);
      for (let i = 0; i < size; i++) {
        const entry = data.add(i * width);
        const key = new Il2Cpp.String(entry.add(keyOffset).readPointer()).content;
        if (!key)
          continue;
        const str = entry.add(stringOffset).readPointer();
        if (str.isNull())
          result2.set(rune ? key.toLowerCase() : key, entry.add(numberOffset).readFloat());
        else if (rune)
          result2.set(key.toLowerCase(), new Il2Cpp.String(str).content ?? "");
      }
      return result2;
    }
    const lookupEnemy = method(image.class("Torappu.EnemyDB"), "TryGet", "Boolean", "EnemyDataDbReference", "EnemyData&");
    const fullType = lookupEnemy.parameters[1].type.class;
    fullType.field("skills");
    fullType.field("talentBlackboard");
    const constructing = /* @__PURE__ */ new Map();
    function abilities(record) {
      const board = readBoard(record.field("talentBlackboard").value.handle);
      const skills = [];
      const list = record.field("skills").value;
      if (!list.isNull())
        for (const skill of list) {
          if (skill.isNull())
            continue;
          const key = skill.field("prefabKey").value.content;
          if (key)
            skills.push({ key, board: readBoard(skill.field("blackboard").value.handle) });
        }
      return { board, skills };
    }
    function snapshot(db, record, ref) {
      const data = record.add(source.offset).readPointer();
      const field = data.add(speed);
      const attackSpeed = data.isNull() ? NaN : field.readU8() ? field.add(4).readFloat() : defaultSpeed;
      const runes = pagesByThread.get(Process.getCurrentThreadId())?.runes;
      const stage = ref ? { db: db.ref(false), ref: ref.ref(false) } : null;
      return { attackSpeed, runes, stage, details: stage ? null : abilities(new Il2Cpp.Object(record)) };
    }
    function release(entry) {
      entry.stage?.db.free();
      entry.stage?.ref.free();
      entry.stage = null;
    }
    function resolve(entry) {
      if (entry.stage) {
        const { db, ref } = entry.stage;
        try {
          const output = new Il2Cpp.Reference(Memory.alloc(Process.pointerSize), fullType.type);
          if (db.target.method("TryGet", 2).invoke(ref.target, output) && !output.value.isNull()) {
            entry.details = abilities(output.value);
          }
        } finally {
          release(entry);
        }
      }
      return entry.details;
    }
    const move = defaults.field("DEFAULT_MOVE_MULTIPLIER").value;
    const formula = image.class("Torappu.Battle.BattleFormula").initialize();
    const constant = (key) => formula.field(key).value.method("AsFloat", 0).invoke();
    const min = constant("MIN_ATTACK_SPEED");
    const max = constant("MAX_ATTACK_SPEED");
    const divider = constant("ATTACK_SPEED_DIVIDER");
    if (!(move > 0 && min > 0 && max >= min && divider > 0))
      throw new Error("invalid speed constants");
    function format(attr, value2, speed2) {
      if (!Number.isFinite(value2))
        return null;
      if (attr === "moveSpeed")
        return Number((value2 * move).toFixed(4)) + "\u683C/\u79D2";
      if (attr !== "baseAttackTime")
        return String(Number(value2.toFixed(4)));
      if (!(value2 > 0 && Number.isFinite(speed2)))
        return null;
      const rate = Math.max(min, Math.min(speed2, max)) / divider / value2;
      return Number(rate.toFixed(2)) + "\u6B21/\u79D2";
    }
    function previewOnly(vm) {
      return !vm.isNull() && vm.field("isInStage").value && !vm.field("unlockType").value;
    }
    let pending = /* @__PURE__ */ new Map();
    let active = pending;
    function lookup(vm) {
      const key = vm.field("enemyData").value.handle.toString();
      return pending.get(key) ?? active.get(key);
    }
    function notesFor(vm) {
      const entry = lookup(vm);
      if (!entry || vm.field("invisible").value)
        return null;
      const list = vm.field("data").value.field("abilityList").value;
      if (list.isNull())
        return null;
      const rows = list.field("_items").value;
      const lines = Array.from({ length: list.field("_size").value }, (_, i) => rows.get(i).field("text").value.content ?? "");
      const data = resolve(entry);
      return data ? abilityNotes(lines, data.board, data.skills, move) : null;
    }
    function draw(target, field, label) {
      const rect2 = target.method("get_rectTransform", 0).invoke();
      const parent = rect2.method("get_parent", 0).invoke();
      const sibling = parent.method("Find", 1).invoke(Il2Cpp.string("const_text"));
      const caption = sibling.isNull() ? null : sibling.method("GetComponent", 1).overload("System.String").invoke(Il2Cpp.string("Text"));
      const units = label.match(/(格|次)\/秒$/);
      let left = 24;
      if (caption && !caption.isNull()) {
        if (units)
          caption.method("set_text", 1).invoke(Il2Cpp.string(field === "_moveSpeed" ? "\u79FB\u901F" : "\u653B\u901F"));
        if (field === "_hp")
          caption.method("set_fontSize", 1).invoke(label.length >= 5 ? 16 : 20);
        left = caption.method("get_preferredWidth", 0).invoke() - 60.6 + 4;
      }
      const lower = rect2.method("get_offsetMin", 0).invoke();
      const right = rect2.method("get_offsetMax", 0).invoke().field("x").value;
      lower.field("x").value = left;
      rect2.method("set_offsetMin", 1).invoke(lower);
      target.method("set_alignment", 1).invoke(8);
      target.method("set_resizeTextForBestFit", 1).invoke(false);
      target.method("set_supportRichText", 1).invoke(true);
      let size = 30;
      for (; ; ) {
        target.method("set_fontSize", 1).invoke(size);
        const value2 = units ? label.slice(0, units.index) + `<size=${Math.round(size * 0.6)}>${units[0]}</size>` : label;
        target.method("set_text", 1).invoke(Il2Cpp.string(value2));
        const width2 = target.method("get_preferredWidth", 0).invoke();
        if (width2 <= right - left || size <= 10)
          break;
        size = Math.max(10, Math.floor(size * (right - left) / width2));
      }
    }
    function numbers(view, vm) {
      if (vm.field("invisible").value)
        return;
      const stats = vm.field("enemyData").value;
      if (stats.isNull())
        return;
      const entry = lookup(vm);
      const base = [...ratings.map(([, attr]) => stats.field(attr).value), entry?.attackSpeed ?? NaN];
      const id = vm.field("data").value.field("enemyId").value.content;
      const raid = entry?.runes === void 0 ? void 0 : id ? applyRaid(entry.runes, id, base) : null;
      if (raid !== void 0) {
        const name = view.field("_enemyName").value;
        const title = name.method("get_text", 0).invoke().content;
        const mark = raid ? "\u7A81\u88AD" : "\u5B58\u5728\u672A\u77E5\u7A81\u88AD\u52A0\u6210";
        name.method("set_supportRichText", 1).invoke(true);
        if (title)
          name.method("set_text", 1).invoke(Il2Cpp.string(`${title} <size=16>\xB7 ${mark}</size>`));
      }
      const values = raid ?? base;
      ratings.forEach(([field, attr], i) => {
        const label = format(attr, values[i], values[8]);
        if (!label)
          return;
        const target = view.field(field).value;
        if (target.isNull())
          return;
        draw(target, field, label);
      });
    }
    const listeners = [];
    try {
      listeners.push(Interceptor.attach(stageCtor.virtualAddress, {
        onEnter(args) {
          constructing.set(this.threadId, new Il2Cpp.Object(args[1]));
        },
        onLeave() {
          constructing.delete(this.threadId);
        }
      }));
      listeners.push(Interceptor.attach(compute.virtualAddress, {
        onEnter(args) {
          if (!args[2].isNull())
            this.values = snapshot(new Il2Cpp.Object(args[0]), args[2], constructing.get(this.threadId));
        },
        onLeave(result2) {
          if (!this.values)
            return;
          if (result2.isNull())
            release(this.values);
          else
            pending.set(result2.toString(), this.values);
        }
      }));
      listeners.push(Interceptor.attach(enter.virtualAddress, function() {
        if (pending.size) {
          if (active !== pending)
            active.forEach(release);
          active = pending;
          pending = /* @__PURE__ */ new Map();
        }
      }));
      const notes = /* @__PURE__ */ new Map();
      listeners.push(Interceptor.attach(description.virtualAddress, function(args) {
        const current = notes.get(this.threadId);
        if (!current?.size || args[1].isNull())
          return;
        const original = new Il2Cpp.Object(args[1]);
        const line = original.field("text").value.content;
        const suffix = line && current.get(line);
        if (!suffix)
          return;
        const copy = ability.alloc();
        copy.field("text").value = Il2Cpp.string(`${line}\uFF08${suffix}\uFF09`);
        copy.field("textFormat").value = original.field("textFormat").value;
        args[1] = copy.handle;
      }));
      listeners.push(Interceptor.attach(init.virtualAddress, {
        onEnter(args) {
          this.view = new Il2Cpp.Object(args[0]);
          this.vm = new Il2Cpp.Object(args[1]);
          try {
            const current = notesFor(this.vm);
            if (current)
              notes.set(this.threadId, current);
          } catch (error) {
            log(`enemy_numbers descriptions skipped: ${error}`);
          }
        },
        onLeave() {
          try {
            notes.delete(this.threadId);
            numbers(this.view, this.vm);
          } catch (error) {
            log(`enemy_numbers detail skipped: ${error}`);
          }
        }
      }));
      for (const page of [...pages, ...previews]) {
        page.implementation = function(...args) {
          const owner = this;
          const id = Process.getCurrentThreadId();
          const previous = pagesByThread.get(id);
          const ctx = {};
          pagesByThread.set(id, ctx);
          try {
            if (previews.includes(page)) {
              try {
                const stage = owner.method("_GetCurrentSelectedStageViewModel", 0).invoke();
                if (!stage.isNull() && enumValue(stage, "stageDifficulty") === four) {
                  ctx.runes = null;
                  ctx.raidId = stage.field("levelId").value.content;
                }
              } catch (error) {
                log(`enemy_numbers difficulty skipped: ${error}`);
              }
            }
            owner.method(page.name, args.length).invoke(...args);
          } finally {
            ctx.level?.free();
            if (previous)
              pagesByThread.set(id, previous);
            else
              pagesByThread.delete(id);
          }
        };
      }
      listeners.push(Interceptor.attach(handbook.virtualAddress, {
        onEnter(args) {
          if (!new Il2Cpp.String(args[0]).content?.endsWith("#f#"))
            return;
          this.previous = pagesByThread.get(this.threadId);
          this.scope = { raidId: true, runes: null };
          pagesByThread.set(this.threadId, this.scope);
        },
        onLeave() {
          if (!this.scope)
            return;
          this.scope.level?.free();
          if (this.previous)
            pagesByThread.set(this.threadId, this.previous);
          else
            pagesByThread.delete(this.threadId);
        }
      }));
      listeners.push(Interceptor.attach(byId.virtualAddress, function(args) {
        const ctx = pagesByThread.get(this.threadId);
        if (ctx && new Il2Cpp.String(args[0]).content?.endsWith("#f#")) {
          ctx.raidId = true;
          ctx.runes = null;
        }
      }));
      listeners.push(Interceptor.attach(load.virtualAddress, {
        onEnter(args) {
          this.ctx = pagesByThread.get(this.threadId);
          if (this.ctx)
            this.levelId = new Il2Cpp.String(args[0]).content;
        },
        onLeave(result2) {
          const ctx = this.ctx;
          if (!ctx || result2.isNull())
            return;
          const level = new Il2Cpp.Object(result2);
          ctx.level?.free();
          ctx.level = level.ref(false);
          if (ctx.raidId === true || ctx.raidId && ctx.raidId === this.levelId)
            ctx.runes = readRunes(level);
        }
      }));
      ctor.implementation = function(data, unlocked) {
        const vm = this;
        const level = pagesByThread.get(Process.getCurrentThreadId())?.level?.target;
        if (level && !data.isNull()) {
          const id = data.field("enemyId").value.content;
          const refs = level.field("enemyDbRefs").value;
          if (!refs.isNull())
            for (const ref of refs) {
              if (!ref.isNull() && ref.field("id").value.content === id) {
                vm.method(".ctor", 3).invoke(ref, data, unlocked);
                return;
              }
            }
        }
        vm.method(".ctor", 2).invoke(data, unlocked);
      };
      row.implementation = function(index, modelArg, disableNew) {
        const render2 = this.method("Render", 3);
        const vm = modelArg;
        if (!previewOnly(vm))
          return void render2.invoke(index, modelArg, disableNew);
        const flag = vm.field("unlockType");
        flag.value = true;
        try {
          render2.invoke(index, vm, true);
        } finally {
          flag.value = false;
        }
      };
      const selections = /* @__PURE__ */ new Map();
      listeners.push(Interceptor.attach(selected.virtualAddress, {
        onEnter(args) {
          if (selections.has(this.threadId))
            this.output = args[1];
        },
        onLeave(result2) {
          if (this.output && result2.toInt32())
            selections.set(this.threadId, new Il2Cpp.Object(this.output.readPointer()));
        }
      }));
      changed.implementation = function(property) {
        const view = this;
        const id = Process.getCurrentThreadId();
        selections.set(id, null);
        try {
          view.method("OnValueChanged", 1).invoke(property);
          const vm = selections.get(id);
          if (!vm || !previewOnly(vm))
            return;
          const panel = view.field("_detailView").value;
          const empty = view.field("_emptyView").value;
          const obj = panel.method("get_gameObject", 0).invoke();
          obj.method("SetActive", 1).invoke(true);
          panel.method("Init", 1).invoke(vm);
          empty.method("SetActive", 1).invoke(false);
        } finally {
          selections.delete(id);
        }
      };
    } catch (error) {
      for (const listener of listeners)
        listener.detach();
      for (const hook of [...pages, ...previews, ctor, row])
        hook.revert();
      throw error;
    }
  }
  var enemyNumbers = { name: "enemy_numbers", install };

  // src/resident/campaign_jump_time.ts
  function install2() {
    const image = Il2Cpp.domain.assembly("Assembly-CSharp").image;
    const view = image.class("Torappu.UI.Campaign.CampaignZoneMapJumpView");
    const render2 = view.method("RenderView", 1);
    const row = image.class("Torappu.UI.Campaign.CampaignZoneJumpViewModel");
    const stage = row.field("mapViewModel").type.class;
    const kind = stage.field("stageType").type.class;
    const rotate = kind.field("ROTATE").value.field("value__").value;
    const training = kind.field("TRAINING").value.field("value__").value;
    const end = image.class("Torappu.CampaignDataUtil").method("GetStageEndTs", 1);
    const now = Il2Cpp.domain.assembly("Torappu.Common").image.class("Torappu.DateTimeUtil").method("get_timeStampNow", 0);
    if (render2.isStatic || render2.virtualAddress.isNull() || render2.returnType.enumValue !== Il2Cpp.Type.Enum.VOID || !render2.parameters[0].type.class.generics[0]?.handle.equals(row.handle) || stage.field("stageId").type.class.name !== "String" || stage.field("endTs").type.enumValue !== Il2Cpp.Type.Enum.LONG || !end.isStatic || end.parameters[0].type.class.name !== "String" || end.returnType.enumValue !== Il2Cpp.Type.Enum.LONG || !now.isStatic || now.returnType.enumValue !== Il2Cpp.Type.Enum.LONG) {
      throw new Error(`unexpected campaign signature ${render2} / ${end}`);
    }
    for (const field of ["_rotateRemainText", "_trainRemainText", "_clockIcon"]) {
      view.field(field).type.class.method("set_enabled", 1);
    }
    const load = image.class("Torappu.CampaignDataUtil").method("LoadStageEndTimes", 0);
    const player = image.class("Torappu.PlayerData");
    const instance = player.method("get_instance", 0);
    const data = player.method("get_data", 0);
    const open = data.returnType.class.field("campaign").type.class.field("open").type.class;
    const put = load.returnType.class.method("set_Item", 2);
    if (!load.isStatic || load.virtualAddress.isNull() || !instance.isStatic || data.isStatic || open.field("rotateGroup").type.class.name !== "String" || open.field("rotate").type.class.name !== "String" || put.parameters[0].type.class.name !== "String" || put.parameters[1].type.enumValue !== Il2Cpp.Type.Enum.LONG) {
      throw new Error(`unexpected campaign dictionary ${load} / ${put}`);
    }
    load.implementation = function() {
      const campaign = instance.invoke().method("get_data", 0).invoke().field("campaign").value;
      const info = campaign.field("open").value;
      const group = info.field("rotateGroup");
      const original = group.value;
      const id = info.field("rotate").value;
      if (original.isNull() || id.isNull())
        return load.invoke();
      const keep = original.object.ref(false);
      let times;
      try {
        group.value = new Il2Cpp.String(ptr(0));
        times = load.invoke();
      } finally {
        group.value = original;
        keep.free();
      }
      if (!times.isNull())
        times.method("set_Item", 2).invoke(id, end.invoke(id));
      return times;
    };
    render2.implementation = function(list) {
      const panel = this;
      let hideRotate = false;
      let hideTraining = false;
      try {
        const entries = list;
        const items = entries.field("_items").value;
        const count = entries.field("_size").value;
        const time = now.invoke();
        for (let i = 0; i < count; i++) {
          const map = items.get(i).field("mapViewModel").value;
          const type = map.field("stageType").value.field("value__").value;
          if (map.field("endTs").value.compare(time) > 0)
            continue;
          if (type === rotate)
            hideRotate = true;
          if (type === training) {
            hideTraining = true;
          }
        }
      } catch (error) {
        log(`campaign_jump_time skipped: ${error}`);
      }
      panel.method("RenderView", 1).invoke(list);
      panel.field("_rotateRemainText").value.method("set_enabled", 1).invoke(!hideRotate);
      panel.field("_trainRemainText").value.method("set_enabled", 1).invoke(!hideTraining);
      panel.field("_clockIcon").value.method("set_enabled", 1).invoke(!hideTraining);
    };
  }
  var campaignJumpTime = { name: "campaign_jump_time", install: install2 };

  // src/resident/opening_film.ts
  var FLAG_HARDWARE_ACCELERATED = 16777216;
  var films = /* @__PURE__ */ new Map();
  function setFilms(entries) {
    films = new Map(Object.entries(entries));
  }
  function accelerate(view) {
    const image = Il2Cpp.domain.assembly("UnityEngine.AndroidJNIModule").image;
    const java = image.class("UnityEngine.AndroidJavaObject");
    const pick = (name2, returns) => java.methods.find((method) => method.name === name2 && method.isGeneric === returns && method.parameters[1]?.type.name === "System.Object[]");
    const [get, getStatic] = ["Call", "CallStatic"].map((name2) => pick(name2, true).inflate(java));
    const list = (...items) => Il2Cpp.array(Il2Cpp.corlib.class("System.Object"), items);
    const flag = new Il2Cpp.ValueType(Memory.alloc(4).writeS32(FLAG_HARDWARE_ACCELERATED), Il2Cpp.corlib.class("System.Int32").type).box();
    const name = new Il2Cpp.Object(view.method("get_name").invoke().handle);
    const call = (method, target, name2, ...items) => method.bind(target).invoke(Il2Cpp.string(name2), list(...items));
    const managers = image.class("UnityEngine.AndroidJavaClass").alloc();
    managers.method(".ctor", 1).overload("System.String").invoke(Il2Cpp.string("com.onevcat.uniwebview.UniWebViewManager"));
    const dialog = call(get, call(getStatic, managers, "Instance"), "getUniWebViewDialog", name);
    call(pick("Call", false), call(get, dialog, "getWindow"), "addFlags", flag);
  }
  function install3() {
    if (!films.size)
      return;
    const game = Il2Cpp.domain.assembly("Assembly-CSharp").image;
    const core = Il2Cpp.domain.assembly("UnityEngine.CoreModule").image;
    const browser = Il2Cpp.domain.assembly("ThirdPartyAssembly").image.class("UniWebView");
    const panel = game.class("Torappu.AVG.AVGVideoPanel");
    const manager = game.class("Torappu.Video.VideoManager").method("get_instance", 0);
    const audio = game.class("Torappu.AudioManager");
    const mute = audio.method("GenerateMuteAudioChannelEffect", 0);
    const apply = audio.method("ApplyChannelEffect", 1);
    const remove = audio.method("RemoveChannelEffect", 1);
    const destroy = core.class("UnityEngine.Object").method("Destroy", 1);
    const execute = panel.method("_ExecuteVideo", 1);
    panel.method("FinishCommand", 0);
    panel.field("m_finishCb");
    let current = null;
    function release(session, resume) {
      if (current !== session)
        return;
      current = null;
      clearTimeout(session.timeout);
      try {
        destroy.invoke(session.owner);
      } catch (error) {
        log("opening film close failed: " + error);
      }
      try {
        remove.invoke(session.mute);
      } catch (error) {
        log("opening film audio restore failed: " + error);
      }
      try {
        const target = session.panel;
        if (resume && target.method("get_isExecuting").invoke() && target.field("m_finishCb").value.handle.equals(session.callback.handle)) {
          target.method("FinishCommand", 0).invoke();
        }
      } finally {
        for (const pin of session.pins)
          pin.free();
      }
    }
    function finish(session, reason) {
      if (current !== session || session.closing)
        return;
      session.closing = true;
      log("opening film " + reason);
      Il2Cpp.perform(() => release(session, true), "main").catch((error) => log("opening film finish failed: " + error));
    }
    function active(view) {
      return current && current.view.handle.equals(view.handle) ? current : null;
    }
    const loaded = Il2Cpp.delegate(browser.method("add_OnLoadComplete").parameters[0].type.class, (view, success) => {
      const session = active(view);
      if (!session || session.closing)
        return;
      if (!success)
        return finish(session, "load failed");
      try {
        clearTimeout(session.timeout);
        session.timeout = setTimeout(() => finish(session, "playback timeout"), 3e5);
        accelerate(view);
        view.method("Show", 4).invoke(false, 0, 0, NULL);
      } catch (error) {
        finish(session, "show failed: " + error);
      }
    });
    const message = Il2Cpp.delegate(browser.method("add_OnReceivedMessage").parameters[0].type.class, (view, data) => {
      const session = active(view);
      if (!session)
        return;
      try {
        const reason = data.method("get_rawMessage").invoke().content;
        if (reason?.startsWith("obsfilm://"))
          finish(session, reason.slice(10));
      } catch (error) {
        finish(session, "message failed: " + error);
      }
    });
    const back = Il2Cpp.delegate(browser.method("add_OnWebViewShouldClose").parameters[0].type.class, (view) => {
      const session = active(view);
      if (session)
        finish(session, "back");
      return false;
    });
    for (const delegate of [loaded, message, back])
      delegate.ref(false);
    function open(target, url) {
      const owner = core.class("UnityEngine.GameObject").alloc();
      owner.method(".ctor", 1).invoke(Il2Cpp.string("OpeningFilm"));
      try {
        const view = owner.method("AddComponent", 1).invoke(browser.type.object);
        view.field("loadOnStart").value = false;
        view.field("autoShowWhenLoadComplete").value = false;
        const insetType = browser.method("set_insets", 1).parameters[0].type.class;
        const zero = insetType.alloc();
        zero.method(".ctor", 4).invoke(0, 0, 0, 0);
        view.method("set_insets").invoke(insetType.isValueType ? zero.unbox() : zero);
        view.method("set_immersiveMode").invoke(true);
        view.method("set_backButtonEnable").invoke(true);
        view.method("SetAllowAutoPlay").invoke(true);
        view.method("SetShowSpinnerWhenLoading").invoke(false);
        view.method("AddUrlScheme").invoke(Il2Cpp.string("obsfilm"));
        view.method("add_OnLoadComplete").invoke(loaded);
        view.method("add_OnReceivedMessage").invoke(message);
        view.method("add_OnWebViewShouldClose").invoke(back);
        const effect = mute.invoke();
        const callback = target.field("m_finishCb").value;
        const session = {
          panel: target,
          callback,
          owner,
          view,
          mute: effect,
          closing: false,
          pins: [target, callback, owner, view, effect].map((o) => o.ref(false)),
          timeout: setTimeout(() => finish(session, "page timeout"), 15e3)
        };
        current = session;
        apply.invoke(effect);
        view.method("Load", 1).invoke(Il2Cpp.string(url));
      } catch (error) {
        if (current)
          release(current, false);
        else
          destroy.invoke(owner);
        throw error;
      }
    }
    for (const name of ["OnReset", "ForceCommandEnd", "OnFinish"]) {
      panel.method(name, 0).implementation = function() {
        const self = this;
        if (current && self.handle.equals(current.panel.handle))
          release(current, false);
        self.method(name, 0).invoke();
      };
    }
    execute.implementation = function(command) {
      const self = this;
      const server = localServer();
      if (server && !current) {
        try {
          const args = command.field("param").value;
          const contains = args.method("ContainsKey", 1);
          const key = Il2Cpp.string("res");
          if (contains.invoke(key) && !contains.invoke(Il2Cpp.string("url"))) {
            const value = args.method("get_Item", 1).invoke(key);
            const path = new Il2Cpp.String(value.handle);
            const address = path.content?.toLowerCase().replace(/\.mp4$/, "");
            const id = address && films.get(address);
            if (id && !manager.invoke().method("CheckVideoExist", 1).invoke(path)) {
              open(self, server + "/local/films/" + id);
              log("opening film " + id);
              return true;
            }
          }
        } catch (error) {
          log("opening film unavailable: " + error);
        }
      }
      return self.method("_ExecuteVideo", 1).invoke(command);
    };
  }
  var openingFilm = { name: "opening_film", install: install3 };

  // src/common/fd_os.ts
  var OPEN_FLAGS = 525377;
  var OPEN_MODE = 438;
  var SEEK_END = 2;
  var EINTR = 4;
  var MAX_INTERRUPTS = 16;
  var fdState;
  var bindResult;
  function fd() {
    if (fdState !== void 0)
      return fdState;
    try {
      const module = Process.getModuleByName("libc.so");
      const at = (name) => module.getExportByName(name);
      fdState = {
        open: new SystemFunction(at("open"), "int", ["pointer", "int", "int"]),
        lseek: new NativeFunction(at("lseek"), "long", ["int", "long", "int"]),
        write: new SystemFunction(at("write"), "ssize_t", ["int", "pointer", "size_t"]),
        close: new NativeFunction(at("close"), "int", ["int"])
      };
    } catch {
      fdState = null;
    }
    return fdState ?? null;
  }
  function errnoOf2(result2) {
    return result2.errno;
  }
  function toNumber2(value) {
    return typeof value === "number" ? value : value.toNumber();
  }
  function bindFdOs() {
    if (bindResult !== void 0)
      return bindResult;
    try {
      const bound = fd() !== null;
      libcOs.mkdirs("");
      bindResult = bound;
    } catch {
      bindResult = false;
    }
    return bindResult;
  }
  var fdOs = {
    mkdirs: libcOs.mkdirs,
    rename: libcOs.rename,
    remove: libcOs.remove,
    open(path) {
      const lib = fd();
      if (lib === null)
        throw new Error("libc unavailable");
      const opened = lib.open(Memory.allocUtf8String(path), OPEN_FLAGS, OPEN_MODE);
      const handleFd = toNumber2(opened.value);
      if (handleFd < 0)
        throw new Error(`open failed: ${path} errno ${errnoOf2(opened)}`);
      let size;
      try {
        size = toNumber2(lib.lseek(handleFd, 0, SEEK_END));
        if (!(size >= 0))
          throw new Error(`lseek failed: ${path}`);
      } catch (error) {
        lib.close(handleFd);
        throw error;
      }
      let closed = false;
      return {
        size: () => size,
        write(text) {
          if (closed)
            throw new Error(`write after close: ${path}`);
          if (text === "")
            return;
          const bytes = utf8Length(text);
          const buffer = Memory.allocUtf8String(text);
          let done = 0;
          let interrupts = 0;
          while (done < bytes) {
            const result2 = lib.write(handleFd, buffer.add(done), bytes - done);
            const count = toNumber2(result2.value);
            if (count > 0) {
              done += count;
              size += count;
              interrupts = 0;
            } else if (count === -1 && errnoOf2(result2) === EINTR && interrupts < MAX_INTERRUPTS) {
              interrupts++;
            } else {
              throw new Error(`write failed: ${path} result ${count} errno ${errnoOf2(result2)}`);
            }
          }
        },
        flush() {
        },
        close() {
          if (closed)
            return;
          closed = true;
          try {
            lib.close(handleFd);
          } catch {
          }
        }
      };
    }
  };

  // src/resident/crash_fault.ts
  var MAX_FAULTS = 8;
  var DUPLICATE_MS = 1e3;
  var SURVIVAL_MS = 2e3;
  var MAX_FRAMES = 32;
  var MAX_STACK_SPAN = 8388608;
  var REFRESH_FAST_MS = 2e3;
  var REFRESH_SLOW_MS = 3e4;
  var REFRESH_FAST_WINDOW_MS = 3e4;
  var JAVA_SUFFIXES = [".oat", ".odex", ".vdex", ".art"];
  var SIGNALS = {
    "abort": "SIGABRT",
    "access-violation": "SIGSEGV/SIGBUS",
    "illegal-instruction": "SIGILL",
    "arithmetic": "SIGFPE",
    "breakpoint": "SIGTRAP",
    "system": "SIGSYS"
  };
  var ARM64_REGISTERS = ["pc", "lr", "sp", "fp", "x0", "x1", "x2", "x3", "x4", "x5", "x6", "x7"];
  var OTHER_REGISTERS = ["pc", "sp"];
  var result = null;
  var modules = null;
  var recorded = 0;
  var limitNoted = false;
  var inside = /* @__PURE__ */ new Set();
  var lastByThread = /* @__PURE__ */ new Map();
  function hex(pointer) {
    const digits = pointer.toString(16).replace(/^0x/i, "").toLowerCase();
    return `0x${digits === "" ? "0" : digits}`;
  }
  function strip(pointer) {
    return pointer.and(ptr("0xffffffffffff"));
  }
  function threadName(tid) {
    try {
      const name = File.readAllText(`/proc/self/task/${tid}/comm`).replace(/\r?\n$/, "");
      return name === "" ? "?" : name;
    } catch {
      return "?";
    }
  }
  function isJavaRange(address) {
    const path = Process.findRangeByAddress(address)?.file?.path;
    if (path === void 0)
      return false;
    return JAVA_SUFFIXES.some((suffix) => path.endsWith(suffix)) || path.includes("jit-cache") || path.includes("jit-code-cache");
  }
  function registerValues(context, names) {
    const values = context;
    return names.map((name) => `${name}=${hex(values[name])}`).join(" ");
  }
  function walk(context) {
    const values = context;
    const frames = [values.pc];
    const lr = strip(values.lr);
    const sp = values.sp;
    const span = ptr(MAX_STACK_SPAN);
    let fp = values.fp;
    let chained = false;
    while (frames.length < MAX_FRAMES) {
      if (fp.isNull() || !fp.and(ptr(7)).isNull() || fp.compare(sp) < 0 || fp.sub(sp).compare(span) > 0)
        break;
      let next;
      let ret;
      try {
        next = fp.readPointer();
        ret = fp.add(8).readPointer();
      } catch {
        break;
      }
      if (ret.isNull() || next.compare(fp) <= 0)
        break;
      const address = strip(ret);
      if (!chained) {
        chained = true;
        if (!lr.equals(address))
          frames.push(lr);
        if (frames.length >= MAX_FRAMES)
          break;
      }
      frames.push(address);
      fp = next;
    }
    if (!chained && frames.length < MAX_FRAMES)
      frames.push(lr);
    return frames;
  }
  function locate(addresses) {
    const map = modules;
    return addresses.map((address) => {
      const module = map.find(address);
      return module === null ? "?" : `${module.name}+0x${address.sub(module.base).toString(16).replace(/^0x/i, "")}`;
    });
  }
  function scheduleRefresh(map, installedAt) {
    const fast = Date.now() - installedAt < REFRESH_FAST_WINDOW_MS;
    setTimeout(() => {
      try {
        map.update();
      } catch {
      }
      try {
        scheduleRefresh(map, installedAt);
      } catch {
      }
    }, fast ? REFRESH_FAST_MS : REFRESH_SLOW_MS);
  }
  function describeFault(details, tid, n) {
    const context = details.context;
    const arm64 = Process.arch === "arm64";
    const frames = arm64 ? walk(context) : [];
    const pc = context.pc;
    const where = locate(arm64 ? frames : [pc]);
    const memory = details.memory === void 0 ? "" : ` memory=${details.memory.operation} ${hex(details.memory.address)}`;
    const lines = [
      `fault #${n} type=${details.type} signal=${SIGNALS[details.type] ?? "-"} thread=${threadName(tid)} pc=${hex(pc)} ${where[0]}${memory}`,
      `registers ${registerValues(context, arm64 ? ARM64_REGISTERS : OTHER_REGISTERS)}`
    ];
    if (arm64) {
      lines.push(`backtrace (frame pointers, ${frames.length} frames)`);
      frames.forEach((frame, i) => lines.push(`#${String(i).padStart(2, "0")} ${hex(frame)} ${where[i]}`));
    } else {
      lines.push(`backtrace unavailable (arch ${Process.arch})`);
    }
    return lines.join("\n");
  }
  function handle(sink, javaVisible2, details) {
    const tid = Process.getCurrentThreadId();
    if (inside.has(tid))
      return;
    inside.add(tid);
    try {
      if (javaVisible2 && isJavaRange(details.address))
        return;
      if (recorded >= MAX_FAULTS) {
        if (!limitNoted) {
          limitNoted = true;
          sink.add("W", `fault limit reached (${MAX_FAULTS}): later faults are not recorded`);
          sink.flush();
        }
        return;
      }
      const key = `${details.type}|${details.address}|${details.memory?.address ?? ""}`;
      const now = Date.now();
      const last = lastByThread.get(tid);
      if (last !== void 0 && last.key === key && now - last.at < DUPLICATE_MS)
        return;
      const n = ++recorded;
      lastByThread.set(tid, { key, at: now });
      sink.add("E", describeFault(details, tid, n));
      sink.flush();
      setTimeout(() => {
        try {
          sink.add("I", `fault #${n}: the process was still alive 2 s later`);
          sink.flush();
        } catch {
        }
      }, SURVIVAL_MS);
    } finally {
      inside.delete(tid);
    }
  }
  function installFaultRecorder(sink, javaVisible2, allowWithJava) {
    if (result !== null)
      return result;
    if (javaVisible2 && !allowWithJava) {
      result = "off-java";
      return result;
    }
    try {
      const map = new ModuleMap();
      modules = map;
      Process.setExceptionHandler((details) => {
        try {
          handle(sink, javaVisible2, details);
        } catch {
        }
        return false;
      });
      result = "on";
      try {
        scheduleRefresh(map, Date.now());
      } catch {
      }
    } catch {
      result = "failed";
    }
    return result;
  }

  // src/resident/crash_history.ts
  var START_DELAY_MS = 15e3;
  var RETRY_MS = 5e3;
  var ATTEMPTS = 6;
  var EXIT_LIMIT = 16;
  var MIN_SDK = 30;
  var ANR_BYTES = 65536;
  var PART_LINES = 250;
  var TOMBSTONE_BYTES = 4194304;
  var REASON_NATIVE = 5;
  var REASON_ANR = 6;
  var SKIPPED_REASONS = [10, 11, 15, 16];
  var PREFS = "obc_crash_log";
  var SEEN = "exit_seen_ms";
  var TRACE_FILE = "obc-crash-trace.tmp";
  var REASON_NAMES = [
    "UNKNOWN",
    "EXIT_SELF",
    "SIGNALED",
    "LOW_MEMORY",
    "CRASH",
    "CRASH_NATIVE",
    "ANR",
    "INITIALIZATION_FAILURE",
    "PERMISSION_CHANGE",
    "EXCESSIVE_RESOURCE_USAGE",
    "USER_REQUESTED",
    "USER_STOPPED",
    "DEPENDENCY_DIED",
    "OTHER",
    "FREEZER",
    "PACKAGE_STATE_CHANGE",
    "PACKAGE_UPDATED"
  ];
  var historyStarted = false;
  var recorderStarted = false;
  function javaAvailable() {
    try {
      return typeof obcJavaBridge !== "undefined" && obcJavaBridge.available === true;
    } catch {
      return false;
    }
  }
  function say(deps, message) {
    try {
      deps.log(message);
    } catch {
    }
  }
  function toNumber3(value) {
    return typeof value === "number" ? value : value.toNumber();
  }
  function reasonName(reason) {
    return REASON_NAMES[reason] ?? `REASON_${reason}`;
  }
  function errorClass(error) {
    const e = error;
    if (e !== null && typeof e === "object" && e.$h !== void 0 && typeof e.message === "string") {
      return e.message.split(":")[0].trim() || "java.lang.Throwable";
    }
    return e !== null && typeof e === "object" && typeof e.name === "string" ? e.name : "Error";
  }
  function processName() {
    try {
      const bytes = new Uint8Array(File.readAllBytes("/proc/self/cmdline"));
      let name = "";
      for (let i = 0; i < bytes.length && bytes[i] !== 0; i++)
        name += String.fromCharCode(bytes[i]);
      return name;
    } catch {
      return "";
    }
  }
  function withTraceFile(app, stream, read) {
    const java = obcJavaBridge;
    let file = null;
    try {
      const path = `${app.getCacheDir().getAbsolutePath()}/${TRACE_FILE}`;
      file = java.use("java.io.File").$new(path);
      const Files = java.use("java.nio.file.Files");
      const replace = java.use("java.nio.file.StandardCopyOption").REPLACE_EXISTING.value;
      const options = java.array("java.nio.file.CopyOption", [replace]);
      Files.copy.overload("java.io.InputStream", "java.nio.file.Path", "[Ljava.nio.file.CopyOption;").call(Files, stream, file.toPath(), options);
      return read(path);
    } finally {
      try {
        stream.close();
      } catch {
      }
      try {
        file?.delete();
      } catch {
      }
    }
  }
  function textParts(text) {
    const lines = text.split(/\r\n|\n|\r/);
    if (lines[lines.length - 1] === "")
      lines.pop();
    const parts = [];
    for (let i = 0; i < lines.length; i += PART_LINES)
      parts.push(lines.slice(i, i + PART_LINES));
    return parts;
  }
  function addTrace(sink, deps, app, info, reason, pid) {
    let records;
    try {
      const stream = info.getTraceInputStream();
      if (stream === null)
        return;
      const bytes = withTraceFile(app, stream, (path) => new Uint8Array(File.readAllBytes(path)));
      if (reason === REASON_ANR) {
        const parts = textParts(deps.decodeUtf8(bytes.subarray(0, ANR_BYTES)));
        records = parts.map((lines, i) => `trace pid=${pid} part ${i + 1}/${parts.length}
${lines.join("\n")}`);
      } else {
        records = [`tombstone pid=${pid}
${deps.formatTombstone(bytes.subarray(0, TOMBSTONE_BYTES))}`];
      }
    } catch (error) {
      records = [`trace unavailable pid=${pid} (${errorClass(error)})`];
    }
    for (const record of records)
      sink.add("I", record);
  }
  function addExit(sink, deps, app, info, reason, at) {
    const pid = Number(info.getPid());
    const description = info.getDescription();
    sink.add("W", `exit process=${info.getProcessName()} pid=${pid} reason=${reasonName(reason)}(${reason}) status=${info.getStatus()} importance=${info.getImportance()} pss=${toNumber3(info.getPss())} rss=${toNumber3(info.getRss())} at=${deps.formatTime(at)} description=${description === null || description === "" ? "-" : description}`);
    if (reason === REASON_NATIVE || reason === REASON_ANR)
      addTrace(sink, deps, app, info, reason, pid);
  }
  function scan(sink, deps, attempt2) {
    try {
      const java = obcJavaBridge;
      const sdk = toNumber3(java.use("android.os.Build$VERSION").SDK_INT.value);
      if (sdk < MIN_SDK) {
        say(deps, `crash history skipped: API ${sdk}`);
        return;
      }
      const app = java.use("android.app.ActivityThread").currentApplication();
      if (app === null) {
        if (attempt2 >= ATTEMPTS)
          say(deps, "crash history skipped: no application context");
        else
          schedule(sink, deps, attempt2 + 1, RETRY_MS);
        return;
      }
      const prefs = app.getSharedPreferences(PREFS, 0);
      const mark = toNumber3(prefs.getLong(SEEN, 0));
      const manager = java.cast(app.getSystemService("activity"), java.use("android.app.ActivityManager"));
      const list = manager.getHistoricalProcessExitReasons(null, 0, EXIT_LIMIT);
      const Info = java.use("android.app.ApplicationExitInfo");
      const entries = [];
      for (let i = 0; i < list.size(); i++) {
        const info = java.cast(list.get(i), Info);
        const at = toNumber3(info.getTimestamp());
        if (at > mark)
          entries.push({ info, at });
      }
      entries.sort((a, b) => a.at - b.at);
      let written = 0;
      let skipped = 0;
      let newest = mark;
      for (const { info, at } of entries) {
        const reason = Number(info.getReason());
        if (SKIPPED_REASONS.includes(reason)) {
          skipped++;
        } else {
          addExit(sink, deps, app, info, reason, at);
          written++;
        }
        newest = at;
      }
      if (newest > mark && sink.flush())
        prefs.edit().putLong(SEEN, newest).commit();
      say(deps, `crash history: ${written} new, ${skipped} skipped`);
    } catch (error) {
      say(deps, `crash history failed: ${error}`);
    }
  }
  function schedule(sink, deps, attempt2, delay) {
    setTimeout(() => {
      try {
        obcJavaBridge.perform(() => scan(sink, deps, attempt2));
      } catch (error) {
        say(deps, `crash history failed: ${error}`);
      }
    }, delay);
  }
  function startExitHistory(sink, deps) {
    if (historyStarted)
      return;
    historyStarted = true;
    try {
      if (!javaAvailable()) {
        say(deps, "crash history skipped: Java API not available");
        return;
      }
      const name = processName();
      if (name.includes(":")) {
        say(deps, `crash history skipped: process ${name}`);
        return;
      }
      schedule(sink, deps, 1, START_DELAY_MS);
    } catch (error) {
      say(deps, `crash history failed: ${error}`);
    }
  }
  function warmConversions(Thread, Throwable, Log, stackTrace) {
    const fresh = Throwable.$new("obc warm-up", Throwable.$new("obc warm-up cause"));
    const returned = fresh.getCause();
    stackTrace.call(Log, fresh);
    stackTrace.call(Log, returned);
    fresh.toString();
    returned.toString();
    Thread.currentThread().getName();
  }
  function attempt(read, fallback) {
    try {
      const value = read();
      return value === null || value === void 0 ? fallback : String(value);
    } catch {
      return fallback;
    }
  }
  function cutBreaks(text) {
    return text.replace(/[\r\n]+$/, "");
  }
  function stackText(stackTrace, Log, error) {
    const stack = attempt(() => stackTrace.call(Log, error), "");
    if (stack !== "")
      return cutBreaks(stack);
    const text = error === null ? "" : attempt(() => error.toString(), "");
    if (text === "")
      return "(no stack text available)";
    return `${cutBreaks(text)}
(stack trace unavailable: Log.getStackTraceString returned nothing)`;
  }
  function installRecorder(sink) {
    const java = obcJavaBridge;
    const Thread = java.use("java.lang.Thread");
    const Throwable = java.use("java.lang.Throwable");
    const Log = java.use("android.util.Log");
    const dispatch = Thread.dispatchUncaughtException.overload("java.lang.Throwable");
    const stackTrace = Log.getStackTraceString.overload("java.lang.Throwable");
    warmConversions(Thread, Throwable, Log, stackTrace);
    dispatch.implementation = function(error) {
      try {
        const name = attempt(() => this.getName(), "?");
        sink.add("E", `java-uncaught thread="${name}"
${stackText(stackTrace, Log, error)}`);
        sink.flush();
      } catch {
      }
      return dispatch.call(this, error);
    };
  }
  function installJavaCrashRecorder(sink, deps) {
    if (recorderStarted)
      return;
    recorderStarted = true;
    try {
      if (!javaAvailable()) {
        say(deps, "java crash recorder skipped: Java API not available");
        return;
      }
      obcJavaBridge.perform(() => {
        try {
          installRecorder(sink);
          say(deps, "java crash recorder installed");
        } catch (error) {
          say(deps, `java crash recorder skipped: ${error}`);
        }
      });
    } catch (error) {
      say(deps, `java crash recorder skipped: ${error}`);
    }
  }

  // src/resident/tombstone.ts
  var MAX_FRAMES2 = 64;
  var ABI_NAMES = ["arm", "arm64", "x86", "x86_64", "riscv64"];
  var REPLACEMENT = 65533;
  var Undecodable = class {
    reason;
    constructor(reason) {
      this.reason = reason;
    }
  };
  function readNum(r) {
    let v = 0;
    let mul = 1;
    for (let i = 0; i < 10; i++) {
      if (r.p >= r.end)
        throw new Undecodable("truncated varint");
      const b = r.buf[r.p++];
      v += (b & 127) * mul;
      if (b < 128)
        return v;
      mul *= 128;
    }
    throw new Undecodable("varint longer than 10 bytes");
  }
  function readBig(r) {
    let v = 0n;
    for (let i = 0; i < 10; i++) {
      if (r.p >= r.end)
        throw new Undecodable("truncated varint");
      const b = r.buf[r.p++];
      v |= BigInt(b & 127) << BigInt(7 * i);
      if (b < 128)
        return BigInt.asUintN(64, v);
    }
    throw new Undecodable("varint longer than 10 bytes");
  }
  function walk2(buf, start, end, visit) {
    const r = { buf, p: start, end };
    while (r.p < end) {
      const wire = buf[r.p] & 7;
      const num = Math.floor(readNum(r) / 8);
      if (wire === 0) {
        visit(num, 0, readBig(r), 0, 0);
      } else if (wire === 1 || wire === 5) {
        const size = wire === 1 ? 8 : 4;
        if (size > end - r.p)
          throw new Undecodable(`truncated fixed${size * 8} field`);
        r.p += size;
      } else if (wire === 2) {
        const len = readNum(r);
        if (len > end - r.p)
          throw new Undecodable("length past end");
        const s = r.p;
        r.p += len;
        visit(num, 2, 0n, s, s + len);
      } else {
        throw new Undecodable(`wire type ${wire}`);
      }
    }
  }
  function utf8(buf, start, end) {
    const units = [];
    const parts = [];
    const push = (cp) => {
      if (cp > 65535) {
        units.push(55296 + (cp - 65536 >> 10), 56320 + (cp - 65536 & 1023));
      } else {
        units.push(cp);
      }
      if (units.length >= 1024) {
        parts.push(String.fromCharCode(...units));
        units.length = 0;
      }
    };
    let p = start;
    while (p < end) {
      const b = buf[p++];
      if (b < 128) {
        push(b);
        continue;
      }
      let need = 0;
      let cp = 0;
      let lower = 128;
      let upper = 191;
      if (b >= 194 && b <= 223) {
        need = 1;
        cp = b & 31;
      } else if (b >= 224 && b <= 239) {
        need = 2;
        cp = b & 15;
        if (b === 224)
          lower = 160;
        if (b === 237)
          upper = 159;
      } else if (b >= 240 && b <= 244) {
        need = 3;
        cp = b & 7;
        if (b === 240)
          lower = 144;
        if (b === 244)
          upper = 143;
      } else {
        push(REPLACEMENT);
        continue;
      }
      let ok2 = true;
      for (let i = 0; i < need; i++) {
        const c = p < end ? buf[p] : -1;
        if (c < lower || c > upper) {
          ok2 = false;
          break;
        }
        lower = 128;
        upper = 191;
        cp = cp << 6 | c & 63;
        p++;
      }
      push(ok2 ? cp : REPLACEMENT);
    }
    parts.push(String.fromCharCode(...units));
    return parts.join("");
  }
  function decodeUtf8(bytes) {
    return utf8(bytes, 0, bytes.length);
  }
  function int32(v) {
    return Number(BigInt.asIntN(32, v));
  }
  function uint32(v) {
    return Number(BigInt.asUintN(32, v));
  }
  function parseSignal(buf, start, end) {
    const g = {
      number: 0,
      name: "",
      code: 0,
      codeName: "",
      hasSender: false,
      senderUid: 0,
      senderPid: 0,
      hasFault: false,
      fault: 0n
    };
    walk2(buf, start, end, (num, wire, v, s, e) => {
      if (wire === 0) {
        if (num === 1)
          g.number = int32(v);
        else if (num === 3)
          g.code = int32(v);
        else if (num === 5)
          g.hasSender = v !== 0n;
        else if (num === 6)
          g.senderUid = int32(v);
        else if (num === 7)
          g.senderPid = int32(v);
        else if (num === 8)
          g.hasFault = v !== 0n;
        else if (num === 9)
          g.fault = v;
      } else if (num === 2) {
        g.name = utf8(buf, s, e);
      } else if (num === 4) {
        g.codeName = utf8(buf, s, e);
      }
    });
    return g;
  }
  function parseFrame(buf, start, end, f) {
    walk2(buf, start, end, (num, wire, v, s, e) => {
      if (wire === 0) {
        if (num === 1)
          f.relPc = v;
        else if (num === 5)
          f.fo = v;
        else if (num === 7)
          f.fmo = v;
      } else if (num === 4) {
        f.fn = utf8(buf, s, e);
      } else if (num === 6) {
        f.file = utf8(buf, s, e);
      } else if (num === 8) {
        f.bid = utf8(buf, s, e);
      }
    });
  }
  function parseRegister(buf, start, end) {
    let name = "";
    let value = 0n;
    walk2(buf, start, end, (num, wire, v, s, e) => {
      if (wire === 0 && num === 2)
        value = v;
      else if (wire === 2 && num === 1)
        name = utf8(buf, s, e);
    });
    return [name, value];
  }
  function parseThread(buf, start, end, t) {
    walk2(buf, start, end, (num, wire, _v, s, e) => {
      if (wire !== 2)
        return;
      if (num === 2) {
        t.name = utf8(buf, s, e);
      } else if (num === 3) {
        t.regs.push(parseRegister(buf, s, e));
      } else if (num === 4) {
        t.frameCount++;
        if (t.frames.length < MAX_FRAMES2) {
          const f = { relPc: 0n, fn: "", fo: 0n, file: "", fmo: 0n, bid: "" };
          t.frames.push(f);
          parseFrame(buf, s, e, f);
        }
      }
    });
  }
  function parseThreadEntry(buf, start, end, into) {
    let key = 0;
    let range = null;
    walk2(buf, start, end, (num, wire, v, s, e) => {
      if (wire === 0 && num === 1)
        key = uint32(v);
      else if (wire === 2 && num === 2)
        range = [s, e];
    });
    if (range !== null)
      into.set(key, range);
  }
  function parseTombstone(buf, p) {
    walk2(buf, 0, buf.length, (num, wire, v, s, e) => {
      if (wire === 0) {
        if (num === 1)
          p.arch = int32(v);
        else if (num === 5)
          p.pid = uint32(v);
        else if (num === 6)
          p.tid = uint32(v);
        else if (num === 29)
          p.ppid = uint32(v);
        else
          return;
        p.known = true;
        return;
      }
      p.known = true;
      if (num === 2)
        p.fingerprint = utf8(buf, s, e);
      else if (num === 4)
        p.timestamp = utf8(buf, s, e);
      else if (num === 9)
        p.cmd.push(utf8(buf, s, e));
      else if (num === 10)
        p.signal = parseSignal(buf, s, e);
      else if (num === 14)
        p.abort = utf8(buf, s, e);
      else if (num === 15) {
        walk2(buf, s, e, (n2, w2, _v2, s2, e2) => {
          if (n2 === 1 && w2 === 2)
            p.causes.push(utf8(buf, s2, e2));
        });
      } else if (num === 16)
        parseThreadEntry(buf, s, e, p.threads);
    });
  }
  function resolveThread(buf, p) {
    const range = p.threads.get(p.tid ?? 0);
    if (range === void 0)
      return;
    p.thread = { name: "", regs: [], frames: [], frameCount: 0 };
    parseThread(buf, range[0], range[1], p.thread);
  }
  function hex2(v, width) {
    return v.toString(16).padStart(width, "0");
  }
  function render(p, fault) {
    const lines = [];
    const wide = p.arch !== 0 && p.arch !== 2;
    const width = wide ? 16 : 8;
    if (p.fingerprint !== null)
      lines.push(`Build fingerprint: '${p.fingerprint}'`);
    if (p.known)
      lines.push(`ABI: '${ABI_NAMES[p.arch] ?? "unknown"}'`);
    if (p.timestamp !== null)
      lines.push(`Timestamp: ${p.timestamp}`);
    if (p.cmd.length > 0)
      lines.push(`Cmdline: ${p.cmd.join(" ")}`);
    if (p.pid !== null || p.tid !== null || p.ppid !== null) {
      const ppid = p.ppid !== null ? `ppid: ${p.ppid}, ` : "";
      lines.push(`pid: ${p.pid ?? 0}, ${ppid}tid: ${p.tid ?? 0}, name: ${p.thread?.name ?? ""}  >>> ${p.cmd[0] ?? ""} <<<`);
    }
    const g = p.signal;
    if (g !== null) {
      const sender = g.hasSender ? ` from pid ${g.senderPid}, uid ${g.senderUid}` : "";
      const addr = g.hasFault ? `0x${hex2(g.fault, width)}` : "--------";
      lines.push(`signal ${g.number} (${g.name}), code ${g.code} (${g.codeName}${sender}), fault addr ${addr}`);
    }
    if (p.abort !== "")
      lines.push(`Abort message: '${p.abort}'`);
    for (const c of p.causes)
      lines.push(`Cause: ${c}`);
    const t = p.thread;
    if (t === null) {
      if (fault === null)
        lines.push(`backtrace unavailable (no thread ${p.tid ?? 0})`);
      return lines;
    }
    for (let i = 0; i < t.regs.length; i += 4) {
      const row = t.regs.slice(i, i + 4).map(([name, value]) => `${name}=${hex2(value, 16)}`);
      lines.push(`regs ${row.join(" ")}`);
    }
    lines.push("backtrace:");
    t.frames.forEach((f, i) => {
      let line = `#${String(i).padStart(2, "0")} pc ${hex2(f.relPc, width)}  ${f.file}`;
      if (f.fmo !== 0n)
        line += ` (offset 0x${f.fmo.toString(16)})`;
      if (f.fn !== "")
        line += ` (${f.fn}+${f.fo})`;
      if (f.bid !== "")
        line += ` (BuildId: ${f.bid})`;
      lines.push(line);
    });
    if (t.frameCount > MAX_FRAMES2)
      lines.push(`\u2026 ${t.frameCount - MAX_FRAMES2} more frames`);
    return lines;
  }
  function formatTombstone(bytes) {
    let size = 0;
    try {
      size = bytes.length;
      if (size === 0)
        return "[tombstone empty]";
      const p = {
        known: false,
        arch: 0,
        fingerprint: null,
        timestamp: null,
        pid: null,
        tid: null,
        ppid: null,
        cmd: [],
        signal: null,
        abort: "",
        causes: [],
        threads: /* @__PURE__ */ new Map(),
        thread: null
      };
      let fault = null;
      for (const step2 of [parseTombstone, resolveThread]) {
        try {
          step2(bytes, p);
        } catch (error) {
          if (!(error instanceof Undecodable))
            throw error;
          fault ??= error.reason;
        }
      }
      const lines = render(p, fault);
      if (fault !== null)
        lines.unshift(`[tombstone undecodable] ${size} bytes: ${fault}`);
      return lines.join("\n");
    } catch (error) {
      return `[tombstone undecodable] ${size} bytes: internal error`;
    }
  }

  // src/resident/crash.ts
  var FAULT_HANDLER_WITH_ART = false;
  function javaVisible() {
    try {
      return typeof obcJavaBridge === "undefined" || obcJavaBridge.available !== false;
    } catch {
      return true;
    }
  }
  function step(name, run) {
    try {
      run();
    } catch (error) {
      log(`crash wiring: ${name} failed: ${error}`);
    }
  }
  step("libc", () => {
    if (!bindFdOs())
      log("crash wiring: libc failed: libc.so or an export is missing");
  });
  var crashLog = null;
  step("writer", () => {
    const zone = -(/* @__PURE__ */ new Date()).getTimezoneOffset();
    crashLog = createFileLog("gamecrash", { os: fdOs, zoneOffsetMinutes: () => zone });
  });
  if (crashLog !== null) {
    const sink = crashLog;
    step("fault recorder", () => {
      const state = installFaultRecorder(sink, javaVisible(), FAULT_HANDLER_WITH_ART);
      log(state === "on" ? "crash recorder: native faults on" : state === "off-java" ? "crash recorder: native faults off (Java runtime visible)" : "crash recorder: native faults failed");
    });
    const deps = {
      formatTombstone,
      decodeUtf8,
      formatTime: (ms) => stamp(ms, -new Date(ms).getTimezoneOffset()),
      log
    };
    step("exit history", () => startExitHistory(sink, deps));
    step("java recorder", () => installJavaCrashRecorder(sink, deps));
  }

  // src/resident/index.ts
  var IL2CPP_WAIT_TRIES = 600;
  var HOOK_START_MS = 1e4;
  var INT32_MAX = 2147483647;
  var startedAt = Date.now();
  var HOOKS = [
    enemyNumbers,
    campaignJumpTime,
    openingFilm,
    {
      name: "sign_check_noop",
      install() {
        Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.DB.CrypticConverter_WithSign").method("_CheckIfSignMatchOrThrow", 1).implementation = function() {
        };
      }
    },
    {
      name: "long_activity_countdown",
      install() {
        const image = Il2Cpp.domain.assembly("Assembly-CSharp").image;
        const timeStampNow = Il2Cpp.domain.assembly("Torappu.Common").image.class("Torappu.DateTimeUtil").method("get_timeStampNow", 0);
        const countDownTask = image.class("Torappu.CountDownTask");
        const tickValue = countDownTask.nested("TickValue");
        countDownTask.method("SetCountDown", 1);
        tickValue.field("remainSeconds");
        const entry = image.class("Torappu.UI.Stage.StageZoneHomeEntryItem").method("UpdateEndTimeStatus", 4);
        const todoItem = image.class("Torappu.UI.Stage.StageZoneHomeToDoItem");
        const todo = todoItem.method("_UpdateEndTime", 1);
        todoItem.method("_TickEndTimeDisplay", 1);
        todoItem.field("m_endTimeCountDown");
        const [endTs, , refTask] = entry.parameters;
        if (endTs.type.enumValue !== Il2Cpp.Type.Enum.LONG || todo.parameters[0].type.enumValue !== Il2Cpp.Type.Enum.LONG || !refTask.type.isByReference || !refTask.type.class.handle.equals(countDownTask.handle)) {
          throw new Error(`unexpected signature ${entry} / ${todo}`);
        }
        function keepLong(end, original, rearm) {
          let remaining = null;
          let shownEnd = end;
          try {
            const now = timeStampNow.invoke();
            if (end.sub(now).compare(INT32_MAX) > 0) {
              remaining = end.sub(now);
              shownEnd = now.add(INT32_MAX);
            }
          } catch (error) {
            log(`long_activity_countdown skipped: ${error}`);
          }
          original(shownEnd);
          if (remaining === null)
            return;
          try {
            const tick = tickValue.alloc();
            tick.field("remainSeconds").value = remaining;
            rearm(remaining, tick.unbox());
            log(`long_activity_countdown kept ${remaining} s`);
          } catch (error) {
            log(`long_activity_countdown re-arm failed, clamped countdown shown: ${error}`);
          }
        }
        function setCountDown(task, remaining) {
          if (!task.isNull())
            new Il2Cpp.Object(task).method("SetCountDown", 1).invoke(remaining);
        }
        entry.implementation = function(end, panel, ref, onTick) {
          keepLong(end, (shownEnd) => entry.invoke(shownEnd, panel, ref, onTick), (remaining, tick) => {
            setCountDown(ref.handle.readPointer(), remaining);
            const callback = onTick;
            if (!callback.isNull())
              callback.method("Invoke", 1).invoke(tick);
          });
        };
        todo.implementation = function(end) {
          const item = this;
          keepLong(end, (shownEnd) => item.method("_UpdateEndTime", 1).invoke(shownEnd), (remaining, tick) => {
            setCountDown(item.field("m_endTimeCountDown").value.handle, remaining);
            item.method("_TickEndTimeDisplay", 1).invoke(tick);
          });
        };
      }
    },
    {
      name: "battle_speed_cycle",
      install() {
        const image = Il2Cpp.domain.assembly("Assembly-CSharp").image;
        const topBar = image.class("Torappu.Battle.UI.UITopBar");
        const speedLevel = image.class("Torappu.Battle.SpeedLevel");
        const clicked = topBar.method("OnSpeedSwitcherClicked", 0);
        const maxField = topBar.field("_maxSpeedLevel");
        const offset = maxField.offset;
        const count = speedLevel.field("E_NUM").value.field("value__").value;
        const address = clicked.virtualAddress;
        if (maxField.isStatic || !maxField.type.class.handle.equals(speedLevel.handle) || speedLevel.baseType?.enumValue !== Il2Cpp.Type.Enum.INT || offset <= 0 || count !== 4 || address.isNull()) {
          throw new Error(`unexpected layout ${clicked} / ${maxField} +${offset} / E_NUM ${count}`);
        }
        Interceptor.attach(address, function(args) {
          args[0].add(offset).writeS32(count);
        });
        log(`battle_speed_cycle _maxSpeedLevel +0x${offset.toString(16)} -> ${count} at ${address}`);
      }
    },
    {
      name: "act42d0_challenge_result",
      install() {
        const view = Il2Cpp.domain.assembly("Assembly-CSharp").image.class("Torappu.Activity.Act42D0.Act42D0BattleFinishView");
        const init = view.method("OnInit", 0);
        const render2 = view.method("_RenderSquadView", 0);
        view.field("m_avatar");
        view.field("m_displayState");
        render2.implementation = function() {
          const page = this;
          if (!page.field("m_avatar").value.isNull())
            page.method("_RenderSquadView", 0).invoke();
        };
        init.implementation = function() {
          const page = this;
          page.method("OnInit", 0).invoke();
          const state = page.field("m_displayState").value;
          if (!state.isNull() && state.class.name === "SquadDisplayState")
            page.method("_RenderSquadView", 0).invoke();
        };
      }
    }
  ];
  var added = [];
  var installing = false;
  function installHook(hook) {
    try {
      hook.install();
      log(`${hook.name} installed`);
    } catch (error) {
      log(`${hook.name} failed: ${error}`);
    }
  }
  function addHook(hook) {
    try {
      if (hook === null || typeof hook !== "object" || typeof hook.name !== "string" || typeof hook.install !== "function") {
        log(`addHook: invalid hook ${hook}`);
      } else if (installing) {
        Il2Cpp.perform(() => installHook(hook)).catch((error) => log(`${hook.name} failed: ${error}`));
      } else {
        added.push(hook);
      }
    } catch (error) {
      log(`addHook failed: ${error}`);
    }
  }
  globalThis.obcResident = { addHook, setFilms, log: (message) => log(String(message)) };
  function sleep(ms) {
    return new Promise((resolve) => setTimeout(resolve, ms));
  }
  async function waitForIl2Cpp() {
    for (let attempt2 = 0; attempt2 < IL2CPP_WAIT_TRIES; attempt2++) {
      if (Process.findModuleByName("libil2cpp.so") !== null) {
        const remaining = HOOK_START_MS - (Date.now() - startedAt);
        if (remaining > 0)
          await sleep(remaining);
        return true;
      }
      await sleep(100);
    }
    return false;
  }
  waitForIl2Cpp().then((found) => {
    if (!found) {
      log("libil2cpp.so not found after 60 s");
      return;
    }
    Il2Cpp.perform(() => {
      for (const hook of HOOKS)
        installHook(hook);
      for (const hook of added)
        installHook(hook);
      installing = true;
    }).catch((error) => log(`hooks: ${error}`));
  });
})();
