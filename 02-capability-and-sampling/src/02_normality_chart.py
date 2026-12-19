"""
Build Episode 2 Part 1 interactive HTML visual:
  Card 1: 3 real non-normal distribution shapes from our heat-treatment sensors vs Normal curve
  Card 2: Textbook Normal Ppk vs ISO 22514 Non-parametric Ppk vs Actual Empirical Excursion Rate (PPM)
"""
from pathlib import Path
import json

ROOT = Path("/Users/dongwon/workspace/quality-spc-lab/02-capability-and-sampling")
REPORT = ROOT / "report"
data = json.loads((REPORT / "part1_normality_payload.json").read_text(encoding="utf-8"))

panels = {
    "d2": data["건조로 온도 2 Zone"],
    "q2": data["소입로 온도 2 Zone"],
    "op1": data["소입1존 OP"],
}

comp = [
    data["건조로 온도 2 Zone"]["meta"],
    data["소입로 온도 2 Zone"]["meta"],
    data["소입로 온도 1 Zone"]["meta"],
    data["소입로 CP 값"]["meta"],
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
  .card {{ background: var(--card); border: 1px solid var(--border); border-radius: var(--radius); padding: 12px 14px 10px 14px; margin-bottom: 10px; }}
  .h {{ font-size: 12.5px; font-weight: 700; margin: 0 0 3px 0; }}
  .sub {{ font-size: 10.5px; color: var(--muted-foreground); margin: 0 0 8px 0; }}
  .grid3 {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }}
  .mini {{ border: 1px solid var(--border); border-radius: calc(var(--radius) - 2px); padding: 7px 8px 4px 8px; background: color-mix(in srgb, var(--card) 92%, var(--foreground) 8%); }}
  .mh {{ font-size: 10.5px; font-weight: 700; margin: 0 0 2px 0; }}
  .ms {{ font-size: 9.5px; color: var(--muted-foreground); margin: 0 0 4px 0; line-height: 1.35; }}
  .leg {{ display: flex; gap: 14px; font-size: 10px; color: var(--muted-foreground); margin-bottom: 7px; flex-wrap: wrap; }}
  .sw {{ display: inline-block; width: 10px; height: 8px; border-radius: 2px; margin-right: 4px; vertical-align: middle; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 10.5px; margin-top: 4px; }}
  th {{ text-align: left; font-weight: 600; color: var(--muted-foreground); border-bottom: 1px solid var(--border); padding: 5px 6px; font-size: 9.5px; }}
  td {{ padding: 6px 6px; border-bottom: 1px solid color-mix(in srgb, var(--border) 50%, transparent); vertical-align: middle; }}
  tr:last-child td {{ border-bottom: none; }}
  .num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  .pill {{ display: inline-block; font-size: 9.5px; font-weight: 700; padding: 1.5px 6px; border-radius: 4px; white-space: nowrap; }}
  .p-bad {{ background: color-mix(in srgb, var(--destructive) 18%, transparent); color: var(--destructive); }}
  .p-warn {{ background: color-mix(in srgb, var(--warning) 18%, transparent); color: var(--warning); }}
  .p-ok {{ background: color-mix(in srgb, var(--success) 18%, transparent); color: var(--success); }}
  .note-bar {{ margin-top: 8px; padding: 7px 10px; border-radius: calc(var(--radius) - 2px); background: color-mix(in srgb, var(--warning) 10%, transparent); border: 1px solid color-mix(in srgb, var(--warning) 35%, transparent); font-size: 10px; line-height: 1.45; color: var(--foreground); }}
