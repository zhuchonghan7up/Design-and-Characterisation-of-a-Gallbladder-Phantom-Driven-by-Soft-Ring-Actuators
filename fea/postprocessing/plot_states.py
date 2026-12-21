"""Orthographic plots from the actual SYS-9 reference grid and accepted nodal displacement vectors.
Run from this folder with Python, NumPy and Pillow. No solver or GUI is called.
"""
from pathlib import Path
import sys,re
import numpy as np
from PIL import Image,ImageDraw,ImageFont
root=Path(__file__).resolve().parent
dest=Path(sys.argv[1]) if len(sys.argv)>1 else root
dest.mkdir(parents=True,exist_ok=True)
inp=root.parent/'inputs/simultaneous_repeat/ds.dat'
a=inp.read_text(encoding='ascii',errors='replace').replace('\r','')
node=a.split('(1i9,3e20.9e3)\n')[1].split('\n-1')[0]
tab=np.fromstring(node,sep=' ').reshape(-1,4)
assert tab.shape==(162133,4)
XYZ=np.full((int(tab[:,0].max()+1),3),np.nan);XYZ[tab[:,0].astype(int)]=tab[:,1:]
z=np.load(root/'J35.npz')
ids=z['node_ids']
U=np.full_like(XYZ,np.nan)
U[ids]=z['displacement_mm']
umag=np.linalg.norm(U,axis=1)
assert abs(np.nanmax(umag)-4.8951719642)<1e-7
# Extract triangular boundary faces, retaining the midside nodes of SOLID187.
tris=[];n=0
for b in a.split('Elements for Body ')[1:]:
 if not re.search(r'^et,\d+,187$',b[:200],re.M):continue
 el=b.split('eblock,21,COMPACT,,')[1].splitlines()
 e=np.fromstring(' '.join(el[2:2+int(el[0])]),sep=' ',dtype=int).reshape(-1,11)[:,1:]
 n+=len(e)
 faces=e[:,[[0,2,1,6,5,4],[0,1,3,4,8,7],[1,2,3,5,9,8],[2,0,3,6,7,9]]].reshape(-1,6)
 keys=np.sort(faces[:,:3],axis=1)
 _,idx,cnt=np.unique(keys,axis=0,return_counts=True,return_index=True)
 assert cnt.max()==2
 g=faces[idx[cnt==1]]
 tri=g[:,[[0,3,5],[3,1,4],[5,4,2],[3,4,5]]].reshape(-1,3)
 tris.append(tri)
assert n==75986 and len(tris)==5
F=np.concatenate(tris)
assert np.isfinite(U[F]).all()
rad=np.array([0.,.5815,.8136]);rad/=np.linalg.norm(rad)
P=np.array([rad,[0,rad[2],-rad[1]],[1,0,0]])
reference=XYZ@P.T
loaded=(XYZ+U)@P.T
lo=np.minimum(np.nanmin(reference[ids,:2],axis=0),np.nanmin(loaded[ids,:2],axis=0))
hi=np.maximum(np.nanmax(reference[ids,:2],axis=0),np.nanmax(loaded[ids,:2],axis=0))
print('Solid mesh',n,'surface triangles',len(F),'maximum displacement',np.nanmax(umag),flush=True)
scale=46
wh=np.ceil(((hi-lo)*scale+140)/4).astype(int)*4
w,h=wh
mid=(lo+hi)/2
lut=np.array([[17,35,133],[16,80,199],[10,146,221],[24,196,195],[34,180,116],[124,198,74],[222,214,44],[254,171,39],[249,108,28],[217,49,34],[153,8,23]],float)
def norm(v):
 return v/np.maximum(np.linalg.norm(v,axis=1,keepdims=True),1.e-12)
