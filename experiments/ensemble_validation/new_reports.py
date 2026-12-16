"""Two presentation-only reports for the locked shadow model; never fit or rewrite forecasts."""
import argparse,hashlib,html,json,math,re
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from responsive_report import STYLE,SCRIPT
from display_odds import display_values,KEYS,valid_number
from report import GROUPS,result,parse_score
from score_details import football_score
from complete_prices import freeze as priced_freeze,settle as priced_settle
from priced_choices import freeze as legacy_freeze,settle as legacy_settle

LEGACY_FILTER_SCRIPT="<script>\n(()=>{const input=document.getElementById('min-odds'),search=document.getElementById('match-search'),mbs=document.getElementById('mbs-filter'),pick=document.getElementById('pick-filter'),finished=document.getElementById('hide-finished'),started=document.getElementById('hide-started'),rows=[...document.querySelectorAll('.match-list tr')],count=document.getElementById('filter-count');\n\nfunction updateSummary(visibleRows){\n const summary=document.getElementById('filtered-summary');if(!summary)return;\n const counts={won:0,lost:0,pending:0,unverified:0,'no-choice':0};\n for(const row of visibleRows){\n  let outcome=row.dataset.outcome;\n  if(!Object.prototype.hasOwnProperty.call(counts,outcome)){\n   const status=row.querySelector?.('[data-label=\"Sonuç\"]')?.textContent||'';\n   outcome=status.includes('Kazandı')?'won':status.includes('Kaybetti')?'lost':status.includes('Tercih yok')?'no-choice':status.includes('İade')?'unverified':'pending';\n  }\n  counts[outcome]++;\n }\n const settled=counts.won+counts.lost;\n const parts=[visibleRows.length+' maç',settled+' sonuçlandı',counts.won+' tuttu',counts.lost+' yattı',counts.pending+' bekliyor'];\n if(counts.unverified)parts.push(counts.unverified+' iade / doğrulanmadı');\n if(counts['no-choice'])parts.push(counts['no-choice']+' tercih yok');\n parts.push('İsabet '+(settled?('%'+(100*counts.won/settled).toLocaleString('tr-TR',{maximumFractionDigits:1})):'—'));\n summary.textContent='Filtrelenen: '+parts.join(' · ');\n}\nfunction normalize(value){return value.replace(/ı/g,'i').normalize('NFD').replace(/[\\u0300-\\u036f]/g,'').toLowerCase();}\nfor(const value of [...new Set(rows.map(row=>row.dataset.pick).filter(Boolean))].sort((a,b)=>a.localeCompare(b,'tr'))){const option=document.createElement('option');option.value=value;option.textContent=value;pick.appendChild(option);}\nfunction filter(){const terms=normalize(search.value).trim().split(/\\s+/).filter(Boolean);const raw=input.value.trim(),min=raw===''?null:Number(raw.replace(',','.')),now=Date.now();let n=0;for(const row of rows){const odd=Number(row.dataset.odds),kickoff=Date.parse(row.dataset.kickoff||'');const below=min!==null&&Number.isFinite(min)&&!(odd>1&&odd>=min),wrongMbs=mbs.value!==''&&row.dataset.mbs!==mbs.value,wrongPick=pick.value!==''&&row.dataset.pick!==pick.value,done=finished.checked&&row.dataset.finished==='1',begun=started.checked&&Number.isFinite(kickoff)&&kickoff<=now;row.hidden=below||wrongMbs||wrongPick||done||begun||!terms.every(term=>normalize(row.dataset.search||'').includes(term));if(!row.hidden)n++;}count.textContent=n+' / '+rows.length+' maç';updateSummary(rows.filter(row=>!row.hidden));}\ninput.addEventListener('input',filter);search.addEventListener('input',filter);mbs.addEventListener('change',filter);pick.addEventListener('change',filter);finished.addEventListener('change',filter);started.addEventListener('change',filter);document.getElementById('clear-odds').addEventListener('click',()=>{input.value='';search.value='';mbs.value='';pick.value='';finished.checked=false;started.checked=false;filter();});setInterval(filter,30000);window.addEventListener('focus',filter);filter();})();\n</script>"

