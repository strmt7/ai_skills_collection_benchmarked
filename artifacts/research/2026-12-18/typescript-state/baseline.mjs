import {readFileSync, writeFileSync, mkdirSync} from "node:fs";
import {join} from "node:path";
import {buildSync} from "esbuild";
import assert from "node:assert/strict";
const root = process.argv[2];
const render = (skill, name, params) => {
 let code = readFileSync(join(root,skill,"assets",name),"utf8");
 for(const [key,value] of Object.entries(params))code = code.replaceAll("{{"+key+"}}",value);
 assert(!code.includes("{{Node"));
 return code;
};
mkdirSync('prior',{recursive:true});
const p={NodeName:"TaskNode",NodeData:"TaskNodeData",nodeType:"task"};
for(const [file,out] of [['template.tsx','node.tsx'],['types.template.ts','types.ts']]){
 const code=render('react-flow-node-ts',file,p);
 writeFileSync("prior/"+out,code.replaceAll("@/types","./types").replaceAll("@/store","./store").replaceAll("@/utils/utils","./utils"));
}
writeFileSync("prior/store.ts",`type Canvas={canvasMode:string;updateNode:(id:string,data:{title:string})=>void};
export declare const useAppStore:<T>(s:(state:Canvas)=>T)=>T;`);
writeFileSync("prior/utils.ts","export declare const cn:(...names:string[])=>string;");
const store=render("zustand-store-ts","template.ts",{StoreName:"Task",description:"tasks"});
writeFileSync("prior/tasks.ts",store);
const load='const items: unknown[] = []; // Replace with actual fetch';
assert(store.includes(load));
writeFileSync('prior/loading.ts','declare const fetchItems:()=>Promise<unknown[]>;\n'+store.replace(load,'const items = await fetchItems();'));
buildSync({entryPoints:['prior/loading.ts'],platform:'node',bundle:true,format:'esm',outfile:'prior/store.mjs'});
const {useTaskStore:s}=await import('./prior/store.mjs');
const state=s.getState;
const pending=[];
globalThis.fetchItems=()=>new Promise(resolve=>pending.push(resolve));
const a=state().loadItems(), b=state().loadItems();
pending[1]([{id:'new'}]);await b;
pending[0]([{id:'old'}]);await a;
const late=state().items[0].id;
const c=state().loadItems();state().reset();pending[2]([{id:'revived'}]);await c;
const reset=state().items.length;
state().addItem(null);
let removal;
try {state().removeItem('missing');removal='ok';}catch(error){removal=error.name;}
console.log(JSON.stringify({late,reset,removal}));
