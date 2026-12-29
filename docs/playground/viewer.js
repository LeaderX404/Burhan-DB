"use strict";
(() => {
  const data = JSON.parse(document.getElementById("native-results").textContent);
  const get=id=>document.getElementById(id);
  const select=get("case");
  const labels={"مجهول":"unknown","معلّق":"pending","صحيح":"supported","متناقض":"conflict","باطل":"refuted"};
  function indexFromHash(hash) {
    const match=/^#case=([1-7])$/u.exec(hash);
    return match ? Number(match[1])-1 : 3;
  }
  function node(tag,text,cls) {
    const el=document.createElement(tag);
    if(text!==undefined)el.textContent=String(text);
    if(cls)el.className=cls;
    return el;
  }
  function ids(values) {return values.length ? values.map(x=>"#"+x).join("، ") : "—";}
  function render(index) {
    if(!Number.isInteger(index)||index<0||index>=data.length)index=3;
    const r=data[index];
    select.value=String(index+1);
    get("state").textContent=r["حالة"];
    get("state").dataset.state=labels[r["حالة"]];
    get("subject").textContent=r["موضوع"]+" · النسخة "+r["نسخة"];
    get("support").textContent=ids(r["تأييد"]);
    get("refute").textContent=ids(r["نفي"]);
    get("pending").textContent=ids(r["معلّق"]);
    get("count").textContent=String(r["البرهان"].length);
    const list=get("nodes");
    list.replaceChildren();
    for(const proof of r["البرهان"]){
      const card=node("li",undefined,"proof");
      card.append(node("h3","#"+proof["رقم"]+" · "+proof["موضوع"]+" "+proof["إشارة"]));
      card.append(node("p","النوع: "+({O:"مشاهدة",R:"قاعدة",D:"اشتقاق"}[proof["نوع"]]||proof["نوع"])+" · المصدر: "+proof["مصدر"]));
      if(proof["قاعدة"])card.append(node("p","القاعدة #"+proof["قاعدة"]));
      if(proof["أدلة"].length)card.append(node("p","مراجع الأدلة: "+proof["أدلة"].map(i=>i ? "#"+i : "شرط ناقص").join("، ")));
      if(proof["شروط"].length)card.append(node("p","الشروط: "+proof["شروط"].map(x=>x.join(" ")).join("، ")));
      if(proof["ناقص"].length)card.append(node("p","ناقص: "+proof["ناقص"].map(x=>x.join(" ")).join("، "),"missing"));
      list.append(card);
    }
    if(!r["البرهان"].length)list.append(node("li","لم يُرجع المحرك عقد برهان لهذه الحالة."));
    get("raw").textContent=JSON.stringify(r,null,2);
    const link=new URL(location.href);link.search="";link.hash="case="+(index+1);
    get("share-url").value=link.href;
  }
  select.addEventListener("change",()=>{const i=Number(select.value)-1;if(!Number.isInteger(i)||i<0||i>=data.length)return;location.hash="case="+(i+1);render(i);});
  window.addEventListener("hashchange",()=>render(indexFromHash(location.hash)));
  get("copy").addEventListener("click",async()=>{
    const field=get("share-url");
    try{await navigator.clipboard.writeText(field.value);get("status").textContent="نُسخ رابط الحالة.";}
    catch{field.focus();field.select();get("status").textContent="انسخ الرابط المحدد.";}
  });
  render(indexFromHash(location.hash));
})();
