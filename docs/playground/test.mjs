import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {runInNewContext} from "node:vm";
const read = name => readFileSync(new URL(name, import.meta.url), "utf8");
const data = JSON.parse(read("results.json"));
const html = read("index.html");
const embedded = html.match(/<script type="application\/json" id="native-results">([\s\S]*?)<\/script>/)[1];
assert.deepEqual(JSON.parse(embedded), data);
assert.equal(data.length, 7);
assert.equal(new Set(data.map(r=>r["حالة"])).size,5);
assert.deepEqual(data[3]["تأييد"],[5]);
assert.deepEqual(data[3]["نفي"],[6]);
assert.equal(data[3]["البرهان"].length,6);
function element(){
  return {textContent:"",value:"",dataset:{},children:[],events:{},
    append(...children){this.children.push(...children)},replaceChildren(){this.children=[]},
    addEventListener(name,fn){this.events[name]=fn},focus(){this.focused=true},select(){this.selected=true}};
}
const nodes = new Map();
const get = id => {
  if(!nodes.has(id)) nodes.set(id,element());
  return nodes.get(id);
};
get("native-results").textContent=embedded;
const location = new URL("https://example.test/Burhan-DB/playground/#case=4");
const window = element();
let copied="";
const navigator={clipboard:{async writeText(value){copied=value}}};
runInNewContext(read("viewer.js"),{document:{getElementById:get,createElement:element},URL,location,window,navigator});
for(let i=0;i<7;i++){
  location.hash="case="+(i+1);
  window.events.hashchange();
  assert.equal(get("state").textContent,data[i]["حالة"]);
  assert.deepEqual(JSON.parse(get("raw").textContent),data[i]);
  assert.equal(get("count").textContent,String(data[i]["البرهان"].length));
  assert.equal(new URL(get("share-url").value).hash,location.hash);
}
location.hash="case=999";window.events.hashchange();
assert.equal(get("case").value,"4");
get("case").value="2";get("case").events.change();
assert.equal(location.hash,"#case=2");
await get("copy").events.click();assert.equal(copied,get("share-url").value);
navigator.clipboard.writeText=async()=>{throw Error("denied")};
await get("copy").events.click();assert.equal(get("share-url").selected,true);
console.log("PASS: seven native answers, five states, conflict IDs, navigation and clipboard fallback (DOM harness; not a browser).");