FILTER_SCRIPT="<script>\n(()=>{const input=document.getElementById('min-odds'),search=document.getElementById('match-search'),mbs=document.getElementById('mbs-filter'),pick=document.getElementById('pick-filter'),finished=document.getElementById('hide-finished'),started=document.getElementById('hide-started'),rows=[...document.querySelectorAll('.match-list tr')],count=document.getElementById('filter-count');\n\nfunction updateSummary(visibleRows){\n const summary=document.getElementById('filtered-summary');if(!summary)return;\n const counts={won:0,lost:0,pending:0,unverified:0,'no-choice':0};\n for(const row of visibleRows){\n  let outcome=row.dataset.outcome;\n  if(!Object.prototype.hasOwnProperty.call(counts,outcome)){\n   const status=row.querySelector?.('[data-label=\"Sonuç\"]')?.textContent||'';\n   outcome=status.includes('Kazandı')?'won':status.includes('Kaybetti')?'lost':status.includes('Tercih yok')?'no-choice':status.includes('İade')?'unverified':'pending';\n  }\n  counts[outcome]++;\n }\n const settled=counts.won+counts.lost;\n const parts=[visibleRows.length+' maç',settled+' sonuçlandı',counts.won+' tuttu',counts.lost+' yattı',counts.pending+' bekliyor'];\n if(counts.unverified)parts.push(counts.unverified+' iade / doğrulanmadı');\n if(counts['no-choice'])parts.push(counts['no-choice']+' tercih yok');\n parts.push('İsabet '+(settled?('%'+(100*counts.won/settled).toLocaleString('tr-TR',{maximumFractionDigits:1})):'—'));\n summary.textContent='Filtrelenen: '+parts.join(' · ');\n}\nfunction normalize(value){return value.replace(/ı/g,'i').normalize('NFD').replace(/[\\u0300-\\u036f]/g,'').toLowerCase();}\nfor(const value of [...new Set(rows.map(row=>row.dataset.pick).filter(Boolean))].sort((a,b)=>a.localeCompare(b,'tr'))){const label=document.createElement('label'),box=document.createElement('input');box.type='checkbox';box.value=value;label.appendChild(box);label.appendChild(document.createTextNode(value));pick.appendChild(label);}\nfunction selected(group){return [...group.querySelectorAll('input:checked')].map(box=>box.value);}\nfunction filter(){const fraction=Number(document.querySelector('[name=rank-filter]:checked')?.value||1);const terms=normalize(search.value).trim().split(/\\s+/).filter(Boolean),mbsValues=selected(mbs),pickValues=selected(pick);const raw=input.value.trim(),min=raw===''?null:Number(raw.replace(',','.')),now=Date.now();let n=0;for(const row of rows){const odd=Number(row.dataset.odds),kickoff=Date.parse(row.dataset.kickoff||'');const below=min!==null&&Number.isFinite(min)&&!(odd>1&&odd>=min),wrongMbs=mbsValues.length>0&&!mbsValues.includes(row.dataset.mbs),wrongPick=pickValues.length>0&&!pickValues.includes(row.dataset.pick),done=finished.checked&&row.dataset.finished==='1',begun=started.checked&&Number.isFinite(kickoff)&&kickoff<=now;row.hidden=(fraction<1&&!(Number(row.dataset.rank)>0&&Number(row.dataset.rank)<=Math.ceil(Number(row.dataset.eligible)*fraction)))||below||wrongMbs||wrongPick||done||begun||!terms.every(term=>normalize(row.dataset.search||'').includes(term));if(!row.hidden)n++;}count.textContent=n+' / '+rows.length+' maç';updateSummary(rows.filter(row=>!row.hidden));}\nfor(const box of document.querySelectorAll('[name=rank-filter]'))box.addEventListener('change',filter);input.addEventListener('input',filter);search.addEventListener('input',filter);mbs.addEventListener('change',filter);pick.addEventListener('change',filter);finished.addEventListener('change',filter);started.addEventListener('change',filter);document.getElementById('clear-odds').addEventListener('click',()=>{for(const box of document.querySelectorAll('[name=rank-filter]'))box.checked=box.value==='1';input.value='';search.value='';for(const group of [mbs,pick])for(const box of group.querySelectorAll('input'))box.checked=false;finished.checked=false;started.checked=false;filter();});setInterval(filter,30000);window.addEventListener('focus',filter);filter();})();\n</script>"


