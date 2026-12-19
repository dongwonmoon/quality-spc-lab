from pathlib import Path
import json
import numpy as np
import pandas as pd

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

# 1. Traditional p-chart (variable n_i)
p_bar = qdf["불량수량"].sum() / qdf["총수량"].sum()
se_i = np.sqrt(p_bar * (1 - p_bar) / qdf["총수량"])
qdf["ucl_trad"] = (p_bar + 3 * se_i) * 1e6
qdf["lcl_trad"] = np.maximum(0.0, p_bar - 3 * se_i) * 1e6

# 2. Laney p'-chart (overdispersion correction)
qdf["z_i"] = (qdf["p"] - p_bar) / se_i
sigma_z = np.abs(np.diff(qdf["z_i"])).mean() / 1.128
qdf["ucl_laney"] = (p_bar + 3 * se_i * sigma_z) * 1e6
qdf["lcl_laney"] = np.maximum(0.0, p_bar - 3 * se_i * sigma_z) * 1e6

records = []
for _, r in qdf.iterrows():
    records.append([
        int(r["batch_idx"]),
        int(r["배정번호"]),
        r["작업일_dt"].strftime("%Y-%m-%d"),
        int(r["총수량"]),
        int(r["불량수량"]),
        round(float(r["ppm"]), 1),
        round(float(r["ucl_trad"]), 1),
        round(float(r["lcl_trad"]), 1),
        round(float(r["ucl_laney"]), 1),
        round(float(r["lcl_laney"]), 1),
    ])

out8 = qdf[qdf["ppm"] > qdf["ucl_laney"]].copy()
table_rows = "".join(
    f"<tr><td>#{int(r['batch_idx'])}</td><td><b>{int(r['배정번호'])}</b></td>"
    f"<td>{r['작업일_dt'].strftime('%Y-%m-%d')}</td><td>{int(r['총수량']):,}</td>"
    f"<td>{int(r['불량수량'])}</td><td class='hi'>{r['ppm']:,.1f}</td>"
    f"<td>{r['ucl_laney']:,.1f}</td></tr>"
    for _, r in out8.iterrows()
)

data_json = json.dumps(records, separators=(",", ":"))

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
  .kpis {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; margin-bottom: 10px; }}
  .kpi {{ background: var(--card); border: 1px solid var(--border); border-radius: var(--radius); padding: 10px 12px; }}
  .kpi .lbl {{ font-size: 11px; color: var(--muted-foreground); }}
  .kpi .val {{ font-size: 16px; font-weight: 700; margin-top: 2px; }}
  .kpi .note {{ font-size: 10.5px; color: var(--muted-foreground); margin-top: 2px; }}
  .panel {{ background: var(--card); border: 1px solid var(--border); border-radius: var(--radius); padding: 12px 12px 8px 12px; margin-bottom: 10px; position: relative; }}
  .legend {{ display: flex; gap: 14px; font-size: 11px; color: var(--muted-foreground); margin: 2px 0 10px 2px; flex-wrap: wrap; }}
  .dot {{ display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 5px; vertical-align: middle; }}
  .tbl-wrap {{ background: var(--card); border: 1px solid var(--border); border-radius: var(--radius); padding: 12px; }}
  .tbl-title {{ font-size: 12.5px; font-weight: 700; margin: 0 0 8px 0; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 11.5px; }}
  th, td {{ padding: 6px 8px; text-align: right; border-bottom: 1px solid var(--border); }}
  th {{ color: var(--muted-foreground); font-weight: 600; font-size: 11px; }}
  tr:last-child td {{ border-bottom: none; }}
  th:nth-child(-n+3), td:nth-child(-n+3) {{ text-align: center; }}
  .hi {{ color: var(--destructive); font-weight: 700; }}
  .tip {{
    position: fixed; pointer-events: none; display: none; z-index: 20;
    background: var(--popover); color: var(--popover-foreground);
    border: 1px solid var(--border); border-radius: var(--radius);
    padding: 6px 9px; font-size: 11px; line-height: 1.45; box-shadow: 0 4px 12px rgba(0,0,0,0.18);
  }}
  @media (max-width: 520px) {{ .kpis {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} }}