def shade(X,t):
 # Depth buffer, interpolated nodal normals and linear interpolation within each subtriangle.
 v=X.copy();v[:,:2]=(v[:,:2]-mid)*scale+wh/2
 tri=X[F]
 fn=np.linalg.det(P)*np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
 # Confirm outward orientation for the external wall and each tube
 for block in tris:
  a,b,c=X[block].transpose(1,0,2)
  assert np.linalg.det(P)*(a*np.cross(b,c)).sum()>0
 nn=np.zeros_like(X)
 for k in range(3):np.add.at(nn,F[:,k],fn)
 N=norm(nn)
 light=norm(np.array([[-.36,-.64,.9]]))[0]
 hl=norm(np.array([light+[0,0,1.0]]))[0]
 diffuse=np.clip(N@light,0,1)
 specular=np.clip(N@hl,0,1)**28
 if t:
  base=np.stack([np.interp(umag,np.linspace(0,5,11),col)for col in lut.T],axis=1)
  color=base
 else:
  base=np.tile([151.,179.,198.],(len(v),1))
  base[np.unique(tris[0])]=[177.,187.,192.]
  color=base*(.54+.51*diffuse[:,None])+28*specular[:,None]
 dep=np.full((h*w,),-1e4,np.float32)
 pixels=np.full((h*w,3),255,np.uint8)
 keep=F[fn[:,2]>0]
 xy=v[keep,:2]
 low=np.ceil(xy.min(1)).astype(int); high=np.floor(xy.max(1)).astype(int)
 sizes=high-low+1; area=sizes[:,0]*sizes[:,1]
 end=np.cumsum(area);beg=end-area
 start=0
 while start<len(keep):
  stop=min(len(keep),1+np.searchsorted(end,beg[start]+370000))
  k=np.repeat(np.arange(start,stop),area[start:stop])
  j=np.arange(beg[start],end[stop-1])-beg[k]
  x=low[k,0]+j%sizes[k,0]; y=low[k,1]+j//sizes[k,0]
  pp=xy[start:stop];ab=pp[:,1]-pp[:,0];ac=pp[:,2]-pp[:,0]
  det=ab[:,0]*ac[:,1]-ab[:,1]*ac[:,0]
  r=k-start
  px=x-pp[r,0,0];py=y-pp[r,0,1]
  beta=(px*ac[r,1]-py*ac[r,0])/det[r];gamma=(py*ab[r,0]-px*ab[r,1])/det[r]
  m=(beta>=-1e-7)&(gamma>=-1e-7)&(beta+gamma<=1+1.e-7)
  ij=y[m]*w+x[m]
  weights=np.column_stack((1-beta[m]-gamma[m],beta[m],gamma[m]))
  nodes=keep[k[m]]
  z=np.einsum('ij,ij->i',weights,v[nodes,2]).astype(np.float32)
  np.maximum.at(dep,ij,z)
  show=z==dep[ij]
  col=np.einsum('ij,ijk->ik',weights[show],color[nodes[show]])
  pixels[ij[show]]=np.clip(col,0,255).astype(np.uint8)
  start=stop
 im=Image.fromarray(pixels.reshape(h,w,3)).resize((w//2,h//2),Image.Resampling.LANCZOS)
 return im
imgs=[]
for num,coord in enumerate((reference,loaded)):
 im=shade(coord,num)
 name=['SYS9_0kPa','SYS9_35kPa'][num]
 im.save(dest/(name+'.png'),dpi=(450,450))
 imgs.append(im)
 print(name,im.size,flush=True)
def font(s):
 for f in ['C:/Windows/Fonts/arial.ttf','DejaVuSans.ttf','/System/Library/Fonts/Helvetica.ttc']:
  try:return ImageFont.truetype(f,s)
  except OSError:pass
 return ImageFont.load_default()
W=w//2;H=h//2
pic=Image.new('RGB',(2*W+140,H+330),'white')
q=ImageDraw.Draw(pic)
for i,(im,title) in enumerate(zip(imgs,['(c) Undeformed model, 0 kPa','(d) Simultaneous actuation, 35 kPa'])):
 x=30+(W+80)*i
 pic.paste(im,(x,0))
 q.text((x+W//2,H+50),title,font=font(86),anchor='mm',fill='#1C252D')
startx=pic.width//2-70;starty=H+170;width=int(W*.68)
for k in range(width+1):
 c=tuple(int(np.interp(k,np.linspace(0,width,11),col)) for col in lut.T)
 q.line((startx+k,starty,startx+k,starty+42),fill=c,width=1)
for i in range(6):
 xx=startx+int(i*width/5)
 q.line((xx,starty+45,xx,starty+57),fill='#273745',width=3)
 q.text((xx,starty+94),str(i),anchor='mm',font=font(72),fill='#163246')
q.text((startx-48,starty+21),'Total displacement (mm)',font=font(75),anchor='rm',fill='#163246')
q.text((startx+width+80,starty+21),'Max. 4.90',font=font(75),anchor='lm',fill='#163246')
x0=100;y0=starty+21
q.line((x0,y0,x0+10*scale//2,y0),width=8,fill='#273745')
for x in (x0,x0+10*scale//2):q.line((x,y0-16,x,y0+16),width=5,fill='#273745')
q.text((x0+10*scale//2+40,y0),'10 mm',anchor='lm',font=font(74),fill='#163246')
pic.save(dest/'SYS9_pair.png',dpi=(600,600))
pic.thumbnail((1350,820))
pic.save(dest/'SYS9_preview.png')
