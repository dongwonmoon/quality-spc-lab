from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
REPORT = ROOT / "report"
REPORT.mkdir(parents=True, exist_ok=True)

qdf = pd.read_excel(RAW / "열처리_품질데이터.xlsx").copy()
qdf["작업일_dt"] = pd.to_datetime(qdf["작업일"])
qdf = qdf.sort_values(["작업일_dt", "배정번호"]).reset_index(drop=True)
qdf["batch_idx"] = np.arange(1, len(qdf) + 1)
qdf["p"] = qdf["불량수량"] / qdf["총수량"]
qdf["ppm"] = qdf["p"] * 1e6

p_bar = qdf["불량수량"].sum() / qdf["총수량"].sum()
se_i = np.sqrt(p_bar * (1 - p_bar) / qdf["총수량"])
sigma_z = np.abs(np.diff((qdf["p"] - p_bar) / se_i)).mean() / 1.128
qdf["laney_ooc"] = qdf["ppm"] > (p_bar + 3 * se_i * sigma_z) * 1e6

raw = pd.read_csv(
    RAW / "data.csv", encoding="cp949",
    usecols=["배정번호", "소입로 온도 1 Zone", "소입로 온도 2 Zone", "건조로 온도 2 Zone"]
)
g = raw.groupby("배정번호")
feat = pd.DataFrame({
    "q1_std": g["소입로 온도 1 Zone"].std(),
    "q2_std": g["소입로 온도 2 Zone"].std(),
    "d2_span": g["건조로 온도 2 Zone"].quantile(0.99) - g["건조로 온도 2 Zone"].quantile(0.01),
})
m = qdf.set_index("배정번호").join(feat).reset_index()

# Also check dry2 span on #22
print(m[m["laney_ooc"]][["batch_idx", "배정번호", "작업일_dt", "ppm", "q1_std", "q2_std", "d2_span"]].to_string(index=False))

# Batch-level S-chart style reference for q2_std (median + 3*MAD_scaled or mean + 2*std of batch stds)
q2_med = float(m["q2_std"].median())
q2_ucl = float(m["q2_std"].mean() + 2 * m["q2_std"].std())
rho_d2, p_d2 = stats.spearmanr(m["d2_span"], m["ppm"])
rho_q2, p_q2 = stats.spearmanr(m["q2_std"], m["ppm"])

recs = [
    [
        int(r["batch_idx"]),
        int(r["배정번호"]),
        r["작업일_dt"].strftime("%Y-%m-%d"),
        round(float(r["ppm"]), 1),
        1 if bool(r["laney_ooc"]) else 0,
        round(float(r["q1_std"]), 3),
        round(float(r["q2_std"]), 3),
        round(float(r["d2_span"]), 3),
    ]
    for _, r in m.iterrows()
]

html = f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<style>
  :root {{
    --background: #303446;
    --card: #292c3c;
    --popover: #232634;
    --popover-foreground: #c6d0f5;
    --secondary: #414559;
    --border: #414559;
    --foreground: #c6d0f5;
    --muted-foreground: #a5adce;
    --radius: 10px;
    --font-sans: -apple-system, BlinkMacSystemFont, "Pretendard", "Segoe UI", sans-serif;
    --chart-1: #ef9f76;
    --chart-2: #8caaee;
    --chart-3: #a6d189;
    --success: #a6d189;
    --warning: #e5c890;
    --destructive: #e78284;
    --destructive-surface: rgba(231, 130, 132, 0.14);
  }}
  * {{ box-sizing: border-box; }}
  html {{ background: var(--background); }}
  body {{ max-width: 960px; margin: 0 auto; padding: 18px 16px 28px; background: var(--background); font-family: var(--font-sans); color: var(--foreground); -webkit-font-smoothing: antialiased; }}
  .card {{ background: var(--card); border: 1px solid var(--border); border-radius: var(--radius); padding: 12px 14px 8px 14px; margin-bottom: 10px; }}
  .h {{ font-size: 12.5px; font-weight: 700; margin: 0 0 3px 0; }}
  .sub {{ font-size: 10.5px; color: var(--muted-foreground); margin: 0 0 8px 0; }}
  .leg {{ display: flex; gap: 14px; font-size: 10.5px; color: var(--muted-foreground); margin-bottom: 6px; flex-wrap: wrap; }}
  .dot {{ display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 4px; vertical-align: middle; }}
  .tip {{
    position: fixed; pointer-events: none; display: none; z-index: 20;
    background: var(--popover); color: var(--popover-foreground);
    border: 1px solid var(--border); border-radius: var(--radius);
    padding: 6px 9px; font-size: 11px; line-height: 1.45; box-shadow: 0 4px 12px rgba(0,0,0,0.18);
  }}
