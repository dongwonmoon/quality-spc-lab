"""
Build Step 5 interactive HTML visual:
  Card 1: 2x2 waveform anatomy of #2 (normal), #64 (4/18 worst), #99 (highest std, normal), #110 (6/15 cluster)
  Card 2: SPC remedies comparison (18 normal lots avg false-alarm rate) + Cp vs Pp distortion callout
"""
from pathlib import Path
import json

ROOT = Path("/Users/dongwon/workspace/quality-spc-lab/01-heat-treatment-spc")
REPORT = ROOT / "report"
data = json.loads((REPORT / "step5_payload.json").read_text(encoding="utf-8"))

waves = data["waves"]
multi = data["multi_spc"]

# Keep compact payload for inline HTML
w_small = {}
for k in ["2", "64", "99", "110"]:
    w = waves[k]
    w_small[k] = {
        "lot": w["lot"], "date": w["date"], "ppm": w["ppm"],
        "dur": w["dur_hr"], "sd": w["q2_std"], "d2": w["d2_span"],
        "t": w["t"], "q2": w["q2"],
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
  .card {{ background: var(--card); border: 1px solid var(--border); border-radius: var(--radius); padding: 12px 14px 10px 14px; margin-bottom: 10px; }}
  .h {{ font-size: 12.5px; font-weight: 700; margin: 0 0 3px 0; }}
  .sub {{ font-size: 10.5px; color: var(--muted-foreground); margin: 0 0 8px 0; }}
  .grid2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }}
  .mini {{ border: 1px solid var(--border); border-radius: calc(var(--radius) - 2px); padding: 7px 8px 4px 8px; background: color-mix(in srgb, var(--card) 92%, var(--foreground) 8%); }}
  .mh {{ font-size: 11px; font-weight: 700; margin: 0 0 2px 0; display: flex; justify-content: space-between; align-items: baseline; }}
  .ms {{ font-size: 9.5px; color: var(--muted-foreground); margin: 0 0 4px 0; }}
  .badge {{ font-size: 9.5px; font-weight: 600; padding: 1px 5px; border-radius: 4px; }}
  .b-ok {{ background: color-mix(in srgb, var(--success) 18%, transparent); color: var(--success); }}
  .b-bad {{ background: color-mix(in srgb, var(--destructive) 18%, transparent); color: var(--destructive); }}
  .b-warn {{ background: color-mix(in srgb, var(--warning) 18%, transparent); color: var(--warning); }}
  .cpbox {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-top: 8px; }}
  .cpitem {{ border: 1px solid var(--border); border-radius: calc(var(--radius) - 2px); padding: 7px 9px; }}
  .cplbl {{ font-size: 9.5px; color: var(--muted-foreground); margin-bottom: 2px; }}
  .cpval {{ font-size: 15px; font-weight: 700; line-height: 1.2; }}
  .cpnote {{ font-size: 9.5px; color: var(--muted-foreground); margin-top: 2px; }}
  .tip {{
    position: fixed; pointer-events: none; display: none; z-index: 20;
    background: var(--popover); color: var(--popover-foreground);
    border: 1px solid var(--border); border-radius: var(--radius);
    padding: 5px 8px; font-size: 10.5px; line-height: 1.4; box-shadow: 0 4px 12px rgba(0,0,0,0.2);
  }}
