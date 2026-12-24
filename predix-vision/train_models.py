"""Chronological holdout forecasts. Missing models are reported, not fabricated."""
import json, pathlib, math
import numpy as np
from xgboost import XGBRegressor
from tensorflow import keras
from lightgbm import LGBMRegressor
from hmmlearn.hmm import GaussianHMM
root=pathlib.Path("predix-vision/data")
data=json.loads((root/"market-data.json").read_text())
out={"schema":2,"sourceGeneratedAt":data.get("generatedAt"),"symbols":{},"errors":{}}
keras.utils.set_random_seed(42)
def run(entry,h):
    c=np.array(entry["close"],dtype=float)
    if len(c)<h+180 or not np.all(np.isfinite(c)) or np.any(c<=0): raise ValueError("insufficient clean data")
    r=np.diff(np.log(c),prepend=np.log(c[0]))
    origins=np.arange(25,len(c))
    S=np.array([r[i-19:i+1] for i in origins])
    # Features use only information available at each forecast origin.
    volume=np.asarray(entry.get("volume",[]),dtype=float)
    if len(volume)!=len(c): volume=np.zeros_like(c)
    volume=np.nan_to_num(volume,nan=0.0,posinf=0.0,neginf=0.0)
    volume=np.maximum(volume,0)
    def features(i):
        recent=r[i-19:i+1]
        avg=float(np.mean(volume[i-19:i+1]))
        return [r[i],r[i-4:i+1].sum(),r[i-9:i+1].sum(),recent.sum(),
                recent.std(),r[i-4:i+1].std(),r[i-19:i+1].min(),
                r[i-19:i+1].max(),float(volume[i]/avg-1) if avg>0 else 0.0]
    X=np.array([features(i) for i in origins],dtype=float)
    split=int(len(c)*.6)
    test_start=int(len(c)*.8)
    tr=np.where(origins+h<split)[0]
    te=np.where((origins>=split)&(origins+h<test_start))[0]
    final=np.where((origins>=test_start)&(origins+h<len(c)))[0]
    full=np.where(origins+h<len(c))[0]
    if len(tr)<80 or len(te)<10 or len(final)<10: raise ValueError("insufficient chronological holdout")
    def target(idx): return np.log(c[origins[idx]+h]/c[origins[idx]])
    def fit(idx):
        y=target(idx); models={}
        for name,model in [
            ("XGBoost",XGBRegressor(n_estimators=80,max_depth=2,learning_rate=.04,n_jobs=2,objective="reg:squarederror",random_state=42)),
            ("LightGBM",LGBMRegressor(n_estimators=80,num_leaves=7,learning_rate=.04,verbosity=-1,n_jobs=2,random_state=42))]:
            model.fit(X[idx],y); models[name]=model
        scale=max(float(np.std(S[idx])),1e-6)
        for name in ["LSTM","Transformer"]:
            inp=keras.layers.Input(shape=(20,1))
            if name=="LSTM": z=keras.layers.LSTM(8)(inp)
            else:
                z=keras.layers.Dense(16)(inp)
                pos=np.arange(20)[:,None]/np.power(10000,np.arange(16)[None,:]/16)
                z=z+keras.ops.convert_to_tensor(np.sin(pos).astype("float32"))
                att=keras.layers.MultiHeadAttention(num_heads=2,key_dim=8)(z,z)
                z=keras.layers.LayerNormalization()(z+att)
                z=keras.layers.GlobalAveragePooling1D()(z)
            model=keras.Model(inp,keras.layers.Dense(1)(z))
            model.compile(optimizer="adam",loss="mse")
            model.fit(S[idx,:,None]/scale,y,epochs=8,batch_size=32,shuffle=False,verbose=0)
            models[name]=(model,scale)
        return models
    def predict(models,idx):
        result={}
        for name,m in models.items():
            if isinstance(m,tuple):
                model,scale=m; a=model.predict(S[idx,:,None]/scale,verbose=0).reshape(-1)
            else: a=m.predict(X[idx])
            result[name]=np.exp(np.clip(a,-1,1))
        return result
    models=fit(tr); preds=predict(models,te)
    actual=np.exp(target(te))
    def score(p): return float(np.mean(np.abs(p-actual)/actual)*100)
    metrics={k:score(v) for k,v in preds.items()}
    # Weights are estimated on holdout; ensemble score on this same set is not independent.
    weights={k:1/max(v,.1) for k,v in metrics.items()}
    total=sum(weights.values()); weights={k:v/total for k,v in weights.items()}
    metrics["앙상블"]=score(sum(weights[k]*v for k,v in preds.items()))
    metrics["현재가 유지"]=score(np.ones_like(actual))
    testpred=predict(models,final)
    testactual=np.exp(target(final))
    def testscore(p): return float(np.mean(np.abs(p-testactual)/testactual)*100)
    independent={k:testscore(v) for k,v in testpred.items()}
    independent["앙상블"]=testscore(sum(weights[k]*v for k,v in testpred.items()))
    independent["현재가 유지"]=testscore(np.ones_like(testactual))
    models=fit(full); latest=predict(models,np.array([len(X)-1]))
    ratios={k:float(v[0]) for k,v in latest.items()}
    ratios["앙상블"]=sum(weights[k]*v for k,v in ratios.items())
    # HMM is descriptive, fitted only on observed returns; not a price forecast.
    hmm=GaussianHMM(n_components=3,n_iter=60,random_state=42,min_covar=1e-5)
    hmm.fit(r[-min(len(r),500):,None])
    state=int(hmm.predict(r[-min(len(r),500):,None])[-1])
    means=hmm.means_.reshape(-1); rank=int(np.argsort(np.argsort(means))[state])
    regime=["상대적 약세","중립","상대적 강세"][rank]
    rng=np.random.default_rng(42)
    # Historical-return bootstrap, not a calibrated probability forecast.
    draws=rng.choice(r[-252:],size=(2000,h),replace=True).sum(axis=1)
    risk={"p10":float(np.exp(np.quantile(draws,.1))),"p50":float(np.exp(np.quantile(draws,.5))),"p90":float(np.exp(np.quantile(draws,.9)))}
    return {"ratios":ratios,"weights":weights,"holdoutMape":metrics,"holdoutCount":len(te),"sourceTs":entry["timestamp"][-1],"regime":regime,"risk":risk,"independentEnsembleTest":True,"testMape":independent,"testCount":len(final)}
for ticker,entry in data.get("symbols",{}).items():
    out["symbols"][ticker]={}
    for h in [1,5,21,252]:
        try: out["symbols"][ticker][str(h)]=run(entry,h)
        except Exception as e: out["errors"][ticker+"_"+str(h)]=str(e)
(root/"ml-forecasts.json").write_text(json.dumps(out,ensure_ascii=False,allow_nan=False))
