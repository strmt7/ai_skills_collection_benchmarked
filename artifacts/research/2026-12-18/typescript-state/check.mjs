import {buildSync} from "esbuild";
import assert from "node:assert/strict";
import {readFileSync, writeFileSync} from "node:fs";

buildSync({entryPoints:["tasks.ts"],platform:"node",bundle:true,format:"esm",outfile:"tasks.mjs"});
const {createTaskStore}=await import("./tasks.mjs");
const pending=[];
const store=createTaskStore(signal=>new Promise((resolve,reject)=>pending.push({resolve,reject,signal})));
const state=store.getState;
const task=id=>({id,title:"work"});
const selection=[];
const unsubscribe=store.subscribe(s=>s.selectedId,id=>selection.push(id));
const old=state().load(), fresh=state().load();
assert(pending[0].signal.aborted);
pending[1].resolve([task("new")]);await fresh;
pending[0].resolve([task("old")]);await old;
assert.deepEqual(state().items,[task("new")]);
state().select("new");
state().select("missing");
const attempt=state().load(),current=state().load();
pending[2].reject(Error("late"));await attempt;
assert(state().isLoading && !state().error);
pending[3].resolve([task("new"),task("new")]);await current;
assert(state().error && !state().isLoading);
assert.deepEqual(state().items,[task("new")]);
const removal=state().load();
state().remove("new");pending[4].resolve([task("new")]);await removal;
assert.deepEqual(selection,["new",null]);unsubscribe();
assert.deepEqual(state().items,[]);
const reset=state().load();
state().reset();pending[5].resolve([task("revived")]);await reset;
assert.deepEqual(state().items,[]);
for(const value of [null,[null],[{id:"bad"}],[task(" ")]]){
 const next=state().load();pending.at(-1).resolve(value);await next;
 assert(state().error && !state().isLoading && !state().items.length);
}
const last=state().load();pending.at(-1).resolve([task("other")]);await last;
state().select("other");
assert.deepEqual(selection,["new",null]);
const independent=createTaskStore(async()=>[]);
assert.equal(independent.getState().selectedId,null);
console.log("store passed");
const entry=`import {createRoot} from "react-dom/client";
import {ReactFlow,useNodesState} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import {nodeTypes} from "./TaskNode";
function App(){
 const [nodes,setNodes,onNodesChange]=useNodesState([{id:"a",type:"task",position:{x:120,y:110},data:{title:"Alpha",editable:true}},
 {id:"b",type:"task",position:{x:120,y:300},data:{title:"Beta",editable:false}}]);
 return <><ReactFlow nodes={nodes} onNodesChange={onNodesChange} nodeTypes={nodeTypes}/><output>{JSON.stringify(nodes)}</output></>;
}
createRoot(document.getElementById("root")).render(<App/>);`;
buildSync({stdin:{contents:entry,resolveDir:process.cwd(),loader:"tsx"},jsx:"automatic",bundle:true,outfile:"canvas.js",define:{"process.env.NODE_ENV":'"production"'}});
writeFileSync("index.html",'<link rel="stylesheet" href="canvas.css"><div id="root" style="height:600px;width:850px"></div><script src="canvas.js"></script>');
