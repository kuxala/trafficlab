// One evening-peak run → one JSON summary line. Usage: node probe3.cjs <sim.js> <cityDir> <city> <count>
const fs=require('fs'),vm=require('vm');
const [simPath,dir,city,countArg]=process.argv.slice(2), count=+countArg;
const edges=JSON.parse(fs.readFileSync(dir+'/network.json')), zones=JSON.parse(fs.readFileSync(dir+'/zones.json'));
let last;const ctx={postMessage:m=>{last=m},Math,Float32Array,Float64Array,Int32Array,Int16Array,Uint16Array,Uint8Array,Set,Map,Array,console};
vm.createContext(ctx);vm.runInContext(fs.readFileSync(simPath,'utf8'),ctx);
ctx.onmessage({data:{type:'init',edges,zones,cfg:{count,adoption:50,intensity:1}}});
const cap=edges.map(e=>Math.max(3,e.length*e.lanes/7.5)), laneKm=edges.reduce((s,e)=>s+e.length*e.lanes/1000,0);
const peak=[{road:0,red:0,redAt:0},{road:0,red:0,redAt:0}]; let onset=null;
for(let min=5;min<=120;min+=5){
  ctx.onmessage({data:{type:'tick',steps:150}});
  if(last.type==='error'){console.error(last);process.exit(1)}
  last.arms.forEach((a,k)=>{let red=0;for(let i=0;i<edges.length;i++)if(a.occ[i]/cap[i]>.7)red++;
    if(a.active>peak[k].road)peak[k].road=a.active; if(red>peak[k].red){peak[k].red=red;peak[k].redAt=min}
    if(k===0&&onset===null&&red/edges.length>0.05)onset=min});
}
const arm=(a,k)=>({done:a.done,unfinished:count-a.done,meanMin:a.mean&&+(a.mean/60).toFixed(1),waitMin:+(a.wait/60).toFixed(1),
  teleports:a.teleports,peakRoad:peak[k].road,peakRed:peak[k].red,peakRedShare:+(peak[k].red/edges.length*100).toFixed(1),peakRedAt:peak[k].redAt});
console.log(JSON.stringify({city,count,segments:edges.length,laneKm:Math.round(laneKm),carsPerLaneKm:+(count/laneKm).toFixed(1),
  jamOnsetMin:onset,conv:arm(last.arms[0],0),coord:arm(last.arms[1],1),pairedPct:last.paired.value&&+last.paired.value.toFixed(1),pairedN:last.paired.n}));
