"""只读本地仪表盘：仅绑定 127.0.0.1，无写接口、无实盘控制。"""
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable, Dict, Union

from .version import APP_NAME, APP_NAME_ZH, APP_VERSION

HTML = """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>SeatOne 离线交易台</title><style>
:root{--bg:#0d1117;--card:#151b23;--bd:#2a3441;--tx:#e6edf3;--mu:#8b98a9;--bl:#58a6ff;--gn:#3fb950;--yl:#d29922;}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--tx);font:14px/1.5 "Segoe UI","Microsoft YaHei",sans-serif}
.w{max-width:1180px;margin:0 auto;padding:18px 22px 40px}h1{font-size:19px;margin:0}
.b{font-size:11px;padding:3px 8px;border:1px solid var(--bd);border-radius:99px;color:var(--mu)}
.b.off{color:var(--gn);border-color:#1f4d2b}header{display:flex;gap:10px;align-items:center;border-bottom:1px solid var(--bd);padding-bottom:12px;margin-bottom:16px}
.sp{flex:1}.card{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:14px 16px;margin-bottom:14px}
h2{font-size:14px;margin:0 0 10px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:10px}
.k{color:var(--mu);font-size:11px}.v{font-size:21px;font-weight:600;font-variant-numeric:tabular-nums}
table{width:100%;border-collapse:collapse;font-size:11.5px}th,td{text-align:left;padding:6px 7px;border-bottom:1px solid var(--bd)}
th{color:var(--mu);font-weight:400}.scroll{max-height:340px;overflow:auto}.note{color:var(--mu);font-size:11px;margin-top:8px}
</style></head><body><div class="w">
<header><h1 id="title"></h1><span class="b off">严格离线 · 零付费 API · 零实盘</span><span class="sp"></span><span class="b" id="ver"></span></header>
<div class="card"><h2>合成回放摘要 <span class="b">全部数据为 SYNTHETIC 合成测试数据，非真实行情</span></h2>
<div class="grid" id="kpi"></div></div>
<div class="card"><h2>决策流（最近 40 轮）</h2><div class="scroll"><table>
<thead><tr><th>时间</th><th>行情</th><th>动作</th><th>p_up</th><th>决策理由</th><th>程序建议 / 留痕</th></tr></thead>
<tbody id="flow"></tbody></table></div></div>
<div class="card"><h2>盘后复盘</h2><div id="review"></div></div>
<div class="note">本面板只读；不含任何下单、改仓、API 调用或自动更新能力。合成数据仅用于软件验证，不构成投资建议。</div>
</div><script>
const $=i=>document.getElementById(i);
const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
async function load(){
 const r=await fetch('/api/state',{cache:'no-store'});const d=await r.json();
 $('title').textContent=d.app_name_zh;$('ver').textContent='v'+d.version;
 $('kpi').innerHTML=[['回放轮次',d.steps],['开仓次数',d.opens],['平仓次数',d.closed],['合成合计盈亏 (USD)',d.total_pnl],['留痕条数',d.records]]
  .map(([k,v])=>'<div><div class="k">'+esc(k)+'</div><div class="v">'+esc(v)+'</div></div>').join('');
 $('flow').innerHTML=(d.recent||[]).slice().reverse().map(r=>'<tr><td>'+new Date(r.ts*1000).toLocaleTimeString('zh-CN')+'</td><td>'+esc(r.regime)+'</td><td>'+esc(r.action)+'</td><td>'+esc(r.decision.p_up)+'</td><td>'+esc(r.decision.reason)+'</td><td>'+esc(r.advice.reason)+(r.advice.would_veto?' [would_veto]':'')+'</td></tr>').join('');
 $('review').innerHTML=(d.sessions||[]).map(s=>'<div class="k">'+esc(s.session_id)+' · '+s.count+' 笔 · 中位持仓 '+s.median_hold_sec+'s · 评分 '+s.score+' · '+esc(s.flags.join('/')||'无标记')+' · '+(s.sample_sufficient?'样本充足':'样本不足(<5笔，不显示胜率/PF)')+'</div>').join('')||'<div class="k">暂无已平仓记录</div>';
}
load();setInterval(load,3000);
</script></body></html>"""


class Dashboard:
    def __init__(self, state: Union[Dict, Callable[[], Dict]]):
        # 兼容两种传参：固定快照字典或每次请求取最新状态的回调。
        if callable(state):
            self.state = state
        else:
            snapshot = state
            self.state = lambda: snapshot

    def start(self) -> int:
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _send(self, code, body, ctype):
                if isinstance(body, str):
                    body = body.encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                p = self.path.split("?")[0]
                if p in ("/", "/index.html"):
                    return self._send(200, HTML, "text/html; charset=utf-8")
                if p == "/api/state":
                    return self._send(200, json.dumps(outer.state(), ensure_ascii=False), "application/json; charset=utf-8")
                return self._send(404, "Not found", "text/plain; charset=utf-8")

        srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        import threading
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        return srv.server_address[1]


def state_payload(result: Dict) -> Dict:
    from .review import score_trade, session_summary, split_sessions
    positions = [p for p in result.get("positions", []) if p.get("close_ts") is not None]
    from .models import Position
    pos_objs = [Position(**{k: v for k, v in p.items() if k in Position.__dataclass_fields__}) for p in positions]
    sessions = split_sessions(pos_objs)
    return {
        "app_name": APP_NAME,
        "app_name_zh": APP_NAME_ZH,
        "version": APP_VERSION,
        "source": "SYNTHETIC",
        "steps": result["steps"],
        "records": result["records"],
        "opens": result["opens"],
        "closed": result["closed"],
        "total_pnl": result["total_pnl"],
        "recent": result["records_detail"][-40:],
        "sessions": [session_summary(sid, ps).as_dict() if hasattr(session_summary(sid, ps), "as_dict")
                     else vars(session_summary(sid, ps)) for sid, ps in sessions.items()],
        "scores": [score_trade(p) for p in pos_objs],
    }
