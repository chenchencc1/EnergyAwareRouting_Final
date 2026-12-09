"""Causal observations, exogenous common random numbers and physical battery."""
import numpy as np
import networkx as nx
from itertools import islice
M=np.array([[.92,.07,.01],[.15,.75,.10],[0,.25,.75]])

def topology(n,seed,k):
    g=nx.cycle_graph(n); r=np.random.default_rng(seed)
    for u in range(n):
        v=int(r.integers(n))
        if u!=v: g.add_edge(u,v)
    edges=sorted(tuple(sorted(e)) for e in g.edges()); lookup={e:i for i,e in enumerate(edges)}
    paths=list(islice(nx.shortest_simple_paths(g,0,n//2),k))
    incidence=np.zeros((len(paths),len(edges)))
    for j,p in enumerate(paths):
        for a,b in zip(p,p[1:]): incidence[j,lookup[tuple(sorted((a,b)))]]=1
    return g,edges,paths,incidence

def trajectory(seed,steps,edges,fault=0,duration=0,iid=False):
    r=np.random.default_rng(seed); e=edges; states=np.zeros(e,dtype=int)
    q=np.zeros((steps,e)); delay=np.zeros_like(q); obs=np.zeros((steps,e,6)); streak=np.zeros(e); last=np.full(e,5.); prev=np.ones(e); events=[]
    start=steps//3; stop=start+(duration if duration else max(1,steps//6))
    affected=r.choice(e,max(1,int(e*fault)) if fault else 0,replace=False)
    if len(affected): events=[dict(start=start,stop=stop,edges=affected.tolist())]
    for t in range(steps):
        states=(r.random(e)[:,None]>M[states].cumsum(1)).sum(1)
        if iid: states=r.choice(3,e,p=[.7,.2,.1])
        actual=states.copy()
        if start<=t<stop: actual[affected]=2
        q[t]=np.where(actual==0,r.uniform(.95,1,e),np.where(actual==1,r.uniform(.6,.9,e),0))
        delay[t]=np.where(actual==0,r.uniform(2,8,e),r.uniform(8,25,e))
        hits=r.binomial(20,q[t]); rate=hits/20; valid=hits>0
        d=np.where(valid,np.maximum(.1,delay[t]+r.normal(0,.5,e)/np.sqrt(np.maximum(hits,1))),last)
        streak=np.where(valid,0,streak+1)
        obs[t]=np.stack([rate,d,streak,rate-prev,d-last,valid],axis=1)
        prev=rate; last=d
    # Target probes are independent of feature probes, conditional on environment.
    targets=r.binomial(20,q)/20
    return dict(q=q,delay=delay,obs=obs,target=targets,uniform=r.random((steps,e)),jitter=r.uniform(.9,1.1,(steps,e)),events=events)

def energy(seed,steps,scenario):
    r=np.random.default_rng(seed); hour=np.arange(steps)/12%24
    load=np.clip(44+20*np.exp(-((hour-8)/2)**2)+35*np.exp(-((hour-19)/3)**2)+r.normal(0,3,steps),40,100)
    pv=50*np.maximum(0,np.sin((hour-6)*np.pi/12))*r.uniform(.65,1,steps); grid=np.full(steps,55.)
    mask=(hour>=17)&(hour<20)
    if scenario=='load': load[mask]+=25
    if scenario=='pv': pv[(hour>=10)&(hour<15)]*=.1
    if scenario=='grid': grid[mask]=20
    return load,pv,grid

def battery(e,request,gap,capacity,dt=1/12):
    discharge=min(max(request,0),max(gap,0),30,max(0,(e-.1*capacity)*.95/dt))
    charge=min(max(-request,0),max(-gap,0),30,max(0,(.9*capacity-e)/(.95*dt)))
    new=e+charge*.95*dt-discharge*dt/.95
    return new,charge,discharge,max(0,gap-discharge)
