"""Reading layers for a risk-oriented test design; no external assets."""

import html


PRIORITIES = {"P0": "关键结果", "P1": "分支与联动", "P2": "补充回归"}
PRIORITY_RANK = {"P0": 0, "P1": 1, "P2": 2}
SCENARIOS = {"positive": "正向", "negative": "逆向", "exception": "异常"}
BASIS_LABELS = {"explicit": "原文明示", "derived": "方法推导", "suggested": "待确认建议"}

READING_STYLE = """<style>
.hero-meta{display:none}
.wrap{max-width:1160px;padding:36px 40px 64px}
.content h2{margin-top:42px}.content h3{margin-top:32px}
.sp-stats{display:flex;flex-wrap:wrap;gap:8px;margin:18px 0}
.sp-stat,.sp-badge{display:inline-flex;align-items:center;border-radius:6px;padding:3px 9px;background:#eef2ff;color:#334155;font-size:12.5px;line-height:1.7;border:1px solid transparent;text-decoration:none}
a.sp-badge,button.sp-badge{cursor:pointer;font:inherit;font-size:12.5px}
a.sp-badge:hover,button.sp-badge:hover{filter:brightness(.96);border-color:currentColor}
.sp-p0{background:#fef2f2;color:#9f1239}.sp-p1{background:#eef2ff;color:#3730a3}.sp-p2{background:#f1f5f9;color:#475569}.sp-pending{background:#fffbeb;color:#92400e;border-color:#fde68a}
.sp-basis{background:#f8fafc;color:#475569;border:1px solid #e2e8f0;font-size:11.5px;padding:1px 7px;border-radius:5px}
.sp-basis-explicit{background:#ecfdf5;color:#065f46;border-color:#a7f3d0}
.sp-basis-suggested{background:#fffbeb;color:#92400e;border-color:#fde68a}
.sp-owner{background:#f0f9ff;color:#0369a1;border:1px solid #bae6fd;font-size:11.5px;padding:1px 7px;border-radius:5px}
.sp-lead{border-left:3px solid #0f766e;padding:15px 20px;background:#f0fdfa;border-radius:0 12px 12px 0;font-size:14.5px;line-height:1.9;margin:16px 0 22px;color:#1e293b}
.sp-prereq{border:1px solid #e2e8f0;background:#f8fafc;border-radius:10px;padding:13px 18px;margin:0 0 22px;font-size:13.5px;color:#334155}
.sp-prereq strong{display:block;font-size:13px;color:#0f172a;margin-bottom:6px}
.sp-prereq ul{margin:0;padding-left:18px}
.sp-prereq li{margin:3px 0}
.sp-route{display:grid;gap:12px;margin:16px 0 28px;counter-reset:route}
.sp-stage{display:grid;grid-template-columns:38px 1fr;gap:14px;border:1px solid #e2e8f0;border-radius:12px;padding:18px 20px;background:#fff;counter-increment:route}
.sp-stage::before{content:counter(route,decimal-leading-zero);font-size:18px;font-weight:700;color:#0f766e}
.sp-stage strong,.sp-focus strong{font-size:15.5px;color:#0f172a}.sp-stage p,.sp-focus p{margin:6px 0 10px;font-size:14px;line-height:1.85;color:#334155}
.sp-links{display:flex;flex-wrap:wrap;gap:6px 14px;font-size:12.5px;line-height:1.8}.sp-links a{text-decoration:underline;text-underline-offset:3px;border-bottom:0}
.sp-objects{color:#64748b;font-size:12.5px;margin:5px 0 10px}
.sp-focus-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;margin:14px 0 24px}
.sp-focus{padding:18px 20px;border:1px solid #e2e8f0;border-top:3px solid #be123c;border-radius:10px;background:#fff}
.sp-focus-obs{margin:8px 0 10px;padding:8px 12px;background:#f8fafc;border-left:2px solid #0f766e;border-radius:0 6px 6px 0;font-size:13px;color:#334155;line-height:1.75}
.sp-focus-obs b{color:#0f766e;font-weight:600}
.sp-q-bar{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin:10px 0 14px}
.sp-q-hint{font-size:13px;color:#64748b}
.sp-copy-btn{font:inherit;font-size:12.5px;border:1px solid #cbd5e1;border-radius:7px;padding:6px 13px;background:#fff;color:#0f172a;cursor:pointer;transition:background .15s,border-color .15s}
.sp-copy-btn:hover{background:#f8fafc;border-color:#94a3b8}
.sp-q-list{display:grid;gap:10px;margin:10px 0 24px;counter-reset:qnum}
.sp-q-item{display:grid;grid-template-columns:30px 1fr;gap:12px;border:1px solid #fde68a;border-left:4px solid #d97706;border-radius:10px;padding:14px 18px;background:#fffdf5;counter-increment:qnum}
.sp-q-item::before{content:counter(qnum);font-size:14px;font-weight:700;color:#b45309;padding-top:2px}
.sp-q-head{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:6px}
.sp-q-text{font-size:14.5px;font-weight:600;color:#1e293b;margin:0 0 6px;line-height:1.75}
.sp-q-reason{font-size:13px;color:#475569;margin:0 0 8px;line-height:1.8}
.sp-mod-link{font-weight:600;border-bottom:1px dashed currentColor}
.sp-mod-dist{display:flex;flex-wrap:wrap;gap:5px}
.sp-toolbar{display:flex;flex-direction:column;gap:10px;margin:16px 0 20px;padding:14px 16px;border:1px solid #e2e8f0;border-radius:12px;background:#f8fafc}
.sp-toolbar-row{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.sp-filter-group{display:inline-flex;align-items:center;gap:6px;flex-wrap:wrap}
.sp-filter-group+.sp-filter-group{padding-left:10px;border-left:1px solid #cbd5e1}
.sp-toolbar button{font:inherit;font-size:12.5px;border:1px solid #cbd5e1;border-radius:7px;padding:6px 11px;background:#fff;color:#334155;cursor:pointer;transition:background .15s,border-color .15s}
.sp-toolbar button:hover{background:#f1f5f9}
.sp-toolbar button.sp-active{background:#1e293b;color:#fff;border-color:#1e293b}
.sp-search{flex:1;min-width:190px;max-width:340px;font:inherit;font-size:13px;padding:6px 11px;border:1px solid #cbd5e1;border-radius:7px;background:#fff;color:#0f172a}
.sp-search:focus{outline:2px solid #93c5fd;border-color:#3b82f6}
.sp-filter-status{font-size:12.5px;color:#475569;margin-left:auto}
.sp-empty-filter{padding:20px;border:1px dashed #cbd5e1;border-radius:10px;background:#f8fafc;color:#475569;font-size:14px;text-align:center;margin:14px 0}
.sp-module-meta{display:flex;align-items:center;flex-wrap:wrap;gap:6px;margin:8px 0 14px;scroll-margin-top:24px}
.sp-group{margin:12px 0;border:1px solid #e2e8f0;border-radius:10px;background:#fff;overflow:hidden}
.sp-group>summary{cursor:pointer;padding:13px 18px;background:#f8fafc;font-weight:600;font-size:13.5px;color:#334155}
.sp-group>summary span{font-weight:400;color:#64748b;margin-left:8px}
.sp-point{padding:18px 20px;border-top:1px solid #e2e8f0;scroll-margin-top:24px}
.sp-point:target{box-shadow:inset 4px 0 #0f766e;background:#f0fdfa}
.sp-point-title{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:10px}
.sp-point-title strong{font-size:15px;color:#0f172a}.sp-point-title small{color:#64748b;font-size:12.5px}
.sp-precond{margin:0 0 10px;padding:7px 12px;background:#f8fafc;border-radius:7px;font-size:13px;color:#475569;line-height:1.7}
.sp-point-body{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:18px;font-size:14px;line-height:1.9;overflow-wrap:anywhere;color:#1e293b}
.sp-point-body p{margin:4px 0}.sp-label{font-size:11.5px;color:#64748b;font-weight:600;display:block;margin-bottom:2px}
.sp-expected{border-left:2px solid #cbd5e1;padding-left:14px}.sp-expected.sp-unconfirmed{border-color:#f59e0b;background:#fffbeb;padding:8px 14px;border-radius:0 8px 8px 0}
.sp-data{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin-top:10px;font-size:12.5px;color:#475569}
.sp-data-chip{display:inline-block;background:#f1f5f9;border:1px solid #e2e8f0;border-radius:5px;padding:2px 8px;color:#334155;font-size:12px}
.sp-reason{font-size:12.5px;color:#475569;margin-top:10px;line-height:1.8}.sp-method{font-size:12px;color:#64748b;margin-top:6px}
.sp-point[hidden],.sp-group[hidden],.sp-module-block[hidden],.content h3[hidden]{display:none!important}
@media(max-width:760px){.wrap{padding:24px 18px}.sp-focus-grid,.sp-point-body{grid-template-columns:1fr}.sp-stage{padding:15px;gap:9px}.sp-point{padding:15px}.sp-expected{padding-left:10px}.sp-filter-status{margin-left:0}}
@media print{.sp-toolbar,.sp-copy-btn,.sp-empty-filter{display:none!important}.sp-point,.sp-group,.sp-module-block,.content h3[hidden]{display:block!important}.sp-point,.sp-q-item{break-inside:avoid}.sp-focus-grid{display:block}.sp-focus{margin-bottom:12px}.sp-group::details-content{content-visibility:visible!important;display:block!important}}
</style>"""

