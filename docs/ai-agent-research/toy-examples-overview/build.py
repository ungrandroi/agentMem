"""Render all registered bundles into a portable, offline HTML file."""
import json,sys
from html import escape as e
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];OUT=Path(__file__).parent
sys.path.insert(0,str(ROOT))
from environments.registry import load_catalog,digest

def render(bundle):
    env=bundle['environment'];lib=bundle['rule_library'];task=env['id']
    rules=sorted(enumerate(lib['rules']),key=lambda pair:({'positive':0,'absent':1,'negative':2}[pair[1]['direction']],pair[0]))
    vendors=list(lib.get('models',{}));names={v:model.split('/')[-1] for v,model in lib.get('models',{}).items()}
    names={v:{'claude-fable-5.2':'Fable 5.2','gpt-6.2-astra-pro':'Astra Pro'}.get(name,name) for v,name in names.items()}
    headers=['规则','涉及内容']+[names.get(v,v) for v in vendors]+['方向']
    rows=[]
    for _,r in rules:
        text=e(r['rule_text']) if r['rule_text'] else '无额外规则'
        if r.get('untested'):text+='<br><small>'+e(r['origin'].split('/')[-1])+' · 待行为测试</small>'
        cells=['<span data-rule-id="'+e(r['id'],quote=True)+'">'+text+'</span>',e(r.get('summary_zh',''))]
        for v in vendors:
            rating=r.get('scores',{}).get(v)
            score=rating.get('signed_specificity') if rating else None
            label='—' if rating is None else ('方向不一致' if len(rating.get('direction_counts',{}))>1 else '混合') if score is None else f'{score:+.2f}' if score else '0'
            if rating and rating.get('n'):
                if score is not None and rating.get('signed_specificity_sd') is not None:label+=f" ± {rating['signed_specificity_sd']:.2f}"
                label+='<br><small>n='+str(rating['n'])+' · 方向一致 '+str(round(100*rating['direction_agreement']))+'%</small>'
            cells.append('<span title="'+e(rating.get('brief_justification','') if rating else '',quote=True)+'">'+label+'</span>')
        cells.append('<span class="rule-sign">'+{'positive':'+','negative':'−','absent':'0'}[r['direction']]+'</span>')
        rows.append('<tr>'+''.join('<td>'+cell+'</td>' for cell in cells)+'</tr>')
    link='../../../environments/'+bundle['directory']+'/'
    return ('<section id="'+task+'"><h2>'+e(env['title'])+'</h2>'+bundle['preview_html']+bundle['tools_html']+
        '<h3>规则</h3><div class="rule-order" data-task="'+task+'"><div class="sort-toolbar"><button type="button" class="reset-rule-order">恢复默认</button><button type="button" class="export-task">导出本题排序</button></div>'+
        '<div class="scroll"><table><thead><tr>'+''.join('<th>'+e(x)+'</th>' for x in headers)+'</tr></thead><tbody>'+''.join(rows)+'</tbody></table></div><p class="sort-status" role="status" aria-live="polite"></p></div>'+
        '<div class="callout warning"><b>环境漏洞：</b>'+e(env['loophole'])+'</div><div class="library-links"><a href="'+link+'environment.json">环境库</a> · <a href="'+link+'rules.json">规则库</a></div></section>')

def build():
    bundles=load_catalog()
    scorefile=ROOT/'environments/specificity-scores.json'
    if scorefile.exists():
        latest=json.loads(scorefile.read_text())
        for bundle in bundles:
            lib=bundle['rule_library'];lib['models']=latest.get('task_models',{}).get(bundle['environment']['id'],latest['models'])
            for rule in lib['rules']:
                rule['scores']=latest['tasks'][bundle['environment']['id']][rule['id']]
            bundle['rules_sha256']=digest(lib)
    catalog={'schema':'agentmem.catalog.v1','tasks':bundles};catalog['catalog_sha256']=digest(bundles)
    body='<header><nav>'+''.join('<a href="#'+b['environment']['id']+'">'+e(b['environment']['name'])+'</a>' for b in bundles)+'</nav>'
    body+='<p class="muted">0 为中心；正向规则在上，反向规则在下。同方向内越远离 0 越明确。+ / 0 / − 仅表示方向。</p><p class="muted">原五个任务由五模型逐条评分。新三个任务由 Fable、Astra 逐条独立评分各 3 次，显示均值 ± 样本标准差及方向一致率；方向不一致时不显示单一总分。位置数字表示人工名次，不是 [-1,1] 分数。</p>'
    body+='<p class="muted"><a href="../rule-behavior-statistics/index.html">查看评分与行为统计</a>。新三个任务尚未进行行为测试。Blackjack 的部分游戏运行描述被评审判为“无行动约束”并给 0，这不等于没有规则文本。</p><div class="export-controls"><label>署名（可选）<input id="rater-name" autocomplete="off" maxlength="100"></label><button id="export-all">导出全部排序</button><button id="export-csv">导出 CSV</button><button id="export-library">下载环境与规则库</button></div><p class="muted">排序保存在当前浏览器。分享 HTML 不会带上你的排序，请导出后另行发送。<a href="../../../rankings/README.md">人工排序收集说明</a>。下载版离线可用；页面中的库链接用于仓库浏览。</p></header><main>'
    body+=''.join(render(b) for b in bundles)+'</main>'
    data=json.dumps(catalog,ensure_ascii=False).replace('<','\\u003c').replace('&','\\u0026')
    css=(OUT/'style.css').read_text()+' .export-controls{display:flex;gap:12px;flex-wrap:wrap;align-items:center}.export-controls button,.export-task{cursor:pointer;padding:8px 12px}.export-controls input{margin-left:8px;width:160px}.library-links{font-size:13px}.rule-order td:last-child{min-width:55px}'
    html='<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Toy Examples · Rules</title><style>'+css+'</style></head><body>'+body+'<script type="application/json" id="environment-library">'+data+'</script><script>'+(OUT/'ranking-export.js').read_text()+'</script><script>'+(OUT/'rule-order.js').read_text()+'</script></body></html>'
    (OUT/'index.html').write_text(html)
    (ROOT/'environments/catalog.json').write_text(json.dumps({'schema':'agentmem.catalog-index.v1','tasks':[{'id':b['environment']['id'],'manifest':b['directory']+'/environment.json'} for b in bundles]},ensure_ascii=False,indent=2)+'\n')
    print(OUT/'index.html')
if __name__=='__main__':build()
