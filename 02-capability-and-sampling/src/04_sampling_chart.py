"""
Build Episode 2 Part 2 interactive HTML visual:
  Card 1: OC Curves (0~5,000 PPM) with actual heat-treatment lot landmarks (#64, #109, normal avg)
  Card 2: 136-lot backtest trade-off table (Defect Catch Rate vs Normal False-Rejection Rate, AOQ, ATI)
"""
from pathlib import Path
import json

ROOT = Path("/Users/dongwon/workspace/quality-spc-lab/02-capability-and-sampling")
REPORT = ROOT / "report"
data = json.loads((REPORT / "part2_sampling_payload.json").read_text(encoding="utf-8"))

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
  .leg {{ display: flex; gap: 14px; font-size: 10px; color: var(--muted-foreground); margin-bottom: 6px; flex-wrap: wrap; }}
  .ln {{ display: inline-block; width: 14px; height: 2.5px; margin-right: 4px; vertical-align: middle; border-radius: 1px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 10.5px; margin-top: 2px; }}
  th {{ text-align: left; font-weight: 600; color: var(--muted-foreground); border-bottom: 1px solid var(--border); padding: 5px 6px; font-size: 9.5px; }}
  td {{ padding: 6px 6px; border-bottom: 1px solid color-mix(in srgb, var(--border) 50%, transparent); vertical-align: middle; }}
  tr:last-child td {{ border-bottom: none; }}
  .num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  .bar-wrap {{ display: flex; align-items: center; gap: 5px; justify-content: flex-end; }}
  .bar-bg {{ width: 58px; height: 7px; border-radius: 3px; background: color-mix(in srgb, var(--border) 60%, transparent); overflow: hidden; }}
  .bar-fill {{ height: 100%; border-radius: 3px; }}
  .note-bar {{ margin-top: 8px; padding: 7px 10px; border-radius: calc(var(--radius) - 2px); background: color-mix(in srgb, var(--destructive) 10%, transparent); border: 1px solid color-mix(in srgb, var(--destructive) 32%, transparent); font-size: 10px; line-height: 1.45; }}
</style>
</head>
<body>
  <div class="card">
    <div class="h">1) 검사특성곡선(OC곡선) — 실제 열처리 사고 로트(#64·#109)는 표준 샘플링을 얼마나 쉽게 통과하나?</div>
    <div class="sub">Y축이 높을수록 고객사로 그대로 출하(합격)될 확률 · 최악 사고 #64(3,685 PPM)도 n=100, c=0에서 69%, ISO 표준(n=500, c=1)에서 45% 통과</div>
    <div class="leg">
      <span><span class="ln" style="background:var(--destructive)"></span>n=100, c=0 (현장 관행)</span>
      <span><span class="ln" style="background:var(--warning)"></span>n=500, c=1 (ISO 보통 · AQL 0.10%)</span>
      <span><span class="ln" style="background:var(--chart-1)"></span>n=315, c=0 (ISO · AQL 0.04%)</span>
      <span><span class="ln" style="background:var(--success)"></span>n=500, c=0 (ISO 초강화 · AQL 0.025%)</span>
    </div>
    <svg id="oc" viewBox="0 0 700 218" style="width:100%;height:218px;display:block;"></svg>
  </div>

  <div class="card">
    <div class="h">2) 실제 열처리 136개 로트 백테스트 — 적게 뽑으면 사고를 놓치고, 많이 뽑으면 정상 로트를 억울하게 깐다</div>
    <div class="sub">전체 612만 개 · 투입 평균 불량률 335.7 PPM (정상 128개 평균 265 PPM / 사고 8개 평균 1,496 PPM) · 정확 초기하분포 계산</div>
    <table>
      <thead>
        <tr>
          <th>샘플링 기준</th>
          <th class="num">#64(3,685 PPM)<br>통과(놓침)</th>
          <th class="num">사고 8개 로트<br>적발률 (↑좋음)</th>
          <th class="num">정상 128개 로트<br>오불합격률 (↓좋음)</th>
          <th class="num">선별 후 출하<br>AOQ (PPM)</th>
          <th class="num">총 검사율<br>ATI (%)</th>
        </tr>
      </thead>
      <tbody id="tbody"></tbody>
    </table>
    <div class="note-bar">
      <b>결론 (왜 1편 SPC가 필수인가):</b> #64(3,685 PPM)를 90% 확률로 잡으려면 최소 <b>n = 624개</b>, #109(1,990 PPM)는 <b>n = 1,156개(c=0)</b>를 뽑아야 합니다.
      초저불량률(PPM대) 양산에서는 사후 샘플링만으로 불량을 걸러낼 수 없으며, <b>공정 중 감시(SPC) + 자동 전수검사</b>가 본질적 해법입니다.
    </div>
  </div>

<script>
const DATA = {json.dumps(data, separators=(",", ":"))};
const NS = 'http://www.w3.org/2000/svg';
function el(tag, attrs, text) {{
  const n = document.createElementNS(NS, tag);
  for (const [k,v] of Object.entries(attrs||{{}})) n.setAttribute(k, v);
  if (text !== undefined) n.textContent = text;
  return n;
}}