READING_SCRIPT = """<script>
(function(){
  var state={priority:'all',scenario:'all',query:''};
  function groups(){return Array.from(document.querySelectorAll('.sp-group'));}
  function points(){return Array.from(document.querySelectorAll('.sp-point'));}
  function applyFilters(){
    var total=0,shown=0;
    var q=state.query.trim().toLowerCase();
    var active=state.priority!=='all'||state.scenario!=='all'||q!=='';
    points().forEach(function(el){
      total++;
      var matchPriority=state.priority==='all'||(state.priority==='pending'?el.dataset.pending==='true':el.dataset.priority===state.priority);
      var matchScenario=state.scenario==='all'||el.dataset.scenario===state.scenario;
      var matchQuery=!q||el.textContent.toLowerCase().indexOf(q)!==-1;
      var visible=matchPriority&&matchScenario&&matchQuery;
      el.hidden=!visible;
      if(visible)shown++;
    });
    groups().forEach(function(group){
      var visiblePoints=group.querySelectorAll('.sp-point:not([hidden])').length;
      group.hidden=visiblePoints===0;
      if(active&&visiblePoints>0)group.open=true;
    });
    document.querySelectorAll('.sp-module-block').forEach(function(mod){
      var visiblePoints=mod.querySelectorAll('.sp-point:not([hidden])').length;
      mod.hidden=visiblePoints===0;
      var prev=mod.previousElementSibling;
      if(prev&&prev.tagName==='H3')prev.hidden=mod.hidden;
    });
    document.querySelectorAll('[data-sp-filter-priority]').forEach(function(btn){
      btn.classList.toggle('sp-active',btn.dataset.spFilterPriority===state.priority);
    });
    document.querySelectorAll('[data-sp-filter-scenario]').forEach(function(btn){
      btn.classList.toggle('sp-active',btn.dataset.spFilterScenario===state.scenario);
    });
    var status=document.querySelector('[data-sp-count]');
    if(status)status.textContent=active?('当前匹配 '+shown+' / '+total+' 个测试点'):('共 '+total+' 个测试点');
    var reset=document.querySelector('[data-sp-reset]');
    if(reset)reset.hidden=!active;
    var empty=document.querySelector('[data-sp-empty]');
    if(empty)empty.hidden=shown>0;
  }
  function resetFilters(restoreFold){
    state={priority:'all',scenario:'all',query:''};
    var input=document.querySelector('[data-sp-search]');
    if(input)input.value='';
    applyFilters();
    if(restoreFold){
      groups().forEach(function(group){group.open=group.dataset.defaultOpen==='true';});
    }
  }
  function openTarget(target){
    if(!target||!target.classList.contains('sp-point'))return;
    if(target.hidden)resetFilters(false);
    var parent=target.closest('details');if(parent)parent.open=true;
    target.scrollIntoView({block:'start'});
  }
  function reveal(){
    var id;try{id=decodeURIComponent(location.hash.slice(1));}catch(e){return;}
    var target=document.getElementById(id);
    if(target&&target.classList.contains('sp-point'))openTarget(target);
  }
  function copyText(text,btn){
    function done(){
      var orig=btn.dataset.origLabel||btn.textContent;
      btn.dataset.origLabel=orig;
      btn.textContent='已复制到剪贴板';
      setTimeout(function(){btn.textContent=orig;},2000);
    }
    if(navigator.clipboard&&navigator.clipboard.writeText){
      navigator.clipboard.writeText(text).then(done).catch(function(){fallbackCopy(text,done);});
    }else{fallbackCopy(text,done);}
  }
  function fallbackCopy(text,done){
    var ta=document.createElement('textarea');
    ta.value=text;ta.style.position='fixed';ta.style.opacity='0';
    document.body.appendChild(ta);ta.select();
    try{document.execCommand('copy');done();}catch(e){}
    document.body.removeChild(ta);
  }
  document.addEventListener('click',function(event){
    var button=event.target.closest('[data-sp-view]');
    if(button){
      if(button.dataset.spView==='focus'&&state.priority==='all'&&state.scenario==='all'&&!state.query){
        groups().forEach(function(group){group.open=group.dataset.defaultOpen==='true';});
      }else{
        groups().forEach(function(group){group.open=button.dataset.spView==='all'||group.dataset.defaultOpen==='true';});
      }
      return;
    }
    var pf=event.target.closest('[data-sp-filter-priority]');
    if(pf){
      state.priority=pf.dataset.spFilterPriority;
      applyFilters();
      if(pf.dataset.spScroll==='true'){
        var anchor=document.getElementById('sp-points-toolbar');
        if(anchor)anchor.scrollIntoView({block:'start'});
      }
      return;
    }
    var sf=event.target.closest('[data-sp-filter-scenario]');
    if(sf){state.scenario=sf.dataset.spFilterScenario;applyFilters();return;}
    var reset=event.target.closest('[data-sp-reset]');
    if(reset){resetFilters(true);return;}
    var copyBtn=event.target.closest('[data-sp-copy-questions]');
    if(copyBtn){
      var items=Array.from(document.querySelectorAll('.sp-q-item'));
      var lines=['【待确认问题清单】'];
      items.forEach(function(item,idx){
        var tags=Array.from(item.querySelectorAll('.sp-q-head span')).map(function(s){return s.textContent.trim();}).filter(Boolean);
        var q=item.querySelector('.sp-q-text');
        var r=item.querySelector('.sp-q-reason');
        var links=Array.from(item.querySelectorAll('.sp-links a')).map(function(a){return a.textContent.trim();});
        lines.push((idx+1)+'. '+(tags.length?'['+tags.join('｜')+'] ':'')+(q?q.textContent.trim():''));
        if(r)lines.push('   '+r.textContent.trim());
        if(links.length)lines.push('   关联检查：'+links.join('；'));
      });
      copyText(lines.join('\\n'),copyBtn);
      return;
    }
    var link=event.target.closest('a[href^="#sp-point-"]');
    if(link){
      var target=document.getElementById(link.hash.slice(1));
      if(target)openTarget(target);
      return;
    }
    var modLink=event.target.closest('a[href^="#sp-mod-"]');
    if(modLink){
      var modAnchor=document.getElementById(modLink.hash.slice(1));
      var modBlock=modAnchor?modAnchor.closest('.sp-module-block'):null;
      if(modBlock&&modBlock.hidden)resetFilters(false);
    }
  });
  document.addEventListener('input',function(event){
    if(event.target.matches('[data-sp-search]')){
      state.query=event.target.value||'';
      applyFilters();
    }
  });
  window.addEventListener('hashchange',reveal);
  var previous=[],savedState=null;
  window.addEventListener('beforeprint',function(){
    savedState={priority:state.priority,scenario:state.scenario,query:state.query};
    previous=groups().map(function(group){return group.open;});
    resetFilters(false);
    groups().forEach(function(group){group.open=true;});
  });
  window.addEventListener('afterprint',function(){
    if(savedState){
      state=savedState;
      var input=document.querySelector('[data-sp-search]');
      if(input)input.value=state.query;
      applyFilters();
    }
    groups().forEach(function(group,index){if(index<previous.length)group.open=previous[index];});
  });
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',function(){applyFilters();reveal();});
  else{applyFilters();reveal();}
})();
</script>"""


