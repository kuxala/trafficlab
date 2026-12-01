import xml.etree.ElementTree as ET,json,pathlib,sys
from pyproj import Transformer
app=pathlib.Path(__file__).resolve().parents[1]
if len(sys.argv)<2:sys.exit('usage: export_network.py <city.net.xml> [out network.json]')
r=ET.parse(sys.argv[1]).getroot(); loc=r.find('location'); ox,oy=map(float,loc.get('netOffset').split(',')); tr=Transformer.from_crs(loc.get('projParameter'),'EPSG:4326',always_xy=True)
edges=[]; ids={}
for e in r.findall('edge'):
 if e.get('function')=='internal': continue
 lanes=[l for l in e.findall('lane') if ('passenger' in l.get('allow','passenger').split() or 'private' in l.get('allow','').split()) and 'passenger' not in l.get('disallow','').split()]
 if not lanes:continue
 l=lanes[0]; points=[list(map(float,p.split(','))) for p in l.get('shape').split()]; coords=[[round(a,6),round(b,6)] for a,b in [tr.transform(x-ox,y-oy) for x,y in points]]
 ids[e.get('id')]=len(edges); edges.append(dict(id=e.get('id'),name=e.get('name','Unnamed street'),kind=e.get('type',''),length=round(float(l.get('length')),1),speed=float(l.get('speed')),lanes=len(lanes),coords=coords,next=[]))
for c in r.findall('connection'):
 a=ids.get(c.get('from')); b=ids.get(c.get('to'))
 if a is not None and b is not None and b not in edges[a]['next']:edges[a]['next'].append(b)
# largest strongly connected component: every generated trip is reachable
import sys
sys.setrecursionlimit(100000)
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
rows=[];cols=[]
for i,e in enumerate(edges):
 for j in e['next']:rows.append(i);cols.append(j)
_,labels=connected_components(csr_matrix(([1]*len(rows),(rows,cols)),shape=(len(edges),len(edges))),directed=True,connection='strong'); from collections import Counter
keep=Counter(labels).most_common(1)[0][0]; mapping={i:k for k,i in enumerate(i for i,l in enumerate(labels) if l==keep)}
out=[]
for i,k in mapping.items():
 e=edges[i]; e['next']=[mapping[j] for j in e['next'] if j in mapping];out.append(e)
path=pathlib.Path(sys.argv[2]) if len(sys.argv)>2 else app/'dist/network.json';path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(out,separators=(',',':'))); print(len(out),'directed edges',path.stat().st_size,'bytes')