</style>
</head>
<body>
  <div class="card">
    <div class="h">1) 배치별 소입로 2존 표준편차(산포) 추이 — 평균은 860°C로 같지만, 사고 날짜에 산포가 튐</div>
    <div class="sub">빨간 점 = Laney p' 불량 폭증 8개 배치 · 4/18(#64·#65)과 6/13~15(#108~#110) 연속 사고 때 산포 상승이 뚜렷함 (반면 #22는 센서 멀쩡 → 외부 원인 시사)</div>
    <div class="leg">
      <span><span class="dot" style="background:var(--destructive)"></span>불량 폭증 8개 배치 (Laney p' 이탈)</span>
      <span><span class="dot" style="background:var(--foreground)"></span>정상 128개 배치</span>
      <span><span class="dot" style="background:var(--warning)"></span>참고 기준선 (평균 + 2σ = {q2_ucl:.2f}°C)</span>
    </div>
    <svg id="s1" viewBox="0 0 700 220" style="width:100%;height:220px;display:block;"></svg>
  </div>

  <div class="card">
    <div class="h">2) 전체 136개 배치에서 가장 상관 높은 지표: 건조로 2존 변동폭(P99−P01) vs 불량률(PPM)</div>
    <div class="sub">Spearman ρ = +{rho_d2:.3f} (p = {p_d2:.4f}) · 건조로 온도 출렁임이 클수록 불량률 상승 경향 (단, 센서만으로 100% 설명되지는 않음)</div>
    <svg id="s2" viewBox="0 0 700 210" style="width:100%;height:210px;display:block;"></svg>
  </div>
  <div id="tip" class="tip"></div>
<script>
const D = {json.dumps(recs, separators=(",", ":"))};
const Q2_MED = {q2_med:.3f}, Q2_UCL = {q2_ucl:.3f};
const tip = document.getElementById('tip');
const NS = 'http://www.w3.org/2000/svg';
function el(tag, attrs, text) {{
  const n = document.createElementNS(NS, tag);
  for (const [k,v] of Object.entries(attrs||{{}})) n.setAttribute(k, v);
  if (text !== undefined) n.textContent = text;
  return n;
}}
function bindTip(node, html) {{
  node.addEventListener('mouseenter', () => {{ tip.style.display='block'; tip.innerHTML=html; }});
  node.addEventListener('mousemove', e => {{
    tip.style.left = Math.min(e.clientX+12, window.innerWidth-200)+'px';
    tip.style.top = Math.max(8, e.clientY-58)+'px';
  }});
  node.addEventListener('mouseleave', () => {{ tip.style.display='none'; }});
}}