def escape(value):
    return html.escape(str(value), quote=True).replace("\n", "<br>")


def point_anchor(point):
    return "sp-point-" + point["id"].lower()


def module_anchor(module):
    return "sp-mod-" + module["id"].lower()


def point_links(identities, points):
    links = []
    for identity in identities:
        point = points[identity]
        suffix = "（待确认）" if point["status"] != "ready" else ""
        links.append('<a href="#%s">%s%s</a>' % (
            point_anchor(point), escape(point["title"]), suffix))
    return '<div class="sp-links">' + "".join(links) + '</div>'


def render_stats(plan):
    pieces = ['<div class="sp-stats"><span class="sp-stat">%s 个模块 · %s 个测试点</span>' % (
        len(plan['modules']), len(plan['test_points']))]
    for priority in PRIORITIES:
        count = sum(p['priority'] == priority for p in plan['test_points'])
        if count:
            pieces.append(
                '<button type="button" class="sp-badge sp-%s" data-sp-filter-priority="%s" data-sp-scroll="true">%s · %s</button>'
                % (priority.lower(), priority, priority, count)
            )
    pending = sum(p['status'] != 'ready' for p in plan['test_points'])
    if pending:
        if plan.get('questions'):
            pieces.append('<a class="sp-badge sp-pending" href="#sp-questions">其中待确认 · %s</a>' % pending)
        else:
            pieces.append('<button type="button" class="sp-badge sp-pending" data-sp-filter-priority="pending" data-sp-scroll="true">其中待确认 · %s</button>' % pending)
    return ''.join(pieces) + '</div>'


