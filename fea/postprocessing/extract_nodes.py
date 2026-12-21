"""Read accepted sets using local Ansys 2026 R1 DPF, SI-independent NMM results.
Usage: python extract_nodes.py path-to-dp0 [output-folder] . No solver is launched.
"""
from pathlib import Path
import sys, os, time
import numpy as np
root=Path(sys.argv[1])
out=Path(sys.argv[2]) if len(sys.argv)>2 else Path(__file__).resolve().parent
out.mkdir(exist_ok=True,parents=True)
os.environ.setdefault('MPLCONFIGDIR',str(out.resolve()))
os.environ['MPLBACKEND']='Agg'
ar=Path(os.environ['AWP_ROOT261'])
sys.path.insert(0,str(ar/'commonfiles/CPython/3_10/winx64/Release/Ansys/PyDPF'))
import ansys.dpf.core as dpf
sv=dpf.start_local_server(ansys_path=str(ar),config=dpf.AvailableServerConfigs.InProcessServer)
print('DPF client and engine',dpf.__version__,sv.version)
for label,idx,tot in [('J',9,41),('H',11,60)]:
    path=root/f'SYS-{idx}/MECH/file.rst'
    m=dpf.Model(str(path),server=sv)
    t=np.array(m.metadata.time_freq_support.time_frequencies.data).copy()
    assert len(t)==tot and np.isclose(t[-1],4) and np.all(np.diff(t)>0)
    print(label,len(t),path.stat().st_size,flush=True)
    for k in range(tot):
        fc=m.results.displacement(time_scoping=[k+1]).eval()
        field=fc[0]
        assert len(fc)==1 and field.unit=='mm'
        ids=np.array(field.scoping.ids,dtype=np.int64)
        order=ids.argsort()
        if k==0:
            node_ids=ids[order].copy()
            assert np.all(np.diff(node_ids)>0)
            arr=np.empty((tot,len(ids),3),dtype=np.float64)
        assert np.array_equal(ids[order],node_ids)
        arr[k]=np.asarray(field.data)[order]
        assert np.isfinite(arr[k]).all()
        if k%10==0 or k==tot-1:print(label,k+1,t[k],len(ids),np.linalg.norm(arr[k],axis=1).max(),flush=True)
    np.savez(out/f'{label}.npz',node_ids=node_ids,displacements=arr,times=t)
    del arr,field,fc,m
