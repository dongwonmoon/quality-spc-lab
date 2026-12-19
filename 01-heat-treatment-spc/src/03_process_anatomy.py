from pathlib import Path
import json
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
REPORT = ROOT / "report"
REPORT.mkdir(parents=True, exist_ok=True)

LOT = 102585
cols = [
    "TAG_MIN", "배정번호",
    "소입로 온도 1 Zone", "소입로 온도 2 Zone", "소입로 온도 3 Zone", "소입로 온도 4 Zone",
    "소입1존 OP", "소입2존 OP",
    "소입로 CP 값", "솔트조 온도 1 Zone",
]
df = pd.read_csv(RAW / "data.csv", encoding="cp949", usecols=cols)
sub = df[df["배정번호"] == LOT].copy()
sub["ts"] = pd.to_datetime(sub["TAG_MIN"])
sub = sub.sort_values("ts").reset_index(drop=True)
sub["elapsed_min"] = (sub["ts"] - sub["ts"].iloc[0]).dt.total_seconds() / 60.0

print(f"Lot {LOT}: {len(sub)} rows, duration={sub['elapsed_min'].iloc[-1]:.1f} min")
print(f"Start: {sub['ts'].iloc[0]} -> End: {sub['ts'].iloc[-1]}")

# 1-minute resampled view for full batch (clean ~225 points)
sub_1m = sub.set_index("ts").resample("1min").mean(numeric_only=True).dropna(how="all").reset_index()
sub_1m["elapsed_min"] = (sub_1m["ts"] - sub["ts"].iloc[0]).dt.total_seconds() / 60.0

# Exact I-MR vs Overall std on 1-second 소입로 온도 2 Zone
z2 = sub["소입로 온도 2 Zone"].dropna().values
z2_mean = float(np.mean(z2))
z2_overall_std = float(np.std(z2, ddof=1))
mr_1s = np.abs(np.diff(z2))
sigma_imr_1s = float(np.mean(mr_1s) / 1.128)
ucl_imr = z2_mean + 3 * sigma_imr_1s
lcl_imr = z2_mean - 3 * sigma_imr_1s
ooc_imr_pct = float(np.mean((z2 > ucl_imr) | (z2 < lcl_imr)) * 100)

ucl_all = z2_mean + 3 * z2_overall_std
lcl_all = z2_mean - 3 * z2_overall_std
ooc_all_pct = float(np.mean((z2 > ucl_all) | (z2 < lcl_all)) * 100)

print(f"\n[소입로 온도 2 Zone — 배치 {LOT} 내부 1초 데이터]")
print(f"mean={z2_mean:.3f}°C | overall_std={z2_overall_std:.4f}°C | MR_bar/1.128 (I-MR sigma)={sigma_imr_1s:.4f}°C")
print(f"비율: 실제 산포가 I-MR 추정치보다 {z2_overall_std/sigma_imr_1s:.1f}배 큼!")
print(f"교과서 1초 I-MR 관리한계: [{lcl_imr:.3f}, {ucl_imr:.3f}] -> 이탈률 {ooc_imr_pct:.1f}%!")
print(f"전체 표준편차 ±3σ 범위:  [{lcl_all:.3f}, {ucl_all:.3f}] -> 이탈률 {ooc_all_pct:.2f}%")

# Pick a representative 120-second (2-min) continuous 1-sec slice around the middle where drift crosses I-MR limit
mid = len(sub) // 2
zoom = sub.iloc[mid:mid+120].copy()
zoom_sec = (zoom["ts"] - zoom["ts"].iloc[0]).dt.total_seconds().tolist()
zoom_z2 = [round(float(v), 3) for v in zoom["소입로 온도 2 Zone"].ffill().values]

# Also check correlation between 소입1존 온도 and 소입1존 OP
corr_z1_op = float(sub["소입로 온도 1 Zone"].corr(sub["소입1존 OP"]))
print(f"소입1존 온도 vs OP 상관계수: {corr_z1_op:.3f}")