def render_approach(plan, plain=False):
    approach = plan["test_approach"]
    modules = {m["id"]: m for m in plan["modules"]}
    points = {p["id"]: p for p in plan["test_points"]}
    prereqs = approach.get("prerequisites") or []
    if plain:
        lines = ['## 测试思路与重点', '', escape(approach['summary']), '']
        if prereqs:
            lines += ['**测试前置准备**', '']
            lines.extend('- ' + escape(item) for item in prereqs)
            lines.append('')
        lines += ['**建议测试顺序**', '']
        for index, stage in enumerate(approach['stages'], 1):
            objects = '；'.join('、'.join(modules[m]['objects']) for m in stage['module_ids'])
            titles = '；'.join(points[p]['title'] + ('（待确认）' if points[p]['status'] != 'ready' else '')
                              for p in stage['test_point_ids'])
            lines += ['%s. **%s**：%s 对象：%s。重点检查：%s。' % (
                index, escape(stage['title']), escape(stage['intent']), escape(objects), escape(titles)), '']
        lines += ['**重点盯住的结果**', '']
        for focus in approach['focus_areas']:
            titles = '；'.join(points[p]['title'] for p in focus['test_point_ids'])
            obs = (' 观测抓手：' + escape(focus['observation'])) if focus.get('observation') else ''
            lines += ['- **%s**：%s%s 关联检查：%s。' % (
                escape(focus['title']), escape(focus['risk']), obs, escape(titles)), '']
        return lines + ['P0 关键结果；P1 分支与联动；P2 补充回归。顺序还需考虑前置依赖，待确认项先对齐预期。', '']
    lines = ['## 测试思路与重点', '', '<div class="sp-lead">%s</div>' % escape(approach["summary"]), '']
    if prereqs:
        items = ''.join('<li>%s</li>' % escape(item) for item in prereqs)
        lines += ['<div class="sp-prereq"><strong>测试前置准备</strong><ul>%s</ul></div>' % items, '']
    lines += ['**建议测试顺序**', '', '<div class="sp-route">']
    for stage in approach["stages"]:
        names = " → ".join(
            '<a href="#%s">%s</a>' % (module_anchor(modules[identity]), escape(modules[identity]["name"]))
            for identity in stage["module_ids"]
        )
        objects = "；".join("、".join(modules[identity]["objects"]) for identity in stage["module_ids"])
        lines.extend(['<div class="sp-stage"><div>', '<strong>%s</strong>' % escape(stage["title"]),
                      '<p>%s</p>' % escape(stage["intent"]),
                      '<div class="sp-objects">%s<br>对象：%s</div>' % (names, escape(objects)),
                      point_links(stage["test_point_ids"], points), '</div></div>'])
    lines.extend(['</div>', '', '**重点盯住的结果**', '', '<div class="sp-focus-grid">'])
    for focus in approach["focus_areas"]:
        block = ['<div class="sp-focus"><strong>%s</strong>' % escape(focus["title"]),
                 '<p>%s</p>' % escape(focus["risk"])]
        if focus.get("observation"):
            block.append('<div class="sp-focus-obs"><b>观测抓手：</b>%s</div>' % escape(focus["observation"]))
        block.extend([point_links(focus["test_point_ids"], points), '</div>'])
        lines.extend(block)
    lines.extend(['</div>', '', 'P0 关键结果；P1 分支与联动；P2 补充回归。优先级是依据改动与失败影响作出的测试判断，执行顺序还需考虑前置依赖。待确认项先对齐预期。', ''])
    return lines


