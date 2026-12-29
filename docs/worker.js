"use strict";
// Python runs in the browser's dedicated worker; no supplier data is sent anywhere.
const INDEX="https://cdn.jsdelivr.net/pyodide/v314.0.8/full/";
let runtime;
let initialized;
async function initialize(){
 if(initialized)return initialized;
 initialized=(async()=>{
   postMessage({type:"status",text:"Loading Python runtime (first use may take a minute)…"});
   const {loadPyodide}=await import(INDEX+"pyodide.mjs");
   runtime=await loadPyodide({indexURL:INDEX});
   postMessage({type:"status",text:"Loading PDF and Excel parsers…"});
   await runtime.loadPackage("micropip");
   await runtime.runPythonAsync("import micropip\nawait micropip.install(['openpyxl==3.1.5','pypdf==6.21.4'])");
   const src=await fetch("assets/core.py?v=2.1");
   if(!src.ok)throw Error("Cannot load processing engine");
   await runtime.runPythonAsync(await src.text());
   await runtime.runPythonAsync("import base64\nimport json");
 })().catch(e=>{initialized=undefined;throw e;});
 return initialized;
}
self.onmessage=async({data})=>{
 try{
  await initialize();
  if(data.type==="analyze"){
   postMessage({type:"status",text:"Parsing files, validating quotes and comparing prices locally…"});
   runtime.globals.set("_payload",JSON.stringify(data.documents));
   try{
    const json=await runtime.runPythonAsync("json.dumps(analyze([(d['filename'],base64.b64decode(d['content_base64']),d['supplier'],d['currency']) for d in json.loads(_payload)]),ensure_ascii=False)");
    postMessage({type:"report",report:JSON.parse(json)});
   }finally{runtime.globals.delete("_payload");}
  }else if(data.type==="export"){
   runtime.globals.set("_report",JSON.stringify(data.report));
   try{
    const encoded=await runtime.runPythonAsync("base64.b64encode(workbook(json.loads(_report))).decode('ascii')");
    postMessage({type:"export",content:encoded});
   }finally{runtime.globals.delete("_report");}
  }
 }catch(e){postMessage({type:"error",text:String(e).slice(0,600)})}
};
