"""Headline sentiment only; not a stock return prediction."""
import json, pathlib
from transformers import pipeline
root=pathlib.Path("predix-vision/data")
news=json.loads((root/"news.json").read_text())
out={"generatedAt":news.get("generatedAt"),"model":"nlptown/bert-base-multilingual-uncased-sentiment","symbols":{}}
try:
    model=pipeline("sentiment-analysis",model=out["model"],device=-1)
    for ticker,items in news.get("symbols",{}).items():
        rows=[]
        for item in items:
            try:
                result=model(item["title"],truncation=True,max_length=256)[0]
                rows.append({"title":item["title"],"published":item.get("published"),"label":result["label"],"confidence":float(result["score"])})
            except Exception as e:
                rows.append({"title":item.get("title"),"error":str(e)})
        out["symbols"][ticker]=rows
except Exception as e:
    out["error"]=str(e)
(root/"news-sentiment.json").write_text(json.dumps(out,ensure_ascii=False,allow_nan=False))