# Prepare compact JSON for HTML (ffill + bfill so zero NaN)
m_t = [max(0.0, round(float(v), 1)) for v in sub_1m["elapsed_min"]]
m_z1 = [round(float(v), 2) for v in sub_1m["소입로 온도 1 Zone"].ffill().bfill()]
m_z2 = [round(float(v), 2) for v in sub_1m["소입로 온도 2 Zone"].ffill().bfill()]
m_z3 = [round(float(v), 2) for v in sub_1m["소입로 온도 3 Zone"].ffill().bfill()]
m_z4 = [round(float(v), 2) for v in sub_1m["소입로 온도 4 Zone"].ffill().bfill()]
m_op1 = [round(float(v), 1) for v in sub_1m["소입1존 OP"].ffill().bfill()]
m_cp = [round(float(v), 4) for v in sub_1m["소입로 CP 값"].ffill().bfill()]
m_salt = [round(float(v), 2) for v in sub_1m["솔트조 온도 1 Zone"].ffill().bfill()]

payload = {
    "t": m_t, "z1": m_z1, "z2": m_z2, "z3": m_z3, "z4": m_z4,
    "op1": m_op1, "cp": m_cp, "salt": m_salt,
    "zoom_s": zoom_sec, "zoom_z2": zoom_z2,
    "z2_mean": round(z2_mean, 3),
    "ucl_imr": round(ucl_imr, 3), "lcl_imr": round(lcl_imr, 3),
    "ucl_all": round(ucl_all, 3), "lcl_all": round(lcl_all, 3),
    "ooc_imr_pct": round(ooc_imr_pct, 1),
    "ratio": round(z2_overall_std / sigma_imr_1s, 1),
    "sigma_imr": round(sigma_imr_1s, 4),
    "sigma_all": round(z2_overall_std, 4),
}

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
  .card {{ background: var(--card); border: 1px solid var(--border); border-radius: var(--radius); padding: 12px 14px; margin-bottom: 10px; }}
  .sec-h {{ font-size: 12.5px; font-weight: 700; margin: 0 0 4px 0; }}
  .sec-sub {{ font-size: 11px; color: var(--muted-foreground); margin: 0 0 10px 0; }}
  .flow {{ display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 6px; align-items: stretch; }}
  .step {{
    border: 1px solid var(--border); border-radius: var(--radius); padding: 8px 8px;
    background: var(--secondary); position: relative; text-align: center;
  }}
  .step.core {{ border-color: var(--chart-1); background: var(--card); }}
  .step.out {{ border-color: var(--success); background: var(--card); }}
  .step .st {{ font-size: 11px; font-weight: 700; }}
  .step .tp {{ font-size: 13px; font-weight: 700; margin: 3px 0; color: var(--chart-1); }}
  .step.out .tp {{ color: var(--success); }}
  .step .ds {{ font-size: 10px; color: var(--muted-foreground); line-height: 1.35; }}
  .flow-tags {{ display: grid; grid-template-columns: 4fr 1fr; gap: 6px; margin-top: 6px; font-size: 10.5px; }}
  .tag {{ text-align: center; padding: 4px 6px; border-radius: var(--radius); border: 1px dashed var(--border); color: var(--muted-foreground); }}
  .tag.raw {{ border-color: var(--chart-1); color: var(--foreground); }}
  .tag.xl {{ border-color: var(--success); color: var(--success); }}
  .grid2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }}
  .badge {{ display: inline-block; font-size: 10.5px; padding: 2px 7px; border-radius: 999px; font-weight: 600; margin-left: 6px; vertical-align: middle; }}
  .badge.warn {{ background: var(--destructive-surface, rgba(220,38,38,0.14)); color: var(--destructive); }}
  .leg {{ display: flex; gap: 12px; font-size: 10.5px; color: var(--muted-foreground); margin-bottom: 6px; flex-wrap: wrap; }}
  .sw {{ display: inline-block; width: 10px; height: 3px; vertical-align: middle; margin-right: 4px; border-radius: 2px; }}
  @media (max-width: 560px) {{
    .flow {{ grid-template-columns: 1fr; }}
    .flow-tags {{ grid-template-columns: 1fr; }}
    .grid2 {{ grid-template-columns: 1fr; }}
  }}
