import numpy as np
from src.environment import battery,trajectory,topology,energy
from src.prediction import windows

def test_battery_boundaries():
    for e in [10,50,90]:
        for request in [-100,0,100]:
            for gap in [-100,0,100]:
                new,ch,dis,loss=battery(e,request,gap,100)
                assert 10-1e-9<=new<=90+1e-9
                assert ch*dis==0
                assert np.isclose(new,e+ch*.95/12-dis/12/.95)
                assert loss==max(0,gap-dis)
    assert battery(10,30,30,100)[2]==0
    assert battery(90,-30,-30,100)[1]==0

def test_network():
    for n in [10,20,50,100]:
        g,edges,paths,inc=topology(n,42,20)
        assert len(paths)>=2
        assert all(len(p)==len(set(p)) for p in paths)
        assert all(g.has_edge(a,b) for p in paths for a,b in zip(p,p[1:]))
        assert np.all(inc.sum(1)==[len(p)-1 for p in paths])

def test_fault_and_reproducibility():
    a=trajectory(4,100,10,1,4); b=trajectory(4,100,10,1,4)
    assert np.array_equal(a['obs'],b['obs'])
    assert np.all(a['q'][33:37]==0)
    assert np.any(a['q'][37:]>0)
    assert np.all((a['q']>=0)&(a['q']<=1))
    assert np.all(np.isfinite(a['obs']))

def test_causality():
    a=trajectory(1,100,5)['obs']; b=a.copy(); b[50:]=999
    assert np.array_equal(windows(a,10)[:41],windows(b,10)[:41])
    assert windows(a,10).shape==(90,5,10,6)

def test_energy():
    load,pv,grid=energy(1,2016,'grid'); e=50
    for gap in load-pv-grid:
        e,ch,dis,loss=battery(e,np.clip(gap,-30,30),gap,100)
        assert 10-1e-8<=e<=90+1e-8
        assert ch<=max(-gap,0) and dis<=max(gap,0)

def test_simulation_extremes(tmp_path,monkeypatch):
    import src.simulation as sim
    import pandas as pd
    monkeypatch.setattr(sim,'predict',lambda dest,x,name,w,h: np.ones(len(x)))
    original=sim.trajectory
    def perfect(*args,**kwargs):
        tr=original(*args,**kwargs); tr['q'][:]=1; tr['delay'][:]=2; return tr
    monkeypatch.setattr(sim,'trajectory',perfect)
    cfg=dict(nodes=10,k=5,window=10,hidden=32,days=1,capacity=100,deadline=200,alpha=.5,fallback='zero')
    sim.run(tmp_path,cfg,dict(id='perfect'),0)
    frame=pd.read_csv(tmp_path/'results/raw_results/perfect/0/metrics.csv')
    assert (frame.pdr==1).all() and (frame.ontime==1).all()
    assert frame.ens_kwh.max()-frame.ens_kwh.min()<1e-9
    def failed(*args,**kwargs):
        tr=original(*args,**kwargs); tr['q'][:]=0; return tr
    monkeypatch.setattr(sim,'trajectory',failed)
    sim.run(tmp_path,cfg,dict(id='failed'),0)
    frame=pd.read_csv(tmp_path/'results/raw_results/failed/0/metrics.csv')
    assert (frame[frame.method!='Ideal'].pdr==0).all()
    assert (frame[frame.method!='Ideal'].final_soc==.5).all()
    sim.run(tmp_path,{**cfg,'deadline':.01},dict(id='no_path'),0)
    frame=pd.read_csv(tmp_path/'results/raw_results/no_path/0/timeseries.csv.gz')
    assert (frame[frame.method!='Ideal'].path==-1).all()

def test_trained_probabilities():
    from pathlib import Path
    import pytest
    from src.prediction import predict
    ck=Path(__file__).resolve().parents[1]/'checkpoints/w10_h32'
    if not (ck/'complete.json').exists(): pytest.skip('Train models before checkpoint integration test')
    tr=trajectory(999,15,3); x=windows(tr['obs'],10).reshape(-1,10,6)
    for name in ['MA','EWMA','RF','GRU','LSTM']:
        p=predict(ck,x,name,10,32)
        assert p.shape==(15,)
        assert np.all(np.isfinite(p)) and np.all((p>=0)&(p<=1))
