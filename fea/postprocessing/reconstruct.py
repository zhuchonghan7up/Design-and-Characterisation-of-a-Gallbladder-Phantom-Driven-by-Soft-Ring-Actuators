"""Paired GB sensitivity study. Run in data folder with J.npz, H.npz and gb_nodes.csv.
Columns: SI lengths in gb_nodes.csv, solver displacement in mm. Each series adds unloaded state 0.
"""
import numpy as np, pandas as pd, sys
from pathlib import Path
data=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parent
out=Path(sys.argv[2]) if len(sys.argv)>2 else data
out.mkdir(parents=True,exist_ok=True)
nd=pd.read_csv(data/'gb_nodes.csv')
assert nd.id.is_unique and len(nd)==40857
X=nd[['x','y','z']].to_numpy()*1000
axis=np.array([0.,.5815,.8136]);axis/=np.linalg.norm(axis)
P=np.array([[1.,0.,0.],[0.,axis[2],-axis[1]]])
origin=np.array([.04,-18.08,-35.22])
s=(X-origin)@axis
local=np.array([[-.81,-30.35,-58.02],[-.94,-24.79,-43.41],[.01,-14.97,-31.94],[-.86,-5.71,-20.13]])
planes=(local-origin)@axis
masks=[np.flatnonzero(abs(s-p)<.6) for p in planes]
def rings(xy):
    v=[]
    for mask in masks:
        a,miss=area(xy[mask],48,False)
        assert not miss
        start=X[mask]@P.T
        diam=np.diag(xy[mask][start.argmax(0)]-xy[mask][start.argmin(0)])
        v.append([a,*diam])
    return np.array(v)
def area(pts,n,box):
    cx=(pts.max(0)+pts.min(0))/2 if box else pts.mean(0)
    x,y=(pts-cx).T
    bins=np.floor((np.arctan2(y,x)+np.pi)*(n/(2*np.pi))).astype(int)%n
    r2=np.full(n,np.inf)
    np.minimum.at(r2,bins,x*x+y*y)
    ok=np.isfinite(r2)
    return np.pi/n*r2[ok].sum(),int((~ok).sum())
def recon(xy,uz,n=48,box=False):
    # Same 93 undeformed one-millimetre slabs and handling of empty end sectors as V30.
    dz=np.array([uz[m].mean() for m in slabs])
    spacing=1.0+np.gradient(dz)
    assert min(spacing)>0
    ar,mi=np.array([area(xy[m],n,box) for m in slabs]).T
    if n==48: assert mi[6:73].sum()==0
    return ar@spacing/1000,ar,mi,spacing
def save(rows,name):
    frame=pd.DataFrame(rows)
    frame.to_csv(out/(name+'.csv'),float_format='%.12g',index=False,encoding='utf-8-sig')
    return frame
slabs=[np.flatnonzero(np.floor(s)==k) for k in range(-41,52)]
vols=[];sec=[];ends=[];checks=[];deltas=[]
zero=np.zeros_like(X)
A0=rings(X@P.T)
for name,nt in [('J',41),('H',60)]:
    with np.load(data/(name+'.npz')) as inp:
        times=inp['times'];ids=inp['node_ids'];ii=np.searchsorted(ids,nd.id.to_numpy())
        assert np.array_equal(ids[ii],nd.id.values)
        u=inp['displacements'][:,ii,:]
    assert len(times)==nt and times[-1]==4
    for k,t in enumerate(np.r_[0,times]):
        disp=zero if k==0 else u[k-1]
        xy=(X+disp)@P.T; uz=disp@axis
        V,ar,mi,spacing=recon(xy,uz)
        if k==0: V0=V
        base=dict(case=name,set_id=k,pseudo_time_s=t,pressure_kPa=t*8.75)
        vnorm=np.linalg.norm(disp,axis=1)
        vols.append(dict(**base,V_mL=V,dV_mL=V0-V,dV_pct=100*(1-V/V0),max_wall_disp_mm=vnorm.max(),
                         max_wall_disp_node=int(nd.id.iloc[vnorm.argmax()]) if k else None,empty_sectors=int(mi.sum())))
        a=rings(xy)
        for r in range(4):
            sec.append(dict(**base,ring=f'R{r+1}',area_mm2=a[r,0],area_loss_mm2=A0[r,0]-a[r,0],
                    area_loss_pct=100*(1-a[r,0]/A0[r,0]),Dx_mm=a[r,1],Dy_mm=a[r,2],
                    Dx_loss_pct=100*(1-a[r,1]/A0[r,1]),Dy_loss_pct=100*(1-a[r,2]/A0[r,2])))
        if k in (0,nt):
            for j in range(len(ar)):
                ends.append(dict(**base,z0_mm=j-40.5,area_mm2=ar[j],spacing_mm=spacing[j],
                            slab_volume_mL=ar[j]*spacing[j]/1000,missing=int(mi[j])))
            for box in [False,True]:
                for n in [36,48,72]:
                    vol,_,missing,_=recon(xy,uz,n,box)
                    checks.append(dict(**base,centre='box' if box else 'nodal_mean',sectors=n,V_mL=vol,
                                       missing=int(missing.sum()),central_missing=int(missing[6:73].sum())))
    print(name,vols[-1])
    print([round(d['area_loss_pct'],6) for d in sec[-4:]])
vv=save(vols,'volumes');aa=save(sec,'sections');save(ends,'profiles')
q=pd.DataFrame(checks)
for (ctr,n),g in q.groupby(['centre','sectors']):
    va,vj,vb,vh=g.V_mL
    assert va==vb
    deltas.append(dict(centre=ctr,sectors=n,V0_mL=va,J_dV_mL=va-vj,H_dV_mL=va-vh,
                    dV_gain_mL=vj-vh,gain_pct=100*(vj-vh)/(va-vj),
                    missing_0=int(g.missing.iloc[0]),missing_J=int(g.missing.iloc[1]),missing_H=int(g.missing.iloc[3]),
                    central_unfilled_max=int(g.central_missing.max())))
print(save(deltas,'sensitivity').to_string(index=False))
j=vv[vv.case=='J'].iloc[-1];h=vv[vv.case=='H'].iloc[-1]
print('delta mL',j.V_mL-h.V_mL,'fraction',h.dV_pct-j.dV_pct,'ratio 11.76 / H',11.76/h.dV_mL)
assert abs(j.dV_mL-3.872246928)<.001
for r in [0,5,10,15,20,25,30,35]:
    z=dict(pressure_kPa=r)
    for c in ['J','H']:
        vs=vv[vv.case==c]
        z[c+'_dV_mL']=np.interp(r,vs.pressure_kPa,vs.dV_mL)
        z[c+'_interpolated']=not np.isclose(vs.pressure_kPa,r,atol=1e-10,rtol=0).any()
    z['gain_mL']=z['H_dV_mL']-z['J_dV_mL']
    deltas.append(z)
print(save(deltas[6:],'common_pressure').to_string(index=False))