def _question_entries(plan):
    points_by_q = {}
    for point in plan["test_points"]:
        for qid in point["question_ids"]:
            points_by_q.setdefault(qid, []).append(point)
    modules_by_req = {}
    for module in plan.get("modules", []):
        for req_id in module["requirement_ids"]:
            modules_by_req.setdefault(req_id, []).append(module)
    entries = []
    for index, question in enumerate(plan["questions"]):
        linked_points = points_by_q.get(question["id"], [])
        if linked_points:
            best = min(linked_points, key=lambda p: PRIORITY_RANK.get(p["priority"], 9))["priority"]
            rank = PRIORITY_RANK.get(best, 9)
        else:
            best = None
            rank = 9
        affected_modules = []
        seen_mod = set()
        for req_id in question["requirement_ids"]:
            for mod in modules_by_req.get(req_id, []):
                if mod["id"] not in seen_mod:
                    seen_mod.add(mod["id"])
                    affected_modules.append(mod)
        entries.append((rank, index, question, best, linked_points, affected_modules))
    entries.sort(key=lambda item: (item[0], item[1]))
    return entries


def render_questions(plan, plain=False):
    if not plan["questions"]:
        return []
    entries = _question_entries(plan)
    points = {p["id"]: p for p in plan["test_points"]}
    if plain:
        lines = ['## 待确认问题', '']
        for idx, (_, _, question, best, linked_points, affected_modules) in enumerate(entries, 1):
            tags = []
            if best:
                tags.append(('阻塞 ' if best == 'P0' else '影响 ') + best)
            if question.get("owner"):
                tags.append('待' + question["owner"] + '确认')
            prefix = ('[' + '｜'.join(tags) + '] ') if tags else ''
            lines.append('%s. %s**%s**' % (idx, escape(prefix), escape(question["question"])))
            lines.append('   原因：%s' % escape(question["reason"]))
            if linked_points:
                lines.append('   关联测试点：%s' % escape('；'.join(p["title"] for p in linked_points)))
            elif affected_modules:
                lines.append('   涉及模块：%s' % escape('、'.join(m["name"] for m in affected_modules)))
            lines.append('')
        return lines

    lines = [
        '## 待确认问题', '',
        '<div id="sp-questions" class="sp-q-bar"><span class="sp-q-hint">共 %s 项需与产品／开发对齐，按影响级别排序；确认前不冒充验收预期。</span>'
        '<button type="button" class="sp-copy-btn" data-sp-copy-questions>复制问题清单</button></div>' % len(entries),
        '<div class="sp-q-list">',
    ]
    for _, _, question, best, linked_points, affected_modules in entries:
        badges = []
        if best:
            label = ('阻塞 ' if best == 'P0' else '影响 ') + best
            badges.append('<span class="sp-badge sp-%s">%s</span>' % (best.lower(), label))
        else:
            badges.append('<span class="sp-badge sp-pending">范围待确认</span>')
        if question.get("owner"):
            badges.append('<span class="sp-owner">待%s确认</span>' % escape(question["owner"]))
        lines.append('<div class="sp-q-item"><div>')
        lines.append('<div class="sp-q-head">%s</div>' % ''.join(badges))
        lines.append('<p class="sp-q-text">%s</p>' % escape(question["question"]))
        lines.append('<p class="sp-q-reason">原因：%s</p>' % escape(question["reason"]))
        if linked_points:
            lines.append(point_links([p["id"] for p in linked_points], points))
        elif affected_modules:
            mod_links = ''.join('<a href="#%s">%s</a>' % (module_anchor(m), escape(m["name"])) for m in affected_modules)
            lines.append('<div class="sp-links">%s</div>' % mod_links)
        lines.append('</div></div>')
    lines.extend(['</div>', ''])
    return lines


