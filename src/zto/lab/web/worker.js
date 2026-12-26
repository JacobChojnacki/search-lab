/* Runs the unmodified Python package inside the browser. Used by the hosted page only; `zto lab` talks to a server. */
import { loadPyodide } from "./py/pyodide.mjs";
const say = status => postMessage({ status });
try {
  say("Loading Python (about 11 MB, once)");
  // the Python files and the interpreter download at the same time: the files are only needed once it starts
  const files = Promise.all(["py/stdlib.json", "py/zto.json"].map(async f => (await fetch(f)).json()));
  const write = (FS, root, files) => { for (const { path, text } of files) { FS.mkdirTree(`${root}/${path}`.replace(/\/[^/]*$/, "")); FS.writeFile(`${root}/${path}`, text); } };
  const python = await loadPyodide({
    indexURL: new URL("./py/", self.location.href).href,
    stdLibURL: URL.createObjectURL(new Blob([])), // the standard library arrives as plain source files instead
    env: { HOME: "/home/pyodide", PYTHONPATH: "/lib/python3.14" },
    fsInit: async FS => { const [library, source] = await files; write(FS, "/lib/python3.14", library); write(FS, "/home/pyodide", source); },
  });
  say("Starting the solvers");
  const handle = python.runPython("from zto.lab.api import handle; handle");
  onmessage = ({ data }) => postMessage({ id: data.id, answer: handle(data.ask) });
  postMessage({ ready: true });
} catch (error) { postMessage({ failed: String(error.message || error) }); }