// Chart 1: q2_std over 136 batches
(function() {{
  const svg = document.getElementById('s1');
  const W=700, H=220, ml=48, mr=22, mt=12, mb=28, pw=W-ml-mr, ph=H-mt-mb;
  const ymax = Math.max(1.05, ...D.map(r=>r[6])) + 0.08;
  const ymin = 0.10;
  const xs = i => ml + (i/(D.length-1))*pw;
  const ys = v => mt + ph - ((v-ymin)/(ymax-ymin))*ph;

  [0.2, 0.4, 0.6, 0.8, 1.0].forEach(gv => {{
    const y = ys(gv);
    svg.appendChild(el('line', {{x1:ml,y1:y,x2:W-mr,y2:y,stroke:'var(--border)','stroke-opacity':0.35}}));
    svg.appendChild(el('text', {{x:ml-6,y:y+3.5,'text-anchor':'end','font-size':9.5,fill:'var(--muted-foreground)'}}, gv.toFixed(1)+'°C'));
  }});

  // Reference lines
  svg.appendChild(el('line', {{x1:ml,y1:ys(Q2_MED),x2:W-mr,y2:ys(Q2_MED),stroke:'var(--success)','stroke-width':1.2}}));
  svg.appendChild(el('text', {{x:W-mr-2,y:ys(Q2_MED)-4,'text-anchor':'end','font-size':9,fill:'var(--success)'}}, `중앙값 ${{Q2_MED.toFixed(2)}}°C`));
  svg.appendChild(el('line', {{x1:ml,y1:ys(Q2_UCL),x2:W-mr,y2:ys(Q2_UCL),stroke:'var(--warning)','stroke-width':1.3,'stroke-dasharray':'5,3'}}));
  svg.appendChild(el('text', {{x:W-mr-2,y:ys(Q2_UCL)-4,'text-anchor':'end','font-size':9,fill:'var(--warning)','font-weight':600}}, `평균+2σ (${{Q2_UCL.toFixed(2)}}°C)`));

  // Polyline
  svg.appendChild(el('polyline', {{fill:'none',stroke:'var(--muted-foreground)','stroke-opacity':0.55,'stroke-width':1.1,points:D.map((r,i)=>`${{xs(i).toFixed(1)}},${{ys(r[6]).toFixed(1)}}`).join(' ')}}));

  const lpos = {{
    22: [6, 11, 'start'],
    64: [-7, 3, 'end'],
    65: [7, 4, 'start'],
    110: [7, -5, 'start'],
  }};
  D.forEach((r,i) => {{
    const x = xs(i), y = ys(r[6]), isOoc = r[4]===1;
    const c = el('circle', {{cx:x,cy:y,r:isOoc?4.3:2.0,fill:isOoc?'var(--destructive)':'var(--foreground)','fill-opacity':isOoc?1:0.65,stroke:isOoc?'var(--card)':'none','stroke-width':1.1,style:'cursor:pointer'}});
    bindTip(c, `<b>#${{r[0]}} 배정 ${{r[1]}}</b> (${{r[2]}})<br>불량률: <b>${{r[3]}} PPM</b><br>소입2존 std: <b>${{r[6]}}°C</b> · 소입1존 std: ${{r[5]}}°C`);
    svg.appendChild(c);
    if (isOoc && lpos[r[0]]) {{
      const [dx,dy,anc] = lpos[r[0]];
      const tag = r[0]===22 ? '#22 (센서 정상)' : r[0]===110 ? '#108~110' : `#${{r[0]}}`;
      svg.appendChild(el('text', {{x:x+dx,y:y+dy,'text-anchor':anc,'font-size':9.5,'font-weight':600,fill:'var(--destructive)'}}, tag));
    }}
  }});

  [0,26,53,80,107,135].forEach(idx => {{
    const x = xs(idx), md = D[idx][2].slice(5);
    const anc = idx===135?'end':idx===0?'start':'middle';
    svg.appendChild(el('text', {{x,y:H-8,'text-anchor':anc,'font-size':9.5,fill:'var(--muted-foreground)'}}, `#${{idx+1}} (${{md}})`));
  }});
}})();