def render_modules_table(plan, plain=False):
    modules = plan["modules"]
    if plain:
        rows = []
        for module in modules:
            pts = [p for p in plan["test_points"] if p.get("module_id") == module["id"]]
            parts = []
            for priority in PRIORITIES:
                cnt = sum(p["priority"] == priority for p in pts)
                if cnt:
                    parts.append(f"{priority}:{cnt}")
            pending = sum(p["status"] != "ready" for p in pts)
            if pending:
                parts.append(f"待确认:{pending}")
            dist = f"{len(pts)} 点（{' / '.join(parts)}）" if parts else f"{len(pts)} 点"
            rows.append((module["name"], "、".join(module["objects"]), "；".join(module["functions"]), dist))
        return rows

    lines = [
        '<table><thead><tr><th>模块</th><th>测试对象</th><th>主要功能</th><th>测试点分布</th></tr></thead><tbody>'
    ]
    for module in modules:
        pts = [p for p in plan["test_points"] if p.get("module_id") == module["id"]]
        badges = ['<span class="sp-stat">%s 点</span>' % len(pts)]
        for priority in PRIORITIES:
            cnt = sum(p["priority"] == priority for p in pts)
            if cnt:
                badges.append('<span class="sp-badge sp-%s">%s · %s</span>' % (priority.lower(), priority, cnt))
        pending = sum(p["status"] != "ready" for p in pts)
        if pending:
            badges.append('<span class="sp-badge sp-pending">待确认 · %s</span>' % pending)
        lines.append(
            '<tr><td><a class="sp-mod-link" href="#%s">%s</a></td><td>%s</td><td>%s</td><td><div class="sp-mod-dist">%s</div></td></tr>'
            % (
                module_anchor(module),
                escape(module["name"]),
                escape("、".join(module["objects"])),
                escape("；".join(module["functions"])),
                "".join(badges),
            )
        )
    lines.extend(['</tbody></table>', ''])
    return lines