</style>
</head>
<body>
  <div class="card">
    <div class="sec-h">1) 열처리 염욕 라인 흐름과 3개 파일의 위치</div>
    <div class="sec-sub">부품 한 판(배치 = 배정번호)이 3~6시간 동안 각 온도 구간을 통과하고, 끝난 뒤 양품·불량을 검사</div>
    <div class="flow">
      <div class="step">
        <div class="st">① 세정 · 건조로</div>
        <div class="tp">68°C → 100°C</div>
        <div class="ds">세정 후 수분 제거<br>건조 1·2존 온도/OP</div>
      </div>
      <div class="step core">
        <div class="st">② 소입로 1존 (입구)</div>
        <div class="tp">~859°C</div>
        <div class="ds">차가운 부품 투입<br>출렁임 최대 · OP 82%</div>
      </div>
      <div class="step core">
        <div class="st">③ 소입로 2~4존 + CP</div>
        <div class="tp">860°C · CP 0.45</div>
        <div class="ds">정밀 보온(±0.5°C)<br>탄소 농도 제어</div>
      </div>
      <div class="step">
        <div class="st">④ 솔트조 · 컨베이어</div>
        <div class="tp">332°C → 280°C</div>
        <div class="ds">액체 소금 급랭·항온<br>변형 억제·경도 확보</div>
      </div>
      <div class="step out">
        <div class="st">⑤ 사후 품질 검사</div>
        <div class="tp">배치당 1줄</div>
        <div class="ds">총 29,902개 검사<br>양품 29,892 · 불량 10</div>
      </div>
    </div>
    <div class="flow-tags">
      <div class="tag raw"><b>data.csv</b> (1초마다 센서 기록 · 1배치 ≈ 1.3~4만 줄) → 요약한 게 <b>train.csv</b> (1배치 = 1줄)</div>
      <div class="tag xl"><b>품질데이터.xlsx</b> (결과)</div>
    </div>
  </div>

  <div class="card">
    <div class="sec-h">2) 실제 정상 배치 1개(#2 배정번호 102585, 3시간 45분)의 소입로 파형</div>
    <div class="sec-sub">입구(1존)는 부품 투입 때마다 크게 출렁이고, 2~4존은 860°C에 붙어 있음 · 아래 OP(히터 출력)는 온도가 떨어질 때마다 반대로 치솟음</div>
    <div class="leg">
      <span><span class="sw" style="background:var(--chart-1)"></span>소입로 1존 온도 (입구)</span>
      <span><span class="sw" style="background:var(--chart-2)"></span>소입로 2존 온도 (내부)</span>
      <span><span class="sw" style="background:var(--chart-3)"></span>소입로 4존 온도 (출구)</span>
      <span><span class="sw" style="background:var(--warning)"></span>소입 1존 히터 출력 OP (%)</span>
    </div>
    <svg id="s_batch" viewBox="0 0 700 215" style="width:100%;height:215px;display:block;"></svg>
  </div>

  <div class="card">
    <div class="sec-h">3) 1초 자기상관 함정 — 왜 교과서 I-MR이 오경보를 쏟는가? <span class="badge warn">정상 배치인데 이탈률 {payload['ooc_imr_pct']}%</span></div>
    <div class="sec-sub">같은 정상 배치(#2)의 소입로 2존 전체 225분 파형 · 1초 차이로 추정한 σ({payload['sigma_imr']}°C)가 실제 산포({payload['sigma_all']}°C)보다 <b>{payload['ratio']}배 작아</b> 빨간 띠가 면도날처럼 좁아짐</div>
    <div class="leg">
      <span><span class="sw" style="background:var(--foreground)"></span>소입로 2존 온도 (정상 배치)</span>
      <span><span class="sw" style="background:var(--destructive)"></span>교과서 1초 I-MR 관리한계 (폭 0.13°C — 80.2% 이탈!)</span>
      <span><span class="sw" style="background:var(--success)"></span>실제 배치 전체 ±3σ ({payload['lcl_all']}~{payload['ucl_all']}°C)</span>
    </div>
    <svg id="s_zoom" viewBox="0 0 700 185" style="width:100%;height:185px;display:block;"></svg>
  </div>

<script>
const P = {json.dumps(payload, separators=(",", ":"))};
const NS = 'http://www.w3.org/2000/svg';
function el(tag, attrs, text) {{
  const n = document.createElementNS(NS, tag);
  for (const [k,v] of Object.entries(attrs||{{}})) n.setAttribute(k, v);
  if (text !== undefined) n.textContent = text;
  return n;
}}

// Chart 2: Batch 102585 Temp (top half) + OP (bottom half)
(function() {{
  const svg = document.getElementById('s_batch');
  const W=700, ml=48, mr=16, pw=W-ml-mr;
  const maxT = P.t[P.t.length-1];
  const xs = t => ml + (t/maxT)*pw;

  // Top pane: Temp 845..875 (y=10..115)
  const ytMin=846, ytMax=872, yTop=12, yH=102;
  const ysT = v => yTop + yH - ((v-ytMin)/(ytMax-ytMin))*yH;
  [850, 860, 870].forEach(gv => {{
    const y = ysT(gv);
    svg.appendChild(el('line', {{x1:ml,y1:y,x2:W-mr,y2:y,stroke:'var(--border)','stroke-opacity':gv===860?0.6:0.3}}));
    svg.appendChild(el('text', {{x:ml-6,y:y+3.5,'text-anchor':'end','font-size':9.5,fill:'var(--muted-foreground)'}}, gv+'°C'));
  }});
  const pl = (arr, ysFn, color, w, op=1) => {{
    const pts = P.t.map((t,i)=>`${{xs(t).toFixed(1)}},${{ysFn(arr[i]).toFixed(1)}}`).join(' ');
    svg.appendChild(el('polyline', {{fill:'none',stroke:color,'stroke-width':w,'stroke-opacity':op,points:pts}}));
  }};
  pl(P.z1, ysT, 'var(--chart-1)', 1.6);
  pl(P.z2, ysT, 'var(--chart-2)', 1.4);
  pl(P.z4, ysT, 'var(--chart-3)', 1.2, 0.85);

  // Divider
  svg.appendChild(el('line', {{x1:ml,y1:122,x2:W-mr,y2:122,stroke:'var(--border)','stroke-dasharray':'3,3'}}));

  // Bottom pane: OP 0..100 (y=130..190)
  const yOpTop=130, yOpH=60;
  const ysO = v => yOpTop + yOpH - (v/100)*yOpH;
  [0, 50, 100].forEach(gv => {{
    const y = ysO(gv);
    svg.appendChild(el('line', {{x1:ml,y1:y,x2:W-mr,y2:y,stroke:'var(--border)','stroke-opacity':0.3}}));
    svg.appendChild(el('text', {{x:ml-6,y:y+3.5,'text-anchor':'end','font-size':9.5,fill:'var(--muted-foreground)'}}, gv+'%'));
  }});
  pl(P.op1, ysO, 'var(--warning)', 1.4);
  svg.appendChild(el('text', {{x:ml+4,y:118,'font-size':9.5,fill:'var(--warning)','font-weight':600}}, '▼ 소입 1존 OP (히터 출력 %) — 1존 온도가 오르면 0%로 꺼지고, 떨어지면 100%로 치솟음'));

  // X ticks
  [0, 60, 120, 180, Math.round(maxT)].forEach((m, idx) => {{
    const x = xs(m);
    const anc = idx===4 ? 'end' : idx===0 ? 'start' : 'middle';
    svg.appendChild(el('text', {{x,y:206,'text-anchor':anc,'font-size':9.5,fill:'var(--muted-foreground)'}}, m+'분'));
  }});
}})();

// Chart 3: Full 225-min 소입2존 showing razor-thin 1-sec I-MR band vs real ±3σ
(function() {{
  const svg = document.getElementById('s_zoom');
  const W=700, H=185, ml=52, mr=18, mt=12, mb=26, pw=W-ml-mr, ph=H-mt-mb;
  const vmin = Math.min(P.lcl_all, ...P.z2) - 0.25;
  const vmax = Math.max(P.ucl_all, ...P.z2) + 0.25;
  const maxT = P.t[P.t.length-1];
  const xs = t => ml + (t/maxT)*pw;
  const ys = v => mt + ph - ((v-vmin)/(vmax-vmin))*ph;

  // Overall ±3σ band (green tint)
  svg.appendChild(el('rect', {{x:ml,y:ys(P.ucl_all),width:pw,height:ys(P.lcl_all)-ys(P.ucl_all),fill:'var(--success)','fill-opacity':0.09}}));
  [P.ucl_all, P.lcl_all].forEach(v => {{
    svg.appendChild(el('line', {{x1:ml,y1:ys(v),x2:W-mr,y2:ys(v),stroke:'var(--success)','stroke-width':1.2,'stroke-dasharray':'4,3'}}));
  }});

  // I-MR 1-sec band (red tint — razor thin!)
  svg.appendChild(el('rect', {{x:ml,y:ys(P.ucl_imr),width:pw,height:Math.max(3, ys(P.lcl_imr)-ys(P.ucl_imr)),fill:'var(--destructive)','fill-opacity':0.28}}));
  [P.ucl_imr, P.lcl_imr].forEach(v => {{
    svg.appendChild(el('line', {{x1:ml,y1:ys(v),x2:W-mr,y2:ys(v),stroke:'var(--destructive)','stroke-width':1.2}}));
  }});

  // Y grid ticks
  [859.0, 860.0, 861.0].forEach(gv => {{
    const y = ys(gv);
    svg.appendChild(el('text', {{x:ml-6,y:y+3.5,'text-anchor':'end','font-size':9.5,fill:'var(--muted-foreground)'}}, gv.toFixed(1)+'°C'));
  }});

  // Callout labels
  svg.appendChild(el('text', {{x:W-mr-4,y:ys(P.ucl_all)+11,'text-anchor':'end','font-size':9.5,fill:'var(--success)','font-weight':600}}, `실제 배치 ±3σ (${{P.lcl_all.toFixed(2)}}~${{P.ucl_all.toFixed(2)}}°C)`));
  svg.appendChild(el('text', {{x:W-mr-4,y:ys(P.lcl_all)-4,'text-anchor':'end','font-size':9.5,fill:'var(--destructive)','font-weight':600}}, `가운데 빨간 띠 = 1초 I-MR 관리한계 (폭 0.13°C뿐 → 점 80.2%가 이탈)`));

  // Wave + highlight OOC segments
  const pts = P.t.map((t,i)=>`${{xs(t).toFixed(1)}},${{ys(P.z2[i]).toFixed(1)}}`).join(' ');
  svg.appendChild(el('polyline', {{fill:'none',stroke:'var(--foreground)','stroke-width':1.4,points:pts}}));
  P.t.forEach((t,i) => {{
    const v = P.z2[i];
    if (v > P.ucl_imr || v < P.lcl_imr) {{
      svg.appendChild(el('circle', {{cx:xs(t),cy:ys(v),r:1.7,fill:'var(--destructive)'}}));
    }}
  }});

  // X ticks
  [0, 60, 120, 180, Math.round(maxT)].forEach((m, idx) => {{
    const x = xs(m);
    const anc = idx===4 ? 'end' : idx===0 ? 'start' : 'middle';
    svg.appendChild(el('text', {{x,y:H-8,'text-anchor':anc,'font-size':9.5,fill:'var(--muted-foreground)'}}, m+'분'));
  }});
}})();
</script>
</body>
</html>
"""

out = REPORT / "02_process_anatomy.html"
out.write_text(html, encoding="utf-8")
print(f"Saved: {out} ({len(html):,} bytes)")