</style>
</head>
<body>
  <div class="kpis">
    <div class="kpi"><div class="lbl">배치 수 / 평균 로트 크기</div><div class="val">136개 / 45,027</div><div class="note">최소 8,414 ~ 최대 104,761개</div></div>
    <div class="kpi"><div class="lbl">전체 평균 불량률 (p̄)</div><div class="val">{p_bar*1e6:.1f} PPM</div><div class="note">0.0336% (2,056 / 612만 개)</div></div>
    <div class="kpi"><div class="lbl">전통적 p관리도 이탈</div><div class="val" style="color:var(--destructive)">41개 (30.1%)</div><div class="note">상한 초과 21 · 하한 미만 20</div></div>
    <div class="kpi"><div class="lbl">Laney p' 이탈 (σ_z={sigma_z:.2f})</div><div class="val" style="color:var(--success)">8개 (5.9%)</div><div class="note">상한 초과 8 · 하한 미만 0</div></div>
  </div>
  <div class="legend">
    <span><span class="dot" style="background:var(--destructive)"></span>상한(UCL) 초과 이상 배치</span>
    <span><span class="dot" style="background:var(--warning)"></span>하한(LCL) 미만 과잉 경보</span>
    <span><span class="dot" style="background:var(--foreground)"></span>정상 범위 배치</span>
    <span><span class="dot" style="background:var(--chart-1)"></span>가변 관리한계 (UCL~LCL)</span>
  </div>
  <div class="panel"><svg id="c1" viewBox="0 0 700 245" style="width:100%;height:245px;display:block;"></svg></div>
  <div class="panel"><svg id="c2" viewBox="0 0 700 245" style="width:100%;height:245px;display:block;"></svg></div>
  <div class="tbl-wrap">
    <div class="tbl-title">Laney p' 상한 초과 이상 배치 8건 (4/18 연속 2건 · 6/13~15 연속 3건 집중)</div>
    <table>
      <thead><tr><th>순번</th><th>배정번호</th><th>작업일</th><th>총수량</th><th>불량수량</th><th>불량률(PPM)</th><th>Laney UCL</th></tr></thead>
      <tbody>{table_rows}</tbody>
    </table>
  </div>
  <div id="tip" class="tip"></div>
