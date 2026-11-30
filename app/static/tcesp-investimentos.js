"use strict";
const el=id=>document.getElementById(id);
const brl=new Intl.NumberFormat("pt-BR",{minimumFractionDigits:2,maximumFractionDigits:2});
const typeLabels={regiao_administrativa:"Regiões Administrativas",regiao_governo:"Regiões de Governo",regiao_metropolitana:"Regiões Metropolitanas",aglomeracao_urbana:"Aglomerações Urbanas"};
let current=null,territorial=false,municipalities=[];
function clearNode(node){while(node.firstChild)node.removeChild(node.firstChild)}
function status(message,error=false){el("status").textContent=message;el("status").className=error?"error":""}
function normalize(value){return String(value??"").normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLocaleLowerCase("pt-BR").trim()}
function universeType(u){const id=u.universo_id||"";if(id.startsWith("RA_"))return "regiao_administrativa";if(id.startsWith("RG_"))return "regiao_governo";if(id.startsWith("RM_"))return "regiao_metropolitana";if(id.startsWith("AU_"))return "aglomeracao_urbana";return u.tipo}
function setStages(data){const names=Array.from(new Set([...data.programas,...data.acoes].map(r=>r.estagio))).sort();clearNode(el("estagio"));for(const name of names){const option=document.createElement("option");option.value=name;option.textContent=name;el("estagio").appendChild(option)}el("estagio").value=names.includes("valor liquidado")?"valor liquidado":names[0]||""}
function aggregate(data,stage,level,filter){
 const out=new Map(),words=normalize(filter);
 for(const r of data[level]){
  if(r.estagio!==stage||!normalize([r.ds_programa,r.ds_acao||""].join(" ")).includes(words))continue;
  const city=territorial?`${r.municipio} (${r.codigo_ibge})`:"";
  const label=[city,r.orgao,r.cd_programa,r.ds_programa,level==="acoes"?r.cd_acao:"",level==="acoes"?r.ds_acao:""];
  const key=JSON.stringify(label),old=out.get(key);
  if(!Number.isSafeInteger(r.valor_centavos))throw Error("Valor fora do intervalo seguro");
  const cents=(old?.cents||0)+r.valor_centavos;if(!Number.isSafeInteger(cents))throw Error("Total excede precisão segura");
  out.set(key,{label,cents});
 }
 return [...out.values()].sort((a,b)=>b.cents-a.cents);
}
function render(){
 if(!current)return;
 const selected=el("estagio").value,rows=aggregate(current,selected,el("nivel").value,el("filtro").value.trim()),body=el("resultado");clearNode(body);let total=0;
 for(const entry of rows){const tr=document.createElement("tr"),cells=entry.label;
  const texts=[cells[0],cells[1],cells[2]+" — "+cells[3],cells[5]?cells[4]+" — "+cells[5]:"—",brl.format(entry.cents/100)];
  for(const txt of texts){const td=document.createElement("td");td.textContent=txt||"—";tr.appendChild(td)}body.appendChild(tr);total+=entry.cents;
 }
 el("total").textContent=`${rows.length} registros agregados • R$ ${brl.format(total/100)} • ${selected}`;status("Consulta concluída.");
}
async function fetchJSON(path){const response=await fetch(path,{cache:"no-store"});if(!response.ok)throw Error(`HTTP ${response.status}`);return response.json()}
async function loadCatalogs(){
 const [places,universes]=await Promise.all([fetchJSON("./data/api/v2/catalog/municipalities.json"),fetchJSON("./data/api/v2/catalog/universes.json")]);
 municipalities=Array.isArray(places)?places:places.municipalities;
 const list=el("municipios");clearNode(list);for(const m of municipalities){const option=document.createElement("option");option.value=`${m.nome} — ${m.codigo_ibge}`;option.label=option.value;list.appendChild(option)}
 const selector=el("universo"),groups=new Map();for(const [type,label] of Object.entries(typeLabels)){const group=document.createElement("optgroup");group.label=label;groups.set(type,group)}
 for(const u of universes){const type=universeType(u);if(!groups.has(type))continue;const option=document.createElement("option");option.value=u.universo_id;option.textContent=`${u.nome} (${u.member_count})`;groups.get(type).appendChild(option)}
 for(const group of groups.values())if(group.children.length)selector.appendChild(group);
}
function resolveMunicipality(query){const q=normalize(query),codeMatch=String(query).match(/(?:—|-)\s*(\d{7})\s*$/);if(codeMatch)return municipalities.find(m=>String(m.codigo_ibge)===codeMatch[1]);if(/^\d{7}$/.test(q))return municipalities.find(m=>String(m.codigo_ibge)===q);const matches=municipalities.filter(m=>normalize(m.nome)===q);return matches.length===1?matches[0]:null}
async function load(){
 const year=el("ano").value,universe=el("universo").value;territorial=universe!=="municipio";el("campo-municipio").hidden=territorial;status("Consultando dados auditados...");current=null;clearNode(el("resultado"));el("cobertura").textContent="";
 try{
  let data;
  if(territorial){data=await fetchJSON(`./data/api/v2/tcesp/${year}/universes/${encodeURIComponent(universe)}.json`);if(data.universe?.universo_id!==universe||!Array.isArray(data.programas)||!Array.isArray(data.acoes))throw Error("Contrato territorial incompatível");
   const excluded=(data.excluded_members||[]).map(m=>`${m.nome} (${m.codigo_ibge})`).join(", ");
   el("cobertura").textContent=`Cobertura TCESP: ${data.members_observed} de ${data.expected_member_count} municípios do universo (${data.tcesp_member_count} integrantes com dados na base).${excluded?` Sem dados nesta extração: ${excluded}.`:""}`;
  }else{const place=resolveMunicipality(el("municipio").value);if(!place){throw Error("Informe o nome exato ou código IBGE de um município paulista. Se houver nomes iguais, use o código.")};if(String(place.codigo_ibge)==="3550308")throw Error("São Paulo capital não consta nesta extração do TCESP; os dados do TCM-SP ainda não estão integrados nesta consulta.");data=await fetchJSON(`./data/api/v2/tcesp/${year}/municipios/${place.codigo_ibge}.json`);if(String(data.codigo_ibge)!==String(place.codigo_ibge)||data.ano!==Number(year)||!Array.isArray(data.programas)||!Array.isArray(data.acoes))throw Error("Contrato municipal incompatível");el("cobertura").textContent=`Município: ${place.nome} (${place.codigo_ibge}).`}
  current=data;setStages(data);render();
 }catch(err){status(`Dados não disponíveis ou inválidos: ${err.message}`,true)}
}
el("consultar").addEventListener("click",load);el("universo").addEventListener("change",load);
for(const key of ["estagio","nivel"])el(key).addEventListener("change",render);el("filtro").addEventListener("input",render);
loadCatalogs().then(load).catch(err=>status(`Catálogos territoriais indisponíveis: ${err.message}`,true));