def read(path):return json.loads(path.read_text())
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def match_outcome(counts):
    if counts.get('no-choice'):return 'no-choice'
    if counts.get('pending'):return 'pending'
    if counts.get('unverified'):return 'unverified'
    if counts.get('won') and counts.get('lost'):return 'partial'
    return 'won' if counts.get('won') else 'lost'

def match_summary(counts,total):
    settled=counts['won']+counts['partial']+counts['lost']
    percent=f'%{100*counts["won"]/settled:.1f}' if settled else '—'
    return f'Filtrelenen: {total} maç · {settled} sonuçlandı · {counts["won"]} tuttu · {counts["partial"]} kısmi tuttu · {counts["lost"]} yattı · {counts["pending"]} bekliyor · {counts["unverified"]} iade / doğrulanmadı · {counts["no-choice"]} tahmin yok · İsabet (maç) {percent}'

MATCH_SUMMARY_SCRIPT='''function updateSummary(visibleRows){
 const summary=document.getElementById('filtered-summary');if(!summary)return;
 const counts={won:0,partial:0,lost:0,pending:0,unverified:0,'no-choice':0};
 for(const row of visibleRows){const state=row.dataset.matchOutcome||'pending';counts[state]++;}
 const settled=counts.won+counts.partial+counts.lost;
 const parts=[visibleRows.length+' maç',settled+' sonuçlandı',counts.won+' tuttu',counts.partial+' kısmi tuttu',counts.lost+' yattı',counts.pending+' bekliyor'];
 if(counts.unverified)parts.push(counts.unverified+' iade / doğrulanmadı');
 if(counts['no-choice'])parts.push(counts['no-choice']+' tahmin yok');
 parts.push('İsabet (maç) '+(settled?('%'+(100*counts.won/settled).toLocaleString('tr-TR',{maximumFractionDigits:1})):'—'));
 summary.textContent='Filtrelenen: '+parts.join(' · ');
}
'''

def reports(root):
    root=Path(root)
    from user_rules import FILE as RULE_FILE, MODEL as RULE_MODEL, POLICY as RULE_POLICY, verify as rule_verify, settle as rule_settle, detail_html
    rule_mode=(root/RULE_FILE).exists()
    if rule_mode:
        book=rule_verify(root);target=book['targetDate'];source=root/RULE_FILE;preview=False
        model=root/RULE_MODEL;model_hash=sha(model);config={'version':book['policy'],'first_forecast_date':'2026-11-27'};payload={}
        priced=book;rule_settle(root)
    else:
        return legacy_reports(root)
    return render_reports(root,book,target,source,preview,model,model_hash,config,payload,priced,True)

def legacy_reports(root):
    locked=root/'stability-before-results.json';preview=not locked.exists()
    source=locked if locked.exists() else root/'context-before-results.json'
    book=read(source);target=book['targetDate']
    if preview and target!='2026-10-18':raise ValueError('Missing locked forecast snapshot; cannot silently switch models')
    model=root/'stability-model.json'
    if not model.exists():raise ValueError('Missing frozen model')
    model_hash=sha(model)
    if preview and sha(source)!=read(model)['sourceSnapshotSha256']:raise ValueError('Source-day snapshot differs from the locked model source')
    if not preview and book['modelSha256']!=model_hash:raise ValueError('Frozen model hash mismatch')
    before={p.name:sha(p) for p in root.glob('*before-results*.json')};before[model.name]=model_hash
    config=read(model)['protocol'];payload=read(model)['payload'];summary={}
    priced=(priced_freeze if target>='2026-11-05' else legacy_freeze)(root);(priced_settle if target>='2026-11-05' else legacy_settle)(root)
    return render_reports(root,book,target,source,preview,model,model_hash,config,payload,priced,False)

def alternative_market_option(entry, selected):
    """Return the unselected candidate from the saved two-candidate comparison."""
    top = entry.get('calculation', {}).get('topTwo', [])
    if len(top) != 2 or len(selected) != 1:
        return None
    keys = {(candidate['market'], candidate['option']) for candidate in top}
    if len(keys) != 2 or not selected <= keys:
        return None
    return next(iter(keys - selected))


