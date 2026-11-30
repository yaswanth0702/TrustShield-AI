"""Validation-only monotone logistic score calibration and threshold selection."""
import numpy as np

def fit(prob,y):
    p=np.clip(np.asarray(prob,dtype=float),1e-6,1-1e-6)
    z=np.log(p/(1-p));y=np.asarray(y,dtype=float)
    a,b=1.,0.
    for _ in range(500):
        pred=1/(1+np.exp(-np.clip(a*z+b,-40,40)))
        e=pred-y
        a=float(np.clip(a-.03*(np.mean(e*z)+.001*(a-1)),.05,10))
        b=float(np.clip(b-.03*np.mean(e),-10,10))
    return {"slope":a,"intercept":b}

def apply(prob,c):
    p=np.clip(np.asarray(prob,dtype=float),1e-6,1-1e-6)
    a,b=c["slope"],c["intercept"]
    if not .05<=a<=10 or not -10<=b<=10:raise ValueError("Invalid calibration")
    return 1/(1+np.exp(-np.clip(a*np.log(p/(1-p))+b,-40,40)))

def select(p,y,metrics):
    # Fixed grid, nonzero abstention band, and explicit false-positive cap.
    candidates=[]
    for low in np.arange(.1,.81,.05):
        for high in np.arange(low+.05,.951,.05):
            lo,hi=round(float(low),2),round(float(high),2)
            m=metrics(p,y,lo,hi)
            fpr=m["fp"]/max(1,m["fp"]+m["tn"]+m["abstainedNegative"])
            if fpr<=.10:
                candidates.append(((min(m["recall"],m["specificity"]),m["coverage"],m["f1"],-fpr),lo,hi))
    if not candidates:return .25,.75
    _,lo,hi=max(candidates)
    return lo,hi
