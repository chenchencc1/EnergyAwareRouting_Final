"""Pure causal energy valuation and deterministic routing for v2."""
import numpy as np
from .environment_final import battery

def validate(c):
    assert c['cost_type'] in ['log','failure']
    assert 0<=c['alpha_min']<=c['alpha_max']<=1
    assert 0<=c['alpha_fixed']<=1 and 0<=c['charge_value_lambda']<=1
    assert isinstance(c['soc_delay_periods'],int) and c['soc_delay_periods']>=1
    assert 0<c['epsilon']<1

def telemetry(history,t,delay,initial):
    return initial if t<delay else history[t-delay]

def value(estimate,gap,held,capacity,lam,physics=None):
    physics=physics or {}; pmax=physics.get("pmax",30); dt=physics.get("dt",1/12)
    request=float(np.clip(gap,-pmax,pmax))
    if estimate is None:
        return dict(urgency=float(np.clip((max(gap,0)+lam*max(-gap,0))/pmax,0,1)),vd=np.nan,vc=np.nan,success_loss=np.nan,failure_loss=np.nan,success_charge=np.nan,failure_charge=np.nan)
    _,cs,ds,ls=battery(estimate,request,gap,capacity,config=physics)
    _,cf,df,lf=battery(estimate,held,gap,capacity,config=physics)
    vd=max(0,lf-ls)*dt; vc=physics.get("eta_charge",.95)*physics.get("eta_discharge",.95)*max(0,cs-cf)*dt
    return dict(urgency=float(np.clip((vd+lam*vc)/(pmax*dt),0,1)),vd=vd,vc=vc,success_loss=ls,failure_loss=lf,success_charge=cs,failure_charge=cf)

def select(inc,delay,p,deadline,method,gap,estimate,held,capacity,c):
    validate(c); p=np.asarray(p); pmax=c.get("physics",{}).get("pmax",30)
    if np.any(~np.isfinite(p)) or np.any((p<0)|(p>1)): raise ValueError('Invalid predicted probability')
    d=inc@delay; logcost=inc@(-np.log(p.clip(c['epsilon'],1))); r=np.exp(-logcost)
    feasible=d<=deadline; u=float(np.clip(gap/pmax,0,1)); v=value(estimate,gap,held,capacity,c['charge_value_lambda'],c.get('physics'))
    old=method in ['A','B','C','D','E','F','G']
    if method=='G_noSOC': v=value(None,gap,held,capacity,c['charge_value_lambda'],c.get('physics'))
    if method in ['F_v2','G_v2','G_noSOC']: u=v['urgency']
    alpha=(.8-.6*u if method in ['F','G'] else c.get('legacy_alpha',.5)) if old else c['alpha_fixed']
    if method in ['F_v2','G_v2','G_noSOC','G_gap']: alpha=c['alpha_max']-(c['alpha_max']-c['alpha_min'])*u
    rel=logcost if old or c['cost_type']=='log' else 1-r
    score=alpha*d/deadline+(1-alpha)*rel
    if method=='A': score=inc.sum(1)
    if method=='B': score=d
    if method=='R_GRU': score=1-r
    ids=np.flatnonzero(feasible)
    # Preserve v1 first-index tie breaking; all new methods use cost/hops/index.
    choice=int(ids[np.argmin(score[ids])]) if old and len(ids) else int(min(ids,key=lambda i:(score[i],inc[i].sum(),i))) if len(ids) else -1
    return choice,dict(urgency=u,alpha=alpha,feasible_count=int(feasible.sum()),pred_path_delay_ms=float(d[choice]) if choice>=0 else np.nan,pred_path_reliability=float(r[choice]) if choice>=0 else np.nan,**{'value_'+k:v for k,v in v.items()}),dict(delay=d.tolist(),reliability=r.tolist(),score=score.tolist(),feasible=feasible.tolist())
