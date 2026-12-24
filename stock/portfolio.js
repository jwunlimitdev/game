/* 모의 포트폴리오 분석: 실제 시세나 투자 권유가 아닌 게임 내 계산 */
(function(){
 const panel=document.getElementById("portfolioAnalysis");
 if(!panel)return;
 function update(){
  const value=totalStock(), total=cash+value;
  const rows=stocks.filter(s=>(holdings[s.id]?.qty||0)>0).map(s=>{
   const h=holdings[s.id], v=h.qty*s.price;
   return {s,v,profit:v-h.cost,rate:h.cost?(v/h.cost-1)*100:0};
  }).sort((a,b)=>b.v-a.v);
  const share=n=>total>0?n/total*100:0;
  const cashShare=share(cash);
  const largest=rows.length?share(rows[0].v):0;
  const unreal=rows.reduce((a,r)=>a+r.profit,0);
  const gain=tradeLog.filter(t=>t.type==="매도").length;
  const buys=tradeLog.filter(t=>t.type==="매수").length;
  const colors=["#72a7ff","#35d39a","#b58cff","#ffd166","#ff9f5a","#5fd3e8","#ff6b7a"];
  const segments=[{name:"현금",v:cash,color:"#91a2c1"},...rows.map((r,i)=>({name:r.s.name,v:r.v,color:colors[i%colors.length]}))].filter(r=>r.v>0);
  const bar=segments.map(r=>'<span title="'+esc(r.name)+' '+share(r.v).toFixed(1)+'%" style="display:block;background:'+r.color+';width:'+share(r.v)+'%;height:16px"></span>').join("");
  panel.innerHTML='<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(125px,1fr));gap:10px;margin-bottom:14px">'+
   stat("현금 비중",cashShare.toFixed(1)+"%")+stat("보유 종목",rows.length+"개")+stat("최대 종목 비중",largest.toFixed(1)+"%")+stat("미실현 손익",(unreal>=0?"+":"")+won(unreal))+stat("거래 횟수",buys+"매수 · "+gain+"매도")+
   '</div><div style="display:flex;overflow:hidden;border-radius:8px;background:#293752" aria-label="자산 구성">'+bar+'</div>'+
   '<div style="display:grid;gap:8px;margin-top:12px">'+segments.map(r=>'<div style="display:flex;align-items:center;gap:8px"><span style="width:10px;height:10px;border-radius:50%;background:'+r.color+'"></span><span>'+esc(r.name)+'</span><span style="margin-left:auto">'+share(r.v).toFixed(1)+'%</span></div>').join("")+'</div>'+
   '<div class="footer-note">'+(rows.length===0?"보유 주식이 없습니다.":largest>=50?"한 종목의 비중이 50% 이상입니다. 해당 종목의 변동이 전체 자산에 크게 반영됩니다.":"종목별 비중은 위 자산 구성에서 확인할 수 있습니다.")+' · 게임 내 평가 기준</div>';
 }
 function stat(label,val){return '<div class="card"><div class="stat-label">'+label+'</div><div class="stat-value">'+val+'</div></div>';}
 const original=renderAll;
 renderAll=function(){original();update();};
 update();
})();