"""Deterministic offline transform for the reviewed wasm32 Emscripten glue."""
import hashlib
import json
import re
import tarfile
from pathlib import Path

ARCHIVE = "26bfda47ea109e9c61036e8f02626805be971ed462ea7ad22ff502438ba1d363"
WASM = "4ba86457d5d3b4fd3ca4cb88e4b0b1722b166dcebbc8f9bf5878dfa9513a9597"
HERE = Path(__file__).resolve().parent

# Use the existing typed conversion, stack and lifetime functions. No generated
# source strings. Keep Emscripten's synchronous and JSPI return paths separate.
INVOKER = """
function createJsInvoker(types, member, returns, asyncCall) {
  const stack = argsUseStackAlloc(types) && !asyncCall && !usesDestructorStack(types);
  const dynamic = usesDestructorStack(types) || (argsUseStackAlloc(types) && !stack);
  return function(name, fail, invoke, fn, destroy, result, receiver, ...conversions) {
    const start = stack ? 2 : 0;
    return function(...args) {
      const cleanup = dynamic ? [] : null;
      const sp = stack && stackSave();
      const wired = [];
      let rv;
      try {
        if (member) wired.push(receiver(cleanup, this));
        for (let i = 2; i < types.length; i++)
          wired.push(conversions[start + i - 2](cleanup, args[i - 2]));
        rv = invoke(fn, ...wired);
      } finally {
        if (stack) stackRestore(sp);
      }
      function done(value) {
        if (dynamic) destroy(cleanup);
        else {
          const offset = member ? 1 : 2;
          for (let i = offset; i < types.length; i++) {
            const dtor = types[i].destructorFunction;
            if (dtor !== null) dtor(wired[i - offset]);
          }
        }
        if (returns) return result(value);
      }
      return asyncCall ? rv.then(done) : done(rv);
    };
  };
}
"""
EMVAL = """
var invokerFunction = function(handle, methodName, destructorsRef, ptr) {
  const target = kind === 3 ? null : Emval.toValue(handle);
  const method = kind === 1 ? target[getStringOrSymbol(methodName)] : null;
  const args = argFromPtr.map((read, i) => read(ptr + 8*i));
  let rv;
  switch (kind) {
    case 0: rv = target(...args); break;
    case 1: rv = Reflect.apply(method, target, args); break;
    case 2: rv = new target(...args); break;
    case 3: rv = args.at(-1); break;
    default: throw Error("Unsupported Emval call");
  }
  if (!retType.isVoid) return emval_returnValue(toReturnWire, destructorsRef, rv);
};
"""


def assets():
    path = HERE.parent / ".cache/vtk.tar.gz"
    if hashlib.sha256(path.read_bytes()).hexdigest() != ARCHIVE:
        raise ValueError("Unrecognized VTK distribution")
    with tarfile.open(path) as archive:
        methods = {}
        for entry in archive:
            if re.fullmatch(r"types/vtk[\w]+[.]json", entry.name):
                meta = json.load(archive.extractfile(entry))
                methods[Path(entry.name).stem] = dict(
                    inherits=meta.get("inherits"),
                    methods={name: bool(spec.get("maySuspend")) for name, spec in meta.get("methods", {}).items()})
        glue = archive.extractfile("./vtkWebAssembly.mjs").read().decode()
        wasm = archive.extractfile("./vtkWebAssembly.wasm").read()
    if hashlib.sha256(wasm).hexdigest() != WASM:
        raise ValueError("Wasm checksum mismatch")
    glue = glue[:glue.index("function createJsInvoker(")] + INVOKER + glue[glue.index("function craftInvokerFunction("):]
    start = glue.index("var captures=", glue.index("_emval_create_invoker:function"))
    glue = glue[:start] + EMVAL + glue[glue.index("var functionName=", start):]
    # Expose the same canvas registry as Kitware's tar loader. OffscreenCanvas
    # has no parent element. The client sends measured backing sizes instead.
    glue = glue.replace("var specialHTMLTargets=[", "var specialHTMLTargets=Module.specialHTMLTargets=[")
    start = glue.index("var VTKCanvas=")
    glue = glue[:start] + """
    var VTKCanvas = {
      initializeCanvasElement() {},
      getParentElementBoundingRectSize(target) {
        const canvas = findCanvasEventTarget(target);
        const ptr = _malloc(8);
        HEAP32.set([canvas.width, canvas.height], ptr >>> 2);
        return ptr;
      }
    };
    """ + glue[glue.index("function setValue(", start):]
    if re.search(r"\b(?:eval|Function)\s*\(", glue):
        raise ValueError("Dynamic execution remains in VTK loader")
    return {"/vtk-methods.json": json.dumps(methods).encode(), "/vtkWebAssembly.mjs": glue.encode(), "/vtkWebAssembly.wasm": wasm}