// Chart 1: OC Curves
(function() {{
  const svg = document.getElementById('oc');
  const W=700, H=218, ml=48, mr=22, mt=16, mb=30, pw=W-ml-mr, ph=H-mt-mb;
  const xs = ppm => ml + (ppm / 5000) * pw;
  const ys = pct => mt + ph - (pct / 100) * ph;

  // Grid
  [0, 25, 50, 75, 100].forEach(gv => {{
    const y = ys(gv);
    svg.appendChild(el('line', {{x1:ml, y1:y, x2:W-mr, y2:y, stroke:'var(--border)', 'stroke-opacity':0.35}}));
    svg.appendChild(el('text', {{x:ml-6, y:y+3.5, 'text-anchor':'end', 'font-size':9.5, fill:'var(--muted-foreground)'}}, gv+'%'));
  }});
  [0, 1000, 2000, 3000, 4000, 5000].forEach(gv => {{
    const x = xs(gv);
    svg.appendChild(el('line', {{x1:x, y1:mt, x2:x, y2:mt+ph, stroke:'var(--border)', 'stroke-opacity':0.22}}));
    svg.appendChild(el('text', {{x, y:mt+ph+14, 'text-anchor':'middle', 'font-size':9.5, fill:'var(--muted-foreground)'}}, gv.toLocaleString()));
  }});
  svg.appendChild(el('text', {{x:ml+pw/2, y:H-3, 'text-anchor':'middle', 'font-size':10, fill:'var(--muted-foreground)'}}, '로트 실제 불량률 (PPM)'));
  svg.appendChild(el('text', {{x:13, y:mt+ph/2, transform:`rotate(-90 13 ${{mt+ph/2}})`, 'text-anchor':'middle', 'font-size':10, fill:'var(--muted-foreground)'}}, '합격(통과) 확률'));

  // Vertical landmarks from our actual data
  const marks = [
    {{ppm: 265, label: '정상 평균 (265)', col: 'var(--success)', dx: 4, anc: 'start', yoff: ph - 10}},
    {{ppm: 1990, label: '#109 연속사고 (1,990)', col: 'var(--warning)', dx: 4, anc: 'start', yoff: 10}},
    {{ppm: 3685, label: '#64 최악사고 (3,685)', col: 'var(--destructive)', dx: 4, anc: 'start', yoff: 10}},
  ];
  marks.forEach(m => {{
    const x = xs(m.ppm);
    svg.appendChild(el('line', {{x1:x, y1:mt, x2:x, y2:mt+ph, stroke:m.col, 'stroke-width':1.1, 'stroke-dasharray':'4,3', 'stroke-opacity':0.75}}));
    svg.appendChild(el('text', {{x:x+m.dx, y:mt+m.yoff, 'text-anchor':m.anc, 'font-size':9, 'font-weight':600, fill:m.col}}, m.label));
  }});

  // Curves
  const styles = {{
    "n=100, c=0": {{col: 'var(--destructive)', w: 2.0}},
    "n=500, c=1": {{col: 'var(--warning)', w: 2.0}},
    "n=315, c=0": {{col: 'var(--chart-1)', w: 1.8}},
    "n=500, c=0": {{col: 'var(--success)', w: 2.0}},
  }};
  Object.entries(styles).forEach(([k, st]) => {{
    const arr = DATA.oc_curves[k];
    const pts = DATA.ppm_grid.map((ppm, i) => `${{xs(ppm).toFixed(1)}},${{ys(arr[i]).toFixed(1)}}`).join(' ');
    svg.appendChild(el('polyline', {{fill:'none', stroke:st.col, 'stroke-width':st.w, points:pts}}));
  }});

  // Highlight dots at #64 (3685 PPM)
  const dots64 = [
    {{y: 69.0, col: 'var(--destructive)', txt: '69%', dx: 6, dy: -5}},
    {{y: 44.6, col: 'var(--warning)', txt: '45%', dx: 6, dy: -5}},
    {{y: 15.3, col: 'var(--success)', txt: '15%', dx: 6, dy: -6}},
  ];
  dots64.forEach(d => {{
    const x = xs(3685), y = ys(d.y);
    svg.appendChild(el('circle', {{cx:x, cy:y, r:3.8, fill:d.col, stroke:'var(--card)', 'stroke-width':1.2}}));
    svg.appendChild(el('text', {{x:x+d.dx, y:y+d.dy, 'font-size':9.5, 'font-weight':700, fill:d.col}}, d.txt));
  }});
}})();

// Table
const tbody = document.getElementById('tbody');
DATA.plans.forEach(p => {{
  const tr = document.createElement('tr');
  tr.innerHTML = `
    <td><b>${{p.name}}</b><br><span style="font-size:9px;color:var(--muted-foreground)">${{p.desc}}</span></td>
    <td class="num" style="color:${{p.pa_64>40?'var(--destructive)':'var(--foreground)'}};font-weight:700">${{p.pa_64.toFixed(1)}}%</td>
    <td class="num">
      <div class="bar-wrap">
        <span><b>${{p.catch_ooc_pct.toFixed(1)}}%</b></span>
        <div class="bar-bg"><div class="bar-fill" style="width:${{p.catch_ooc_pct}}%;background:var(--success)"></div></div>
      </div>
    </td>
    <td class="num">
      <div class="bar-wrap">
        <span style="color:${{p.false_rej_norm_pct>=10?'var(--destructive)':'var(--foreground)'}}"><b>${{p.false_rej_norm_pct.toFixed(1)}}%</b></span>
        <div class="bar-bg"><div class="bar-fill" style="width:${{Math.min(100, p.false_rej_norm_pct*3)}}%;background:var(--destructive)"></div></div>
      </div>
    </td>
    <td class="num"><b>${{p.aoq_ppm.toFixed(1)}}</b> <span style="font-size:9px;color:var(--muted-foreground)">(−${{p.defect_red_pct.toFixed(0)}}%)</span></td>
    <td class="num">${{p.ati_pct.toFixed(1)}}%</td>
  `;
  tbody.appendChild(tr);
}});
</script>
</body>
</html>
"""

out = REPORT / "02_sampling_oc_and_tradeoff.html"
out.write_text(html, encoding="utf-8")
print(f"Saved: {out} ({len(html):,} bytes)")
