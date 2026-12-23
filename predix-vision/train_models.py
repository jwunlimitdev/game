"""Train optional XGBoost and LSTM models on cached daily closes."""
import json, pathlib, math
import numpy as np
from xgboost import XGBRegressor
from tensorflow import keras
root=pathlib.Path("predix-vision/data")
data=json.loads((root/"market-data.json").read_text())
out={"schema":1,"sourceGeneratedAt":data.get("generatedAt"),"symbols":{},"errors":{}}
keras.utils.set_random_seed(42)
def run(entry,h):
    c=np.array([v for v in entry["close"] if v is not None],dtype=float)
    if len(c)<h+150 or np.any(c<=0): raise ValueError("insufficient data")
    # Each feature uses only information available at the origin.
    r=np.diff(np.log(c),prepend=np.log(c[0]))
    X=[]; S=[]; Y=[]; origins=[]
    for i in range(25,len(c)):
        w=r[i-19:i+1]
        X.append([r[i],r[i-4:i+1].sum(),r[i-9:i+1].sum(),w.sum(),w.std()])
        S.append(w[:,None])
        origins.append(i)
    X=np.array(X); S=np.array(S); origins=np.array(origins)
    n=len(c); train=np.where(origins+h<n)[0]
    # Fixed chronological holdout, purged at the boundary.
    split=int(n*0.8)
    tr=np.where(origins+h<split)[0]; te=np.where((origins>=split)&(origins+h<n))[0]
    if len(tr)<60 or len(te)<5: raise ValueError("insufficient holdout")
    def fit(idx):
        y=np.log(c[origins[idx]+h]/c[origins[idx]])
        xgb=XGBRegressor(n_estimators=80,max_depth=2,learning_rate=.04,subsample=.8,n_jobs=2,objective="reg:squarederror",random_state=42)
        xgb.fit(X[idx],y)
        scale=max(float(np.std(S[idx])),1e-6)
        model=keras.Sequential([keras.layers.Input(shape=(20,1)),keras.layers.LSTM(8),keras.layers.Dense(1)])
        model.compile(optimizer="adam",loss="mse")
        model.fit(S[idx]/scale,y,epochs=8,batch_size=32,shuffle=False,verbose=0)
        return xgb,model,scale
    def predict(models,idx):
        x,m,s=models
        a=x.predict(X[idx]); b=m.predict(S[idx]/s,verbose=0).reshape(-1)
        return np.clip(a,-1,1),np.clip(b,-1,1)
    models=fit(tr); a,b=predict(models,te)
    actual=c[origins[te]+h]/c[origins[te]]
    pa=np.exp(a); pb=np.exp(b); pe=(pa+pb)/2
    def score(p): return float(np.mean(np.abs(p-actual)/actual)*100)
    metrics={"XGBoost":score(pa),"LSTM":score(pb),"앙상블":score(pe),"현재가 유지":score(np.ones_like(actual))}
    models=fit(train); a,b=predict(models,np.array([len(X)-1]))
    pa=float(np.exp(a[0])); pb=float(np.exp(b[0]))
    return {"ratios":{"XGBoost":pa,"LSTM":pb,"앙상블":(pa+pb)/2},"holdoutMape":metrics,"holdoutCount":len(te),"sourceTs":entry["timestamp"][-1]}
for ticker,entry in data.get("symbols",{}).items():
    out["symbols"][ticker]={}
    for h in [1,5,21,252]:
        try: out["symbols"][ticker][str(h)]=run(entry,h)
        except Exception as e: out["errors"][ticker+"_"+str(h)]=str(e)
(root/"ml-forecasts.json").write_text(json.dumps(out,ensure_ascii=False,allow_nan=False))