def render_toolbar(plan):
    points = plan["test_points"]
    pending = sum(p["status"] != "ready" for p in points)
    p_buttons = ['<button type="button" class="sp-active" data-sp-filter-priority="all">全部 (%s)</button>' % len(points)]
    for priority in PRIORITIES:
        cnt = sum(p["priority"] == priority for p in points)
        if cnt:
            p_buttons.append('<button type="button" data-sp-filter-priority="%s">%s (%s)</button>' % (priority, priority, cnt))
    if pending:
        p_buttons.append('<button type="button" data-sp-filter-priority="pending">待确认 (%s)</button>' % pending)

    s_buttons = ['<button type="button" class="sp-active" data-sp-filter-scenario="all">全部场景</button>']
    for key, label in SCENARIOS.items():
        cnt = sum(p.get("scenario_type") == key for p in points)
        if cnt:
            s_buttons.append('<button type="button" data-sp-filter-scenario="%s">%s (%s)</button>' % (key, label, cnt))

    return [
        '<div id="sp-points-toolbar" class="sp-toolbar">',
        '<div class="sp-toolbar-row"><div class="sp-filter-group">' + ''.join(p_buttons) + '</div><div class="sp-filter-group">' + ''.join(s_buttons) + '</div></div>',
        '<div class="sp-toolbar-row">'
        '<input type="search" class="sp-search" data-sp-search placeholder="搜索测试点、功能、数据或预期..." aria-label="搜索测试点">'
        '<button type="button" data-sp-view="all">展开全部测试点</button>'
        '<button type="button" data-sp-view="focus">只展开重点与待确认</button>'
        '<button type="button" data-sp-reset hidden>重置筛选</button>'
        '<span class="sp-filter-status" data-sp-count>共 %s 个测试点</span>' % len(points)
        + '</div></div>',
        '<div class="sp-empty-filter" data-sp-empty hidden>当前筛选条件下没有匹配的测试点。<button type="button" class="sp-copy-btn" data-sp-reset style="margin-left:10px">重置筛选</button></div>',
        '',
    ]