<script>
const DATA = {data_json};
const CL = {p_bar*1e6:.1f};
const tip = document.getElementById('tip');
const NS = 'http://www.w3.org/2000/svg';
function el(tag, attrs, text) {{
  const n = document.createElementNS(NS, tag);
  for (const [k,v] of Object.entries(attrs||{{}})) n.setAttribute(k, v);
  if (text !== undefined) n.textContent = text;
  return n;
}}
function renderChart(svgId, uclIdx, lclIdx, title, sub, annotate) {{
  const svg = document.getElementById(svgId);
  const W=700, H=245, ml=52, mr=26, mt=40, mb=30, pw=W-ml-mr, ph=H-mt-mb, ymax=4000;
  const xs = i => ml + (i/(DATA.length-1))*pw;
  const ys = v => mt + ph - (Math.min(Math.max(v,0),ymax)/ymax)*ph;
  svg.appendChild(el('text', {{x:ml,y:17,'font-size':12.5,'font-weight':700,fill:'var(--foreground)'}}, title));
  svg.appendChild(el('text', {{x:ml,y:32,'font-size':10.5,fill:'var(--muted-foreground)'}}, sub));
  [0,1000,2000,3000,4000].forEach(gv => {{
    const y = ys(gv);
    svg.appendChild(el('line', {{x1:ml,y1:y,x2:W-mr,y2:y,stroke:'var(--border)','stroke-opacity':gv===0?0.75:0.35,'stroke-width':1}}));
    svg.appendChild(el('text', {{x:ml-6,y:y+3.5,'text-anchor':'end','font-size':10,fill:'var(--muted-foreground)'}}, gv.toLocaleString()));
  }});
  svg.appendChild(el('text', {{x:13,y:mt+ph/2,transform:`rotate(-90 13 ${{mt+ph/2}})`,'text-anchor':'middle','font-size':10,fill:'var(--muted-foreground)'}}, '불량률 (PPM)'));
  const up = DATA.map((r,i)=>`${{xs(i).toFixed(1)}},${{ys(r[uclIdx]).toFixed(1)}}`);
  const lo = DATA.map((r,i)=>`${{xs(i).toFixed(1)}},${{ys(r[lclIdx]).toFixed(1)}}`);
  svg.appendChild(el('polygon', {{points: up.concat([...lo].reverse()).join(' '), fill:'var(--chart-1)', 'fill-opacity':0.16}}));
  svg.appendChild(el('polyline', {{fill:'none',stroke:'var(--chart-1)','stroke-width':1.5,'stroke-dasharray':'5,3',points:up.join(' ')}}));
  svg.appendChild(el('polyline', {{fill:'none',stroke:'var(--chart-1)','stroke-opacity':0.65,'stroke-width':1.2,'stroke-dasharray':'3,3',points:lo.join(' ')}}));
  const ycl = ys(CL);
  svg.appendChild(el('line', {{x1:ml,y1:ycl,x2:W-mr,y2:ycl,stroke:'var(--success)','stroke-width':1.4}}));
  svg.appendChild(el('text', {{x:W-mr-2,y:ycl-5,'text-anchor':'end','font-size':9.5,'font-weight':600,fill:'var(--success)'}}, `CL ${{CL.toFixed(0)}} PPM`));
  svg.appendChild(el('polyline', {{fill:'none',stroke:'var(--muted-foreground)','stroke-opacity':0.6,'stroke-width':1.1,points:DATA.map((r,i)=>`${{xs(i).toFixed(1)}},${{ys(r[5]).toFixed(1)}}`).join(' ')}}));
  const labelPos = {{
    22: [7, -6, 'start'],
    58: [-7, -8, 'end'],
    64: [7, 4, 'start'],
    65: [7, -4, 'start'],
    101: [-7, -8, 'end'],
    108: [-7, 13, 'end'],
    109: [-7, -7, 'end'],
    110: [7, -3, 'start'],
  }};
  DATA.forEach((r,i) => {{
    const x = xs(i), y = ys(r[5]), hi = r[5] > r[uclIdx], loOoc = r[5] < r[lclIdx];
    const fill = hi ? 'var(--destructive)' : loOoc ? 'var(--warning)' : 'var(--foreground)';
    const rad = hi ? 4.2 : loOoc ? 3.3 : 2.0;
    const c = el('circle', {{cx:x,cy:y,r:rad,fill, 'fill-opacity':hi||loOoc?1:0.7, stroke:hi||loOoc?'var(--card)':'none','stroke-width':1.1,style:'cursor:pointer'}});
    c.addEventListener('mouseenter', e => {{
      tip.style.display='block';
      tip.innerHTML = `<b>#${{r[0]}} 배정 ${{r[1]}}</b> (${{r[2]}})<br>불량률: <b>${{r[5].toLocaleString()}} PPM</b> (${{r[4]}} / ${{r[3].toLocaleString()}})<br>UCL: ${{r[uclIdx].toLocaleString()}} PPM`;
    }});
    c.addEventListener('mousemove', e => {{
      tip.style.left = Math.min(e.clientX+12, window.innerWidth-190)+'px';
      tip.style.top = Math.max(8, e.clientY-54)+'px';
    }});
    c.addEventListener('mouseleave', () => {{ tip.style.display='none'; }});
    svg.appendChild(c);
    if (annotate && hi) {{
      const [dx, dy, anchor] = labelPos[r[0]] || [6, -6, 'start'];
      svg.appendChild(el('text', {{x:x+dx,y:y+dy,'text-anchor':anchor,'font-size':9.5,'font-weight':600,fill:'var(--destructive)'}}, `#${{r[0]}} (${{Math.round(r[5])}})`));
    }}
  }});
  [0,26,53,80,107,135].forEach(idx => {{
    const x = xs(idx), md = DATA[idx][2].slice(5);
    const anchor = idx === 135 ? 'end' : idx === 0 ? 'start' : 'middle';
    svg.appendChild(el('line', {{x1:x,y1:mt+ph,x2:x,y2:mt+ph+4,stroke:'var(--border)'}}));
    svg.appendChild(el('text', {{x,y:mt+ph+16,'text-anchor':anchor,'font-size':9.5,fill:'var(--muted-foreground)'}}, `#${{idx+1}} (${{md}})`));
  }});
}}
renderChart('c1', 6, 7, "1) 교과서 전통적 p관리도 (이항분포 가정: σ_z = 1.0)", "이탈 41 / 136 배치 (30.1%) — 상한 초과 21(빨강), 하한 미만 20(주황)", false);
renderChart('c2', 8, 9, "2) Laney p' 관리도 (배치 간 과산포 보정: σ_z = {sigma_z:.2f})", "이탈 8 / 136 배치 (5.9%) — 상한 초과 8(빨강), 하한 미만 0", true);
</script>
</body>
</html>
"""

out_html = REPORT / "01_p_chart_comparison.html"
out_html.write_text(html, encoding="utf-8")
print(f"Saved interactive HTML ({len(html):,} bytes) to: {out_html}")