</style>
</head>
<body>
  <div class="card">
    <div class="h">1) 먼저 분포 모양부터 확인 — 열처리 센서들은 "예쁜 정규분포(점선)"가 아니다</div>
    <div class="sub">136개 배치 5분 점추출(n ≈ 9,800) 히스토그램 vs 같은 평균·표준편차의 정규분포 곡선(주황 점선)</div>
    <div class="leg">
      <span><span class="sw" style="background:var(--chart-2);opacity:0.75"></span>실제 데이터 히스토그램</span>
      <span><span class="sw" style="background:var(--warning);height:2px;margin-bottom:2px"></span>교과서가 가정하는 정규분포</span>
      <span><span class="sw" style="background:var(--destructive);height:2px;margin-bottom:2px"></span>예시 공정 공차 (LSL / USL)</span>
    </div>
    <div class="grid3">
      <div class="mini">
        <div class="mh">건조로 2존 (첨도 +6.5)</div>
        <div class="ms">가운데 뾰족 + 양쪽 꼬리 두꺼움<br>예시 공차: 100 ± 1.5°C</div>
        <svg id="p_d2" viewBox="0 0 210 112" style="width:100%;height:112px;display:block;"></svg>
      </div>
      <div class="mini">
        <div class="mh">소입로 2존 (첨도 +7.1)</div>
        <div class="ms">PID로 중앙 쏠림 + 25분 파동 꼬리<br>예시 공차: 860 ± 2.0°C</div>
        <svg id="p_q2" viewBox="0 0 210 112" style="width:100%;height:112px;display:block;"></svg>
      </div>
      <div class="mini">
        <div class="mh">소입 1존 OP (왜도 −1.41)</div>
        <div class="ms">100% 최대출력 벽에 쏠린 비대칭<br>(히터 제어 출력 0~100%)</div>
        <svg id="p_op1" viewBox="0 0 210 112" style="width:100%;height:112px;display:block;"></svg>
      </div>
    </div>
  </div>

  <div class="card">
    <div class="h">2) 비정규 데이터에 교과서 Ppk를 그대로 쓰면 벌어지는 일 (예시 공차 기준 검증)</div>
    <div class="sub">건조 2존은 교과서 Ppk = 1.35("합격 · 41 PPM")로 보이지만 실제 이탈률은 7,672 PPM(187배) · ISO 22514 비모수 Ppk(0.83)가 착시를 잡아냄</div>
    <table>
      <thead>
        <tr>
          <th>공정 변수 (예시 공차)</th>
          <th class="num">교과서 정규 Ppk</th>
          <th class="num">교과서 예측 이탈</th>
          <th class="num">실제 관측 이탈</th>
          <th class="num">ISO 비모수 Ppk</th>
          <th class="num">실측 환산 Ppk</th>
          <th>진단 (왜 틀렸나)</th>
        </tr>
      </thead>
      <tbody id="tbody"></tbody>
    </table>
    <div class="note-bar">
      <b>핵심 반전 (소입로 CP):</b> 극소수 극단값(0.167까지 급락)이 섞이면 <b>교과서 Ppk(0.25)도 비모수 Ppk(0.05)도 둘 다 무너집니다.</b>
      따라서 수식을 고르기 전에 <b>① 히스토그램으로 모양·이상치 확인 → ② 원인별 층별화</b>가 항상 1순위입니다.
    </div>
  </div>

<script>
const PANELS = {json.dumps(panels, separators=(",", ":"))};
const COMP = {json.dumps(comp, separators=(",", ":"))};
const NS = 'http://www.w3.org/2000/svg';
function el(tag, attrs, text) {{
  const n = document.createElementNS(NS, tag);
  for (const [k,v] of Object.entries(attrs||{{}})) n.setAttribute(k, v);
  if (text !== undefined) n.textContent = text;
  return n;
}}