def render_point(point, questions):
    priority = point["priority"]
    pending = point["status"] != "ready"
    basis = point.get("basis", "derived")
    basis_cls = "sp-basis"
    if basis == "explicit":
        basis_cls += " sp-basis-explicit"
    elif basis == "suggested":
        basis_cls += " sp-basis-suggested"
    expected = point["expected"] if not pending else "；".join(questions[q]["question"] for q in point["question_ids"])
    lines = [
        '<div class="sp-point" id="%s" data-priority="%s" data-scenario="%s" data-pending="%s">' % (
            point_anchor(point), priority, point["scenario_type"], "true" if pending else "false"
        ),
        '<div class="sp-point-title">',
        '<span class="sp-badge sp-%s">%s</span>' % (priority.lower(), priority),
        '<strong>%s</strong>' % escape(point["title"]),
        '<small>%s · %s</small>' % (escape(point["function"]), SCENARIOS[point["scenario_type"]]),
        '<span class="%s">%s</span>' % (basis_cls, BASIS_LABELS.get(basis, basis)),
        '</div>',
    ]
    if point["preconditions"]:
        lines.append('<div class="sp-precond"><b>前置条件：</b>%s</div>' % escape("；".join(point["preconditions"])))
    lines.extend([
        '<div class="sp-point-body"><div><span class="sp-label">验证什么</span>',
        '<p>%s</p></div>' % escape(point["action"]),
        '<div class="sp-expected%s"><span class="sp-label">%s</span><p>%s</p></div></div>' % (
            ' sp-unconfirmed' if pending else '', '待确认预期' if pending else '关键预期', escape(expected)),
    ])
    if point.get("test_data"):
        chips = ''.join('<span class="sp-data-chip">%s</span>' % escape(item) for item in point["test_data"])
        lines.append('<div class="sp-data"><span class="sp-label" style="display:inline;margin:0">关键数据：</span>%s</div>' % chips)
    lines.extend([
        '<div class="sp-reason">为何%s：%s</div>' % (priority, escape(point["priority_reason"])),
        '<div class="sp-method">方法：%s</div></div>' % escape(point["method"]),
    ])
    return lines


def render_module(points, questions, module=None):
    pending = [p for p in points if p["status"] != "ready"]
    anchor_attr = (' id="%s"' % module_anchor(module)) if module is not None else ''
    lines = ['<div class="sp-module-block">', '<div class="sp-module-meta"%s><span class="sp-stat">%s 个测试点</span>' % (anchor_attr, len(points))]
    for priority in PRIORITIES:
        count = sum(p["priority"] == priority for p in points)
        if count:
            lines.append('<span class="sp-badge sp-%s">%s · %s</span>' % (priority.lower(), priority, count))
    if pending:
        lines.append('<span class="sp-badge sp-pending">待确认 · %s</span>' % len(pending))
    lines.append('</div>')
    groups = [(priority, [p for p in points if p["priority"] == priority and p["status"] == "ready"])
              for priority in PRIORITIES]
    groups.append(('pending', sorted(pending, key=lambda p: p['priority'])))
    for kind, items in groups:
        if not items:
            continue
        opened = kind in {'P0', 'pending'}
        label = '先确认预期' if kind == 'pending' else kind + ' · ' + PRIORITIES[kind]
        lines.append('<details class="sp-group" data-default-open="%s"%s><summary>%s<span>%s 个测试点</span></summary>' % (
            str(opened).lower(), ' open' if opened else '', label, len(items)))
        for point in items:
            lines.extend(render_point(point, questions))
        lines.append('</details>')
    lines.append('</div>')
    lines.append('')
    return lines


def render_markdown_points(points, questions):
    lines = []
    for point in sorted(points, key=lambda p: p['priority']):
        pending = point['status'] != 'ready'
        expected = point['expected'] if not pending else '；'.join(questions[q]['question'] for q in point['question_ids'])
        basis = BASIS_LABELS.get(point.get('basis', 'derived'), point.get('basis', ''))
        lines += ['#### %s · %s%s' % (point['priority'], escape(point['title']), '（待确认）' if pending else ''), '',
                  '%s · %s · %s · 方法：%s' % (escape(point['function']), SCENARIOS[point['scenario_type']], basis, escape(point['method'])), '']
        if point['preconditions']:
            lines += ['前置条件：' + escape('；'.join(point['preconditions'])), '']
        lines += ['验证：' + escape(point['action']), '']
        if point.get('test_data'):
            lines += ['关键数据：' + escape('；'.join(point['test_data'])), '']
        lines += [('待确认预期：' if pending else '关键预期：') + escape(expected), '',
                  '优先级理由：' + escape(point['priority_reason']), '']
    return lines