</style>
</head>
<body>
  <div class="card">
    <div class="h">1) 원시 파형 해부 — #64(최악 불량)와 #99(정상)가 거의 같은 '25분 온도 출렁임'을 보인다</div>
    <div class="sub">소입로 2존 온도 (1분 평균 · 음영 = 860 ± 1.0°C) · 짧은 배치(1.7~2.0h)에서 1회 파동이 전체 std를 부풀리며, 소입 파형만으로는 불량 원인을 단정 불가</div>
    <div class="grid2">
      <div class="mini">
        <div class="mh"><span>#2 정상 기준 (01-03 · 3.8h)</span><span class="badge b-ok">334 PPM · std 0.40°C</span></div>
        <div class="ms">135분경 작은 파동 1회 외 전 구간 ±1°C 안정</div>
        <svg id="w2" viewBox="0 0 330 108" style="width:100%;height:108px;display:block;"></svg>
      </div>
      <div class="mini">
        <div class="mh"><span>#99 산포 1위·정상 (05-31 · 1.7h)</span><span class="badge b-warn">206 PPM · std 1.02°C</span></div>
        <div class="ms">0~30분 큰 파동(+2.3→−3.2°C) 1회 후 안정 · 불량은 정상</div>
        <svg id="w99" viewBox="0 0 330 108" style="width:100%;height:108px;display:block;"></svg>
      </div>
      <div class="mini">
        <div class="mh"><span>#64 최악 불량 (04-18 · 2.0h)</span><span class="badge b-bad">3,685 PPM · std 0.81°C</span></div>
        <div class="ms">25~50분 #99와 거의 같은 파동(+2.2→−2.4°C) 1회 후 안정</div>
        <svg id="w64" viewBox="0 0 330 108" style="width:100%;height:108px;display:block;"></svg>
      </div>
      <div class="mini">
        <div class="mh"><span>#110 연속 사고 (06-15 · 4.2h)</span><span class="badge b-bad">1,727 PPM · std 0.79°C</span></div>
        <div class="ms">4.2시간 중 0~35분 · 150~185분 큰 파동 2회 반복</div>
        <svg id="w110" viewBox="0 0 330 108" style="width:100%;height:108px;display:block;"></svg>
      </div>
    </div>
  </div>

  <div class="card">
    <div class="h">2) 1초 센서 오경보 처방 비교 (정상 18개 배치 평균) & 공정능력(Cp) 착시</div>
    <div class="sub">5분 간격 점추출이 실제 산포(0.54°C)를 보존하면서 오경보를 84.9% → 4.0%로 절감 (15분 평균은 파동 자체를 지워 산포 40% 과소평가)</div>
    <svg id="bar" viewBox="0 0 700 175" style="width:100%;height:175px;display:block;"></svg>
    <div class="cpbox">
      <div class="cpitem">
        <div class="cplbl">교과서 1초 단기 Cp (예시 공차 ±3°C)</div>
        <div class="cpval" style="color:var(--destructive)">45.07</div>
        <div class="cpnote">MR/d₂가 σ를 18.2배 과소추정 → 심각한 과대착시</div>
      </div>
      <div class="cpitem">
        <div class="cplbl">5분 점추출 교정 Cp (예시 공차 ±3°C)</div>
        <div class="cpval" style="color:var(--success)">2.68</div>
        <div class="cpnote">자기상관 제거 후 실제 Pp(2.49)와 거의 일치</div>
      </div>
      <div class="cpitem">
        <div class="cplbl">15분 블록평균 함정 (예시 공차 ±3°C)</div>
        <div class="cpval" style="color:var(--warning)">5.70</div>
        <div class="cpnote">17분 열주기 파동을 뭉개버려 실제 변동 소실</div>
      </div>
    </div>
  </div>
  <div id="tip" class="tip"></div>
<script>
const WAVES = {json.dumps(w_small, separators=(",", ":"))};
const MULTI = {json.dumps(multi, separators=(",", ":"))};
const NS = 'http://www.w3.org/2000/svg';
const tip = document.getElementById('tip');
function el(tag, attrs, text) {{
  const n = document.createElementNS(NS, tag);
  for (const [k,v] of Object.entries(attrs||{{}})) n.setAttribute(k, v);
  if (text !== undefined) n.textContent = text;
  return n;
}}