function drawHist(svgId, key) {{
  const svg = document.getElementById(svgId);
  const d = PANELS[key];
  const W=210, H=112, ml=8, mr=8, mt=8, mb=18, pw=W-ml-mr, ph=H-mt-mb;
  const xmin = d.x[0], xmax = d.x[d.x.length-1];
  const ymax = Math.max(...d.hist, ...d.norm) * 1.08;
  const xs = v => ml + ((v-xmin)/(xmax-xmin))*pw;
  const ys = v => mt + ph - (v/ymax)*ph;
  const bw = pw / d.x.length;

  // Baseline
  svg.appendChild(el('line', {{x1:ml, y1:mt+ph, x2:W-mr, y2:mt+ph, stroke:'var(--border)'}}));

  // Bars
  d.x.forEach((xv, i) => {{
    const x = xs(xv) - bw/2;
    const h = (d.hist[i]/ymax)*ph;
    const outSpec = (d.meta.lsl !== undefined) && (xv < d.meta.lsl || xv > d.meta.usl);
    svg.appendChild(el('rect', {{
      x: Math.max(ml, x), y: mt+ph-h, width: Math.max(1.2, bw-0.6), height: h,
      fill: outSpec ? 'var(--destructive)' : 'var(--chart-2)',
      'fill-opacity': outSpec ? 0.9 : 0.65
    }}));
  }});

  // Normal curve
  const pts = d.x.map((xv, i) => `${{xs(xv).toFixed(1)}},${{ys(d.norm[i]).toFixed(1)}}`).join(' ');
  svg.appendChild(el('polyline', {{fill:'none', stroke:'var(--warning)', 'stroke-width':1.5, 'stroke-dasharray':'4,2', points:pts}}));

  // Spec lines
  if (d.meta.lsl !== undefined) {{
    [d.meta.lsl, d.meta.usl].forEach(sv => {{
      const x = xs(sv);
      svg.appendChild(el('line', {{x1:x, y1:mt, x2:x, y2:mt+ph, stroke:'var(--destructive)', 'stroke-width':1.1, 'stroke-dasharray':'2,2'}}));
    }});
    svg.appendChild(el('text', {{x:xs(d.meta.lsl), y:H-4, 'text-anchor':'middle', 'font-size':8.5, fill:'var(--destructive)'}}, d.meta.lsl));
    svg.appendChild(el('text', {{x:xs(d.meta.target), y:H-4, 'text-anchor':'middle', 'font-size':8.5, fill:'var(--muted-foreground)'}}, d.meta.target));
    svg.appendChild(el('text', {{x:xs(d.meta.usl), y:H-4, 'text-anchor':'middle', 'font-size':8.5, fill:'var(--destructive)'}}, d.meta.usl));
  }} else {{
    [0, 50, 100].forEach((tv, idx) => {{
      const anc = idx===0?'start':idx===2?'end':'middle';
      svg.appendChild(el('text', {{x:xs(tv), y:H-4, 'text-anchor':anc, 'font-size':8.5, fill:'var(--muted-foreground)'}}, tv+'%'));
    }});
  }}
}}

drawHist('p_d2', 'd2');
drawHist('p_q2', 'q2');
drawHist('p_op1', 'op1');

// Table
const tbody = document.getElementById('tbody');
const diagMap = {{
  "건조로 온도 2 Zone": ['p-bad', '187배 과소예측 (거짓 합격)'],
  "소입로 온도 2 Zone": ['p-bad', '40배 과소예측 (꼬리 두꺼움)'],
  "소입로 온도 1 Zone": ['p-warn', '5.4배 과소예측 (열충격 꼬리)'],
  "소입로 CP 값": ['p-warn', '27배 과대경고 (극단값 혼입)'],
}};
COMP.forEach(r => {{
  const [cls, txt] = diagMap[r.col];
  const tr = document.createElement('tr');
  tr.innerHTML = `
    <td><b>${{r.label}}</b></td>
    <td class="num" style="color:${{r.ppk_norm>=1.33?'var(--success)':'var(--foreground)'}};font-weight:700">${{r.ppk_norm.toFixed(2)}}</td>
    <td class="num">${{Math.round(r.pred_ppm_norm).toLocaleString()}} PPM</td>
    <td class="num"><b>${{Math.round(r.emp_ppm_1s).toLocaleString()}} PPM</b></td>
    <td class="num" style="color:var(--chart-1);font-weight:700">${{r.ppk_iso.toFixed(2)}}</td>
    <td class="num">${{r.ppk_emp.toFixed(2)}}</td>
    <td><span class="pill ${{cls}}">${{txt}}</span></td>
  `;
  tbody.appendChild(tr);
}});
</script>
</body>
</html>
"""

out = REPORT / "01_normality_and_cpk.html"
out.write_text(html, encoding="utf-8")
print(f"Saved: {out} ({len(html):,} bytes)")