// Chart 2: d2_span vs PPM (log-like or capped linear; linear up to 4000 shows spikes clearly)
(function() {{
  const svg = document.getElementById('s2');
  const W=700, H=210, ml=52, mr=22, mt=12, mb=32, pw=W-ml-mr, ph=H-mt-mb;
  const xmin = Math.min(...D.map(r=>r[7])) - 0.1;
  const xmax = Math.max(...D.map(r=>r[7])) + 0.15;
  const ymax = 4000;
  const xs = v => ml + ((v-xmin)/(xmax-xmin))*pw;
  const ys = v => mt + ph - (Math.min(v,ymax)/ymax)*ph;

  [0,1000,2000,3000,4000].forEach(gv => {{
    const y = ys(gv);
    svg.appendChild(el('line', {{x1:ml,y1:y,x2:W-mr,y2:y,stroke:'var(--border)','stroke-opacity':0.35}}));
    svg.appendChild(el('text', {{x:ml-6,y:y+3.5,'text-anchor':'end','font-size':9.5,fill:'var(--muted-foreground)'}}, gv.toLocaleString()));
  }});
  [0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5].forEach(gv => {{
    if (gv >= xmin && gv <= xmax) {{
      const x = xs(gv);
      svg.appendChild(el('line', {{x1:x,y1:mt,x2:x,y2:mt+ph,stroke:'var(--border)','stroke-opacity':0.22}}));
      svg.appendChild(el('text', {{x,y:mt+ph+14,'text-anchor':'middle','font-size':9.5,fill:'var(--muted-foreground)'}}, gv.toFixed(1)+'°C'));
    }}
  }});
  svg.appendChild(el('text', {{x:ml+pw/2,y:H-3,'text-anchor':'middle','font-size':10,fill:'var(--muted-foreground)'}}, '건조로 온도 2 Zone 변동폭 (P99 − P01, °C)'));
  svg.appendChild(el('text', {{x:13,y:mt+ph/2,transform:`rotate(-90 13 ${{mt+ph/2}})`,'text-anchor':'middle','font-size':10,fill:'var(--muted-foreground)'}}, '불량률 (PPM)'));

  // Median vertical line
  const medX = [...D.map(r=>r[7])].sort((a,b)=>a-b)[68];
  svg.appendChild(el('line', {{x1:xs(medX),y1:mt,x2:xs(medX),y2:mt+ph,stroke:'var(--chart-1)','stroke-dasharray':'4,3','stroke-opacity':0.65}}));
  svg.appendChild(el('text', {{x:xs(medX)+4,y:mt+11,'font-size':9,fill:'var(--chart-1)'}}, `중앙값 ${{medX.toFixed(2)}}°C`));

  const lpos2 = {{
    64: [7, 4, 'start'],
    22: [7, -5, 'start'],
    65: [-7, 4, 'end'],
    109: [7, -5, 'start'],
    110: [7, -5, 'start'],
  }};
  // Draw normal first, then OOC on top
  [0, 1].forEach(flag => {{
    D.filter(r=>r[4]===flag).forEach(r => {{
      const x = xs(r[7]), y = ys(r[3]), isOoc = flag===1;
      const c = el('circle', {{cx:x,cy:y,r:isOoc?4.8:3.0,fill:isOoc?'var(--destructive)':'var(--chart-2)','fill-opacity':isOoc?0.95:0.45,stroke:isOoc?'var(--card)':'none','stroke-width':1.1,style:'cursor:pointer'}});
      bindTip(c, `<b>#${{r[0]}} 배정 ${{r[1]}}</b> (${{r[2]}})<br>건조2존 변동폭: <b>${{r[7]}}°C</b><br>불량률: <b>${{r[3]}} PPM</b>`);
      svg.appendChild(c);
      if (isOoc && lpos2[r[0]]) {{
        const [dx,dy,anc] = lpos2[r[0]];
        svg.appendChild(el('text', {{x:x+dx,y:y+dy,'text-anchor':anc,'font-size':9,'font-weight':600,fill:'var(--destructive)'}}, `#${{r[0]}}`));
      }}
    }});
  }});
}})();
</script>
</body>
</html>
"""

out = REPORT / "03_anomaly_sensor_signal.html"
out.write_text(html, encoding="utf-8")
print(f"Saved: {out} ({len(html):,} bytes)")