function drawWave(svgId, key, strokeVar) {{
  const svg = document.getElementById(svgId);
  const w = WAVES[key];
  const W=330, H=108, ml=34, mr=10, mt=8, mb=18, pw=W-ml-mr, ph=H-mt-mb;
  const ymin=856.5, ymax=863.0;
  const tmax = Math.max(1, w.t[w.t.length-1]);
  const xs = t => ml + (t/tmax)*pw;
  const ys = v => mt + ph - ((v-ymin)/(ymax-ymin))*ph;

  // ±1C band
  svg.appendChild(el('rect', {{x:ml, y:ys(861), width:pw, height:ys(859)-ys(861), fill:'var(--success)', 'fill-opacity':0.10}}));
  [857, 860, 863].forEach(gv => {{
    const y = ys(gv);
    svg.appendChild(el('line', {{x1:ml, y1:y, x2:W-mr, y2:y, stroke:'var(--border)', 'stroke-opacity':gv===860?0.6:0.3, 'stroke-dasharray':gv===860?'3,2':'none'}}));
    svg.appendChild(el('text', {{x:ml-4, y:y+3, 'text-anchor':'end', 'font-size':8.5, fill:'var(--muted-foreground)'}}, gv+'°'));
  }});

  const pts = w.t.map((t,i) => `${{xs(t).toFixed(1)}},${{ys(w.q2[i]).toFixed(1)}}`).join(' ');
  svg.appendChild(el('polyline', {{fill:'none', stroke:strokeVar, 'stroke-width':1.5, points:pts}}));

  // Highlight matching ~25-min swing on #99 and #64
  if (key === '99') {{
    const x1 = xs(3), x2 = xs(30);
    svg.appendChild(el('rect', {{x:x1, y:mt, width:x2-x1, height:ph, fill:'var(--warning)', 'fill-opacity':0.12}}));
    svg.appendChild(el('text', {{x:x2+4, y:mt+11, 'font-size':8.5, fill:'var(--warning)', 'font-weight':600}}, '유사한 25분 파동'));
  }}
  if (key === '64') {{
    const x1 = xs(23), x2 = xs(50);
    svg.appendChild(el('rect', {{x:x1, y:mt, width:x2-x1, height:ph, fill:'var(--destructive)', 'fill-opacity':0.12}}));
    svg.appendChild(el('text', {{x:x2+4, y:mt+11, 'font-size':8.5, fill:'var(--destructive)', 'font-weight':600}}, '유사한 25분 파동'));
  }}

  // X ticks
  const ticks = [0, Math.round(tmax/2), tmax];
  ticks.forEach((tv, idx) => {{
    const anc = idx===0?'start':idx===2?'end':'middle';
    svg.appendChild(el('text', {{x:xs(tv), y:H-4, 'text-anchor':anc, 'font-size':8.5, fill:'var(--muted-foreground)'}}, tv+'분'));
  }});
}}

drawWave('w2', '2', 'var(--success)');
drawWave('w99', '99', 'var(--warning)');
drawWave('w64', '64', 'var(--destructive)');
drawWave('w110', '110', 'var(--destructive)');

// Chart 2: Horizontal bar chart of mean false-alarm OOC % across 18 normal lots
(function() {{
  const svg = document.getElementById('bar');
  const W=700, H=175, ml=118, mr=165, mt=8, mb=20, pw=W-ml-mr, ph=H-mt-mb;
  const n = MULTI.length;
  const rh = ph / n;
  const xs = v => ml + (v/100)*pw;

  [0, 25, 50, 75, 100].forEach(gv => {{
    const x = xs(gv);
    svg.appendChild(el('line', {{x1:x, y1:mt, x2:x, y2:mt+ph, stroke:'var(--border)', 'stroke-opacity':0.3}}));
    svg.appendChild(el('text', {{x, y:H-5, 'text-anchor':'middle', 'font-size':9, fill:'var(--muted-foreground)'}}, gv+'%'));
  }});

  MULTI.forEach((d, i) => {{
    const y = mt + i*rh + 3;
    const bh = rh - 7;
    const col = d.ooc > 15 ? 'var(--destructive)' : (d.label.includes('15분') ? 'var(--warning)' : 'var(--success)');
    svg.appendChild(el('text', {{x:ml-8, y:y+bh/2+3.5, 'text-anchor':'end', 'font-size':10, fill:'var(--foreground)', 'font-weight':d.label.includes('5분 점추출')?700:400}}, d.label));
    const bar = el('rect', {{x:ml, y:y, width:Math.max(2, xs(d.ooc)-ml), height:bh, rx:3, fill:col, 'fill-opacity':d.label.includes('5분 점추출')?0.95:0.75}});
    svg.appendChild(bar);
    const note = d.label.includes('15분')
      ? `${{d.ooc.toFixed(1)}}%  (주의: sd ${{d.sd.toFixed(2)}}°C로 소실)`
      : `${{d.ooc.toFixed(1)}}%  (ACF₁=${{d.acf1>=0?'+':''}}${{d.acf1.toFixed(2)}}, sd=${{d.sd.toFixed(2)}}°C)`;
    svg.appendChild(el('text', {{x:xs(d.ooc)+6, y:y+bh/2+3.5, 'font-size':9.5, fill:'var(--muted-foreground)', 'font-weight':d.label.includes('5분 점추출')?700:400}}, note));
  }});
}})();
</script>
</body>
</html>
"""

out = REPORT / "04_waveform_and_spc_remedy.html"
out.write_text(html, encoding="utf-8")
print(f"Saved: {out} ({len(html):,} bytes)")