def render_reports(root,book,target,source,preview,model,model_hash,config,payload,priced,rule_mode):
    from user_rules import detail_html
    before={p.name:sha(p) for p in root.glob('*before-results*.json')};before[model.name]=model_hash
    summary={}
    for sport,folder,title in [('football','futbol','⚽ Futbol'),('basketball','basketbol','🏀 Basketbol')]:
        labels={(r['date'],str(r['eventId'])):r for r in read(root/(sport+'-replay.json'))}
        entries=priced['systems'][sport]['experiment']
        es=[]
        for e in entries:
            row=labels.get((target,str(e['eventId'])))
            if row is None:raise ValueError('Fixture missing in saved replay')
            if rule_mode:row=dict(row,odds=e['odds'])
            c=e.get('chosen');score=e.get('score') if c else None
            line=2.5 if sport=='football' else (row.get('odds') or {}).get('hOverUnderValue',0)
            es.append((e,row,c,score,line))
        es.sort(key=lambda x:(-(x[2]['confidence'] if x[2] else -1),str(x[0]['eventId'])))
        eligible=[x for x in es if x[2] and x[0].get('prospectiveBeforeKickoff',False)]
        positions={str(x[0]['eventId']):i for i,x in enumerate(eligible)}
        if rule_mode:
            from user_rules import tied_positions
            positions=tied_positions([x[0] for x in eligible])
        rows=[];hits=finished=0
        match_counts={k:0 for k in ('won','partial','lost','pending','unverified','no-choice')}
        for rank,(e,row,c,score,line) in enumerate(es):
            p=c['confidence'] if c else 0;m=c['market'] if c else None;i=c['option'] if c else None
            base_label=GROUPS[sport][m][i] if c else ''
            pick_filter=('KG '+base_label) if m=='BTTS' else base_label
            label=('KG '+base_label) if m=='BTTS' else (f'{line:g} '+base_label) if m=='OU' else (base_label or 'Tahmin yok')
            price,mbs=display_values(dict(row,sport=sport),m,i)
            if c:price=f"{c['price']:.2f}"
            name=html.escape(e['name'])+f'<span class="bet-meta">Oran <b>{price}</b> · MBS <b>{mbs}</b></span>'
            if rule_mode and len(e.get('choices',[]))>1:
                named_prices=[]
                for choice in e['choices']:
                    caption=GROUPS[sport][choice['market']][choice['option']]
                    if choice['market']=='MS' and caption=='MSX':caption='MS0'
                    if choice['market']=='BTTS':caption='KG '+caption
                    if choice['market']=='OU':caption=f'{line:g} '+caption
                    named_prices.append('<span class="choice-price" style="display:block">'+html.escape(caption)+': <b>'+format(choice['price'],'.2f')+'</b></span>')
                name=html.escape(e['name'])+'<span class="bet-meta">'+''.join(named_prices)+f'MBS <b>{mbs}</b></span>'
            actual=parse_score({'scoreline':row.get('realScore')});y=result(row,sport,m) if c else None
            status=(('✅ Kazandı' if y==i else '❌ Kaybetti') if y is not None else ('İade / doğrulanmadı' if actual else 'Bekleniyor')) if c else 'Tercih yok'
            outcome='no-choice' if not c else 'won' if y==i else 'lost' if y is not None else 'unverified' if actual is not None else 'pending'
            if y is not None:finished+=1;hits+=int(y==i)
            late=not e.get('prospectiveBeforeKickoff',False)
            position=positions.get(str(e['eventId']),0)
            tier='tier-rest' if not c else 'tier-late' if late else 'tier-25' if position<math.ceil(len(eligible)*.25) else 'tier-50' if position<math.ceil(len(eligible)*.5) else 'tier-75' if position<math.ceil(len(eligible)*.75) else 'tier-rest'
            selected_options={(choice['market'],choice['option']) for choice in (e.get('choices',[]) if rule_mode else [c] if c else [])}
            alternative=alternative_market_option(e,selected_options) if rule_mode else None
            markets=[]
            for market,keys in KEYS[sport].items():
                tiles=[]
                for option,key in enumerate(keys):
                    probs=e.get('markets',{}).get(market) or []
                    v=probs[option] if option<len(probs) else None
                    price_value=(row.get('odds') or {}).get(key)
                    odd=format(price_value,'.2f') if valid_number(price_value,1) else '—'
                    caption=GROUPS[sport][market][option]
                    if market=='BTTS':caption='KG '+caption
                    if market=='OU':caption=f'{line:g} '+caption
                    percentage=format(100*v,'.2f' if rule_mode else '.1f')+'%' if isinstance(v,(int,float)) and math.isfinite(v) else '—'
                    key_pair=(market,option)
                    css_class=' chosen' if key_pair in selected_options else ' alternative' if key_pair==alternative and odd!='—' else ''
                    title=' title="Alternatif aday"' if css_class==' alternative' else ''
                    tiles.append('<div class="market-option'+css_class+'"'+title+'><span>'+html.escape(caption)+'</span><b>'+percentage+'</b><small>'+odd+'</small></div>')
                markets.append('<div class="market-group">'+''.join(tiles)+'</div>')
            market_grid='<div class="market-grid">'+''.join(markets)+'</div>'
            result_counts={}
            extra_attrs=''
            if rule_mode:
                from selection_filter import history_attributes
                extra_attrs=history_attributes(e)
                choices=e.get('choices',[])
                ys=[result(row,sport,v['market']) for v in choices]
                result_counts={'won':sum(y is not None and y==v['option'] for y,v in zip(ys,choices)),
                               'lost':sum(y is not None and y!=v['option'] for y,v in zip(ys,choices)),
                               'pending':sum(y is None and actual is None for y in ys),
                               'unverified':sum(y is None and actual is not None for y in ys),
                               'no-choice':int(not choices)}
                match_state=match_outcome(result_counts);match_counts[match_state]+=1
                # Legacy summary counted one row; new policy counts each displayed selection.
                if y is not None:finished-=1;hits-=int(y==i)
                finished+=result_counts['won']+result_counts['lost'];hits+=result_counts['won']
                if len(choices)>1:
                    status='\n'.join(('KG '+GROUPS[sport][v['market']][v['option']] if v['market']=='BTTS' else GROUPS[sport][v['market']][v['option']])+': '+('✅ Tuttu' if yy==v['option'] else '❌ Yattı' if yy is not None else 'İade / doğrulanmadı' if actual else 'Bekleniyor') for v,yy in zip(choices,ys))
                extra_attrs+=' data-choices="'+html.escape(json.dumps(result_counts),quote=True)+'" data-picks="'+html.escape(json.dumps([('KG '+GROUPS[sport][v['market']][v['option']]) if v['market']=='BTTS' else GROUPS[sport][v['market']][v['option']] for v in choices]),quote=True)+'"'
                extra_attrs+=' data-match-outcome="'+match_state+'"'
            cutoff=position+1 if not late and c else 0
            vals=[e.get('time') or '—',title,name,label,'-'.join(str(int(x)) for x in score) if score else '—',f'%{100*p:.1f}' if c else '—','—','-'.join(str(int(x)) for x in actual) if actual else '—',status,'Geç kayıt' if late else 'Maç öncesi','']
            heads=['Saat','Spor','Maç','Tek tercih','Skor tahmini','Güven','Tam skor olasılığı','Gerçek skor','Sonuç','Kayıt','']
            if rule_mode:
                heads[4]='Hesap detayı';vals[4]='';heads[6]='';vals[6]=''
            score_detail=None
            if sport=='football' and c and score and e.get('scoreMean') is not None:
                detail=football_score(e['scoreMean'],payload['footballDistribution'],m,i,line,top_n=3)
                if detail['score']!=score:raise ValueError('Score detail differs from frozen displayed score')
                choices=''.join('<li><b>'+html.escape('-'.join(map(str,x['score'])))+'</b> · %'+format(100*x['probability'],'.1f')+'</li>' for x in detail['topScores'])
                score_detail='<details class="score-detail"><summary>'+html.escape(str(vals[4]))+' ▾</summary><ul>'+choices+'</ul></details>'
            if rule_mode:score_detail=detail_html(e,sport)
            cells=''.join('<td data-label="'+html.escape(h)+'">'+(str(v) if j==2 else market_grid if j==3 else score_detail if j==4 and score_detail else html.escape(str(v)).replace('\n','<br>') if rule_mode and j==8 else html.escape(str(v)))+'</td>' for j,(h,v) in enumerate(zip(heads,vals)))
            try:kickoff=datetime.fromisoformat(target+'T'+e['time']).replace(tzinfo=ZoneInfo('Europe/Istanbul')).isoformat()
            except (ValueError,TypeError,KeyError):kickoff=''
            rows.append(f'<tr class="{tier}"{extra_attrs} data-search="{html.escape(e["name"],quote=True)}" data-event-id="{html.escape(str(e["eventId"]))}" data-outcome="{outcome}" data-finished="{1 if actual is not None else 0}" data-kickoff="{kickoff}" data-rank="{cutoff}" data-eligible="{len(eligible)}" data-confidence="{p}" data-odds="{min(v["price"] for v in e["choices"]) if rule_mode and e.get("choices") else c["price"] if c else 0}" data-mbs="{html.escape(mbs if mbs != "—" else "")}" data-pick="{html.escape(pick_filter,quote=True)}" data-time="{html.escape(e.get("time") or "99:99")}">{cells}</tr>')
        state='Takım geçmişi %80 + rekabet %20 · son maç kontrolüyle tercih.' if rule_mode else 'Başlangıç günü · 14 günlük bağımsız ölçüme dahil değil.' if preview else 'Sabit model · bağımsız izleme · ana kıyas ilk %50.'
        provenance=read(root/'control-provenance.json') if (root/'control-provenance.json').exists() else {}
        updated=provenance.get('completedAt') or book.get('createdAt','')
        body=f'<h1>{title} · {target}</h1><p>{html.escape(state)} Tüm oranları geçerli pazarlardan en yüksek güvenli tercih ve uyumlu skor.</p><p id="filtered-summary" class="filtered-summary" role="status" aria-live="polite">Filtrelenen: {len(es)} maç · {finished} sonuçlandı · {hits} tuttu · {finished-hits} yattı</p><p>Son kontrol: {html.escape(updated)}</p>'
        if rule_mode:body=body.replace('Tüm oranları geçerli pazarlardan en yüksek güvenli tercih ve uyumlu skor.','Sıralama ve dilimler seçilen tercihin yüzdesine göredir.')
        if rule_mode:body=body.replace(f'Filtrelenen: {len(es)} maç · {finished} sonuçlandı · {hits} tuttu · {finished-hits} yattı',match_summary(match_counts,len(es)))
        body+='<nav><button id="sort-time" type="button" aria-pressed="false">Saate göre</button><button id="sort-confidence" type="button" aria-pressed="true">Güvene göre ↓</button><span id="sort-status">Güven: yüksekten düşüğe</span></nav>'
        body+='<div class="odds-filter"><label for="match-search">Maç ara</label><input id="match-search" type="search" placeholder="Takım veya maç adı" autocomplete="off"><label for="min-odds">En düşük oran</label><input id="min-odds" type="number" inputmode="decimal" min="1" step="0.05" placeholder="Örn. 1.50"><label for="mbs-filter">MBS</label><select id="mbs-filter"><option value="">Tümü</option><option value="1">1</option><option value="2">2</option><option value="3">3</option></select><label for="pick-filter">Tercih</label><select id="pick-filter"><option value="">Tümü</option></select><label class="check-filter"><input id="hide-finished" type="checkbox"> Sonuçlananları gizle</label><label class="check-filter" title="İstanbul saatine ve planlanan başlangıca göre"><input id="hide-started" type="checkbox"> Başlamışları gizle</label><button id="clear-odds" type="button">Filtreleri temizle</button><span id="filter-count" aria-live="polite"></span></div>'
        if target>='2026-10-28':
            old_controls='<label for="mbs-filter">MBS</label><select id="mbs-filter"><option value="">Tümü</option><option value="1">1</option><option value="2">2</option><option value="3">3</option></select><label for="pick-filter">Tercih</label><select id="pick-filter"><option value="">Tümü</option></select>'
            new_controls='<fieldset id="mbs-filter" class="multi-filter"><legend>MBS</legend>'+''.join('<label><input type="checkbox" value="'+v+'">'+v+'</label>' for v in ('1','2','3'))+'</fieldset><fieldset id="pick-filter" class="multi-filter"><legend>Tercih</legend></fieldset><small class="filter-help">Birden fazla seçebilirsin. Seçim yoksa tümü gösterilir.</small>'
            body=body.replace(old_controls,new_controls)
        body+='<fieldset class="rank-filter"><legend>Güven sırası</legend>'+''.join('<label><input type="radio" name="rank-filter" value="'+v+'"'+(' checked' if v=='1' else '')+'> '+label+'</label>' for v,label in [('0.25','İlk %25'),('0.5','İlk %50'),('0.75','İlk %75'),('1','Tümü')])+'</fieldset>'
        if rule_mode:body+='<small class="filter-help">Dilim sınırındaki yüzdeye eşit bütün maçlar dahildir; maç sayısı belirtilen yüzdeyi aşabilir.</small>'
        body+='<div class="legend"><span class="tier-25">İlk %25</span><span class="tier-50">Sonraki %25</span><span class="tier-75">Üçüncü %25</span><span>Son %25</span></div>'
        body+=f'<section id="{sport}"><table class="match-table"><tbody class="match-list" id="matches-{sport}">'+''.join(rows)+'</tbody></table></section>'
        body+='<details><summary>Bilgi</summary><p>Güven, model olasılığıdır; gerçekleşmiş isabet garantisi değildir. Oranlar ilk kayıttandır, canlı değildir. Eksik oran/MBS “—” gösterilir. Sonuçlar yalnız tamamlanmış HTTP kayıtlarından gelir; canlı/eksik sonuçlar başarı paydasına girmez. Renkler güven sırasını gösterir. Kontrol tahminleri ve modeli değiştirmez.</p></details>'
        if rule_mode:
            body=body.replace('Güven, model olasılığıdır;','Yüzde, geçmiş maçların ağırlıklı sıklığıdır;').replace('MSX','MS0')
        css=STYLE+'.filtered-summary{font-size:14px;line-height:1.8;padding:10px 12px;background:#eef4f8;border-radius:10px;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}'+'tr[hidden]{display:none!important}.odds-filter{display:flex;align-items:center;flex-wrap:wrap;gap:10px;margin:14px 0}.odds-filter input,.odds-filter select{width:115px;padding:10px;font:inherit;border:1px solid #b7c6d2;border-radius:8px;background:white;color:#173d57}.odds-filter #match-search{width:260px;max-width:100%;flex:1 1 220px;min-width:0}.odds-filter #pick-filter{width:auto;max-width:210px}.odds-filter button{padding:10px}.odds-filter .check-filter{display:flex;align-items:center;gap:7px}.odds-filter input[type=checkbox]{width:20px;height:20px;accent-color:#206184}' +'.bet-meta{display:block;font:500 12px/1.5 system-ui;color:#64788c;margin-top:7px}.bet-meta b{font-size:13px;color:#173d57}.match-list td:nth-child(7){display:none}'
        css+='.multi-filter{display:flex;flex-wrap:wrap;gap:8px;border:1px solid #b7c6d2;border-radius:10px;padding:10px;min-width:0;max-width:100%;margin:0}.multi-filter legend{font-weight:600;padding:0 5px}.multi-filter label{display:flex;align-items:center;gap:6px;padding:6px 9px;background:#eef4f8;border-radius:8px;min-height:32px;cursor:pointer}.filter-help{flex-basis:100%;color:#64788c}'
        if target>='2026-11-02':
            body=body.replace('<div class="odds-filter">','<details class="market-filters"><summary>Maç ara ve filtrele</summary><div class="odds-filter">',1).replace('<div class="legend">','</details><div class="legend">',1)
            css+=' .market-filters summary{font-weight:700;cursor:pointer;padding:12px}.market-filters{border:1px solid #b7c6d2;border-radius:12px;padding:0 8px;margin:12px 0} @media(max-width:600px){.multi-filter label,.check-filter{min-height:44px}.odds-filter input:not([type=checkbox]){font-size:16px}.odds-filter #pick-filter{max-width:100%}}'
        css+='.match-list td:nth-child(4){grid-column:1/-1;font-size:12px}.match-list td:nth-child(4):before,.match-list td:nth-child(6){display:none}.market-grid{display:grid;gap:5px}.market-group{display:flex;gap:5px}.market-option{flex:1;min-width:0;display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:2px 6px;padding:6px 8px;border:1px solid #d6e0e7;border-radius:7px;background:#fff;color:#344b5b;font-size:12px;font-weight:500}.market-option span{flex-basis:100%;font-size:11px}.market-option b{font-size:13px}.market-option small{font-size:12px;color:#53697b}.market-option.chosen{background:#d4f2e5;border:2px solid #008577;color:#005b4b}.market-option.alternative{background:#eef1f4;border-color:#cbd2d9;color:#344b5b}.match-list td:nth-child(5){grid-column:span 3;font-size:14px;font-weight:600}.score-detail{border:0;background:transparent;padding:0;margin:0;max-width:220px;border-radius:0}.score-detail summary{font:600 14px/1.4 system-ui;min-height:32px;cursor:pointer}.score-detail ul{list-style:none;padding:0;margin:4px 0;display:flex;flex-direction:column;align-items:flex-start;gap:4px}.score-detail li{font:400 11px/1.4 system-ui;padding:3px 5px;background:#eef3f7;border-radius:4px;white-space:nowrap}.score-detail li b{font-weight:600;white-space:nowrap}.score-detail li{display:block;white-space:nowrap;word-break:normal;overflow-wrap:normal}.rank-filter{display:flex;flex-wrap:wrap;gap:5px 12px;border:0;padding:8px 0;margin:0;font-size:12px}.rank-filter label{display:flex;align-items:center;min-height:32px;gap:3px}.rank-filter legend{font-size:11px;color:#64788c}'
        if rule_mode:
            css+='.match-list td:nth-child(5){grid-column:1/-1!important;font-size:13px;font-weight:400}.match-list td:nth-child(5):before{display:none}.calculation-detail{margin:4px 0 0;padding:0;border:1px solid #c8d9e2;background:#f7fafc;border-radius:10px;width:100%;box-sizing:border-box}.calculation-detail summary{display:flex;justify-content:space-between;align-items:center;padding:12px;font-size:13px;min-height:24px}.calculation-detail[open] summary{border-bottom:1px solid #dce5ec}.calculation-detail ol{padding:0 12px 0 32px;margin:12px 0}.calculation-detail li{padding:0 0 12px 4px;font:400 12px/1.8 system-ui;overflow-wrap:anywhere}.calculation-detail strong,.calculation-detail small{display:block}.calculation-detail strong{font-size:13px;margin-bottom:5px}.calculation-detail small{color:#586e80;line-height:1.5;margin:5px 0}.calculation-choice{margin-top:8px;padding:7px 9px;border-radius:6px;background:#d4f2e5;font-weight:700;color:#005b4b}'
        filter_script=FILTER_SCRIPT if target>='2026-10-28' else LEGACY_FILTER_SCRIPT
        if rule_mode:
            start=filter_script.index('function updateSummary(');end=filter_script.index('function normalize(',start)
            filter_script=filter_script[:start]+MATCH_SUMMARY_SCRIPT+filter_script[end:]
            filter_script=filter_script.replace("rows.map(row=>row.dataset.pick)", "rows.flatMap(row=>JSON.parse(row.dataset.picks||'[]'))")
            filter_script=filter_script.replace("!pickValues.includes(row.dataset.pick)", "!JSON.parse(row.dataset.picks||'[]').some(p=>pickValues.includes(p))")
        doc='<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+title+' · '+target+'</title><style>'+css+'</style></head><body><main>'+body+'</main>'+SCRIPT+filter_script+'</body></html>'
        if rule_mode:
            from selection_filter import upgrade_rule_html
            doc=upgrade_rule_html(doc)
        name=folder+'-yeni.html';(root/name).write_text(doc)
        summary[folder]={'file':name,'sha256':sha(root/name),'fixtureCount':len(es),'settledChoiceCount':finished,'hits':hits}
    for name,digest in before.items():
        if sha(root/name)!=digest:raise ValueError('Presentation changed frozen forecast/model')
    manifest={'targetDate':target,'version':config['version'],'modelSha256':model_hash,'snapshotSha256':sha(source),'snapshotFile':source.name,'snapshotCreatedAt':priced.get('createdAt'),'selectionPolicy':priced['policy'],'pricedSnapshotSha256':priced['snapshotSha256'],'previewOnly':preview,'firstIndependentDate':config['first_forecast_date'],'updatedAt':updated,'reports':summary}
    (root/'new-report-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
    return manifest

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args();reports(a.output)
