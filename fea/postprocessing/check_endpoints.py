"""Rebuild the J and H endpoint estimates without Ansys. Requires NumPy."""
from pathlib import Path
import numpy as np
p=Path(__file__).resolve().parent
nodes=np.genfromtxt(p/'gb_nodes.csv',delimiter=',',skip_header=1)
ids=nodes[:,0].astype(int);x=nodes[:,1:4]*1000.
assert len(x)==40857
axis=np.array([0.,.5815,.8136]);axis/=np.linalg.norm(axis)
projection=np.array([[1.,0.,0.],[0.,axis[2],-axis[1]]])
origin=np.array([.04,-18.08,-35.22])
s=(x-origin)@axis
slabs=[np.flatnonzero(np.floor(s)==k) for k in range(-41,52)]
def volume(U):
    points=(x+U)@projection.T
    uz=U@axis
    spacing=1+np.gradient([uz[m].mean() for m in slabs])
    areas=[]
    for m in slabs:
        xy=points[m]
        a,b=(xy-xy.mean(axis=0)).T
        bins=np.floor((np.arctan2(b,a)+np.pi)*(48/(2*np.pi))).astype(int)%48
        r2=np.full(48,np.inf)
        np.minimum.at(r2,bins,a*a+b*b)
        areas.append(np.pi/48*r2[np.isfinite(r2)].sum())
    return np.dot(spacing,areas)/1000.
V=volume(np.zeros_like(x))
assert np.isclose(V,47.648809405,rtol=0,atol=1.e-7)
for case,ref in [('J',3.872244005),('H',4.367925589)]:
    data=np.load(p/(case+'35.npz'),allow_pickle=False)
    ix=np.searchsorted(data['node_ids'],ids)
    assert np.array_equal(data['node_ids'][ix],ids)
    d=data['displacement_mm']
    end=volume(d[ix])
    print(f'{case}    V0 {V:.6f} mL    V35 {end:.6f} mL    change {V-end:.6f} mL    reduction {100*(V-end)/V:.4f}%')
    assert abs((V-end)-ref)<1e-7
    if case=='J':
        peak=np.linalg.norm(d,axis=1).max()
        assert abs(peak-4.8951719642)<1e-7
        print(f'Maximum displacement of J at 35 kPa  {peak:.6f} mm')
print('Both saved endpoints verified.')
