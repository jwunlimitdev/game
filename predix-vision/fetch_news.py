"""Fetch public Google News RSS headlines; no sentiment or price inference."""
import json, pathlib, urllib.request, urllib.parse, xml.etree.ElementTree as ET
from datetime import datetime, timezone
root=pathlib.Path("predix-vision/data")
market=json.loads((root/"market-data.json").read_text())
out={"generatedAt":datetime.now(timezone.utc).isoformat(),"symbols":{},"errors":{}}
names={"SAP":"SAP stock","INTC":"Intel stock","DIS":"Disney stock","KO":"Coca-Cola stock","NKE":"Nike stock","005930.KS":"삼성전자","000660.KS":"SK하이닉스","005380.KS":"현대차","TSLA":"Tesla","SPCX":"SpaceX","AAPL":"Apple stock","NVDA":"Nvidia","MSFT":"Microsoft","AMZN":"Amazon stock","GOOGL":"Alphabet stock","META":"Meta stock"}
for ticker in market.get("symbols",{}):
    query=names.get(ticker,ticker.split(".")[0]+" 주식")
    url="https://news.google.com/rss/search?"+urllib.parse.urlencode({"q":query+" when:7d","hl":"ko","gl":"KR","ceid":"KR:ko"})
    try:
        req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"})
        with urllib.request.urlopen(req,timeout=20) as response: tree=ET.fromstring(response.read())
        items=[]
        for item in tree.findall("./channel/item")[:8]:
            link=item.findtext("link","")
            if not link.startswith("https://"): continue
            items.append({"title":item.findtext("title",""),"url":link,"published":item.findtext("pubDate",""),"source":item.findtext("source","")})
        out["symbols"][ticker]=items
    except Exception as e: out["errors"][ticker]=str(e)
(root/"news.json").write_text(json.dumps(out,ensure_ascii=False))
