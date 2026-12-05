"""Presentation-only selection filtering; frozen forecasts remain untouched."""
import html,json,re

def history_attributes(entry):
    """Expose saved coverage only; never fetch history or recalculate a forecast."""
    detail=entry.get('calculation') or {}
    scopes=detail.get('teamScopes') or {}
    source=('tournament' if all(str(scopes.get(side,'')).startswith('Bu turnuva') for side in ('home','away'))
            else 'general' if any(str(scopes.get(side,'')).startswith('Genel') for side in ('home','away'))
            else 'unknown')
    # Each choice retains its own valid denominators (basketball pushes excluded).
    coverage={}
    for choice in entry.get('choices',[]):
        market,option=choice['market'],choice['option']
        if market=='BTTS':label=('KG Var','KG Yok')[option]
        elif market=='OU':label=('Üst','Alt')[option]
        elif market=='MS':label=('MS1','MS0','MS2')[option] if entry['sport']=='football' else ('MS1','MS2')[option]
        else:continue
        coverage[label]={'team':choice.get('teamDenominators'), 'h2h':choice.get('h2hDenominator')}
    value={'source':source,'choices':coverage}
    return ' data-history="'+html.escape(json.dumps(value,separators=(',',':')),quote=True)+'"'


HISTORY_CONTROLS='''<fieldset class="history-filters"><legend>Geçmiş verisi</legend>
<label for="history-source">Takım geçmişinin kaynağı</label>
<select id="history-source"><option value="">Tümü</option><option value="tournament">İki takım da bu turnuvadan</option><option value="general">Genele dönülenler</option></select>
<label for="history-team-min">Her takım için en az maç</label>
<select id="history-team-min"><option value="0">Sınırsız</option><option value="3">3</option><option value="4">4</option><option value="5">5</option><option value="6">6</option></select>
<label for="history-h2h-min">Rekabet için en az maç</label>
<select id="history-h2h-min"><option value="0">Sınırsız</option><option value="1">1</option><option value="3">3</option><option value="6">6</option></select>
<button id="history-complete" type="button">Tam veri</button>
<small id="history-filter-help">Tam veri: iki takım da bu turnuvadan 6’şar maç + 6 rekabet. Sayılar tercihin hesabındaki geçerli örneklerdir; iadeler sayılmaz. Eksik bilgi tamamlanmış sayılmaz. Güven sırası ve yüzdeler değişmez.</small>
</fieldset>'''

HISTORY_STYLE='''.history-filters{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px 12px;flex-basis:100%;width:100%;box-sizing:border-box;min-width:0;padding:12px;border:1px solid #b7c6d2;border-radius:10px;margin:0}.history-filters legend{font-weight:700;padding:0 5px}.history-filters label{grid-row:1;font-size:12px}.history-filters select{grid-row:2;width:100%;max-width:100%;min-width:0;box-sizing:border-box;font:inherit}.history-filters button{justify-self:start;min-height:44px}.history-filters small{grid-column:1/-1;color:#64788c;line-height:1.6}.history-filters #history-complete[aria-pressed=true]{background:#d4f2e5;border-color:#008577;color:#005b4b}@media(max-width:600px){.history-filters{grid-template-columns:minmax(0,1fr)}.history-filters label,.history-filters select{grid-row:auto}.history-filters select{font-size:16px;min-height:44px}}'''

HISTORY_SCRIPT=r'''
const historyFilterVersion=1;
const historySource=document.getElementById('history-source'),historyTeamMin=document.getElementById('history-team-min'),historyH2hMin=document.getElementById('history-h2h-min'),historyComplete=document.getElementById('history-complete');
const historyViews=new Map(rows.map(row=>[row,JSON.parse(row.dataset.history||'{}')]));
let activeHistory={source:'',teamMin:0,h2hMin:0};
function readHistoryFilters(){
 activeHistory={source:historySource.value,teamMin:Number(historyTeamMin.value),h2hMin:Number(historyH2hMin.value)};
 historyComplete.setAttribute('aria-pressed',String(activeHistory.source==='tournament'&&activeHistory.teamMin===6&&activeHistory.h2hMin===6));
}
function historyChoicePasses(row,item){
 const {source,teamMin,h2hMin}=activeHistory;
 if(!source&&!teamMin&&!h2hMin)return true;
 const history=historyViews.get(row)||{};
 if(source&&history.source!==source)return false;
 const coverage=history.choices?.[item?.pick];
 if(teamMin&&!(Array.isArray(coverage?.team)&&coverage.team.length===2&&coverage.team.every(n=>Number.isFinite(n)&&n>=teamMin)))return false;
 if(h2hMin&&!(Number.isFinite(coverage?.h2h)&&coverage.h2h>=h2hMin))return false;
 return true;
}
for(const control of [historySource,historyTeamMin,historyH2hMin])control.addEventListener('change',queueFilter);
historyComplete.addEventListener('click',()=>{historySource.value='tournament';historyTeamMin.value='6';historyH2hMin.value='6';queueFilter();});
function clearHistoryFilters(){historySource.value='';historyTeamMin.value='0';historyH2hMin.value='0';}
'''


def upgrade_history_filters(doc):
    if 'data-history=' not in doc or 'const historyFilterVersion=1;' in doc:return doc
    start=doc.rfind('<script>');head,script=doc[:start],doc[start:]
    marker='<label class="check-filter"><input id="hide-finished"'
    if marker not in head:raise ValueError('Missing history filter insertion point')
    head=head.replace(marker,HISTORY_CONTROLS+marker,1).replace('</style>',HISTORY_STYLE+'</style>',1)
    if 'const show=' not in script or 'function filter(){' not in script:raise ValueError('Missing choice filter integration')
    script=script.replace('const show=','const show=historyChoicePasses(row,item)&&',1)
    script=script.replace('(min===null&&!pickValues.length)','(min===null&&!pickValues.length&&historyChoicePasses(row,null))',1)
    script=script.replace('(min===null&&max===null&&!pickValues.length)','(min===null&&max===null&&!pickValues.length&&historyChoicePasses(row,null))',1)
    script=script.replace('function filter(){',HISTORY_SCRIPT+'\nfunction filter(){readHistoryFilters();',1)
    script=script.replace("document.getElementById('clear-odds').addEventListener('click',()=>{", "document.getElementById('clear-odds').addEventListener('click',()=>{clearHistoryFilters();",1)
    return head+script

CHOICE_SCRIPT = r'''
const choiceFilterVersion=2;
function choiceOutcome(items){
 const states=items.map(item=>item.outcome);
 return !states.length?'no-choice':states.includes('pending')?'pending':states.includes('unverified')?'unverified':states.includes('won')&&states.includes('lost')?'partial':states[0];
}
const choiceViews=new Map();
for(const row of rows){
 const tiles=[...row.querySelectorAll('.market-option.chosen')];
 const cell=row.querySelector('[data-label="Sonuç"]');
 const states=(cell?.innerHTML||'').split(/<br\s*\/?\s*>/i);
 const picks=JSON.parse(row.dataset.picks||'[]');
 const items=tiles.map((tile,i)=>({tile,pick:picks[i],price:Number(tile.querySelector('small').textContent.replace(',','.')),caption:tile.querySelector('span').textContent,status:states[i]||states[0]||'',outcome:'pending'}));
 for(const item of items){const s=item.status;item.outcome=/Tuttu|Kazandı/.test(s)?'won':/Yattı|Kaybetti/.test(s)?'lost':/İade|doğrulanmadı/.test(s)?'unverified':'pending';}
 const meta=row.querySelector('.bet-meta');
 choiceViews.set(row,{items,cell,meta,originalMeta:meta?.innerHTML||'',originalStatus:cell?.innerHTML||'',visibleMask:(1<<items.length)-1,visibleOutcome:choiceOutcome(items)});
}
function filterChoices(row,min,pickValues,max=null){
 const view=choiceViews.get(row),items=view.items;
 let mask=0;
 const visible=items.filter((item,i)=>{
  const show=(min===null||!Number.isFinite(min)||(item.price>1&&item.price>=min))&&(max===null||!Number.isFinite(max)||(item.price>1&&item.price<=max))&&(!pickValues.length||pickValues.includes(item.pick));
  if(show)mask|=1<<i;return show;
 });
 const passes=items.length?mask!==0:(min===null&&max===null&&!pickValues.length);
 if(mask===view.visibleMask)return passes;
 view.visibleMask=mask;view.visibleOutcome=choiceOutcome(visible);
 // An excluded card needs no hidden DOM rebuilt. Refresh only if it becomes visible again.
 if(!passes)return false;
 if(view.cell)view.cell.innerHTML=items.length?visible.map(item=>item.status).join('<br>'):view.originalStatus;
 if(view.meta){
  view.meta.innerHTML='';
  for(const item of visible){const line=document.createElement('span');line.style.display='block';line.textContent=item.caption+': '+item.price.toFixed(2);view.meta.appendChild(line);}
  const mbs=document.createElement('span');mbs.textContent='MBS '+(row.dataset.mbs||'—');view.meta.appendChild(mbs);
  if(!items.length)view.meta.innerHTML=view.originalMeta;
 }
 return passes;
}
let pendingFilterFrame=null;
function queueFilter(){
 if(pendingFilterFrame!==null)return;
 pendingFilterFrame=requestAnimationFrame(()=>{pendingFilterFrame=null;filter();});
}
'''

def upgrade_odds_range(doc):
    """Also upgrade previously published rule HTML without touching its cards."""
    if 'data-match-outcome=' not in doc or 'id="min-odds"' not in doc or 'id="max-odds"' in doc:return doc
    start=doc.rfind('<script>');head,script=doc[:start],doc[start:]
    control='<label for="max-odds">En yüksek oran</label><input id="max-odds" type="number" inputmode="decimal" min="1" step="0.05" placeholder="Sınırsız"><small id="odds-range-error" class="filter-help" role="status" hidden>En yüksek oran, en düşük orandan küçük. Aralığı düzeltin.</small>'
    head,n=re.subn(r'(<input\b[^>]*id="min-odds"[^>]*>)',lambda m:m[0]+control,head,count=1)
    if n!=1 or '(()=>{const input=' not in script:raise ValueError('Missing odds range insertion point')
    script=script.replace('(()=>{const input=',"(()=>{const maxInput=document.getElementById('max-odds'),rangeError=document.getElementById('odds-range-error');const input=",1)
    script=script.replace('function filterChoices(row,min,pickValues){','function filterChoices(row,min,pickValues,max=null){',1)
    bound='(max===null||!Number.isFinite(max)||(item.price>1&&item.price<=max))'
    if bound not in script:
        script=script.replace('&&(!pickValues.length||pickValues.includes(item.pick))','&&'+bound+'&&(!pickValues.length||pickValues.includes(item.pick))',1)
    script=script.replace('(min===null&&!pickValues.length','(min===null&&max===null&&!pickValues.length',1)
    script=script.replace('filterChoices(row,min,pickValues)','filterChoices(row,min,pickValues,max)',1)
    marker="now=Date.now();let n=0;"
    replacement="maxRaw=maxInput.value.trim(),max=maxRaw===''?null:Number(maxRaw.replace(',','.')),now=Date.now();rangeError.hidden=!(Number.isFinite(min)&&Number.isFinite(max)&&min>max);let n=0;"
    if marker not in script:raise ValueError('Missing odds range filter integration')
    script=script.replace(marker,replacement,1)
    script=script.replace("input.addEventListener('input',queueFilter)","maxInput.addEventListener('input',queueFilter);input.addEventListener('input',queueFilter)",1)
    script=script.replace("input.value='';search.value='';","input.value='';maxInput.value='';search.value='';",1)
    return head+script


def upgrade_rule_html(doc):
    if 'const choiceFilterVersion=2;' in doc:return upgrade_mobile_odds_layout(upgrade_odds_range(upgrade_history_filters(doc)))
    if 'data-match-outcome=' not in doc:return doc
    start=doc.rfind('<script>')
    if start<0:raise ValueError('Missing filter script')
    head,script=doc[:start],doc[start:]
    marker='function filter(){'
    if marker not in script:raise ValueError('Missing filter function')
    if 'const choiceViews=new Map();' in script:
        a=script.index('const choiceViews=new Map();');b=script.index(marker,a)
        script=script[:a]+CHOICE_SCRIPT+'\n'+script[b:]
    else:
        script=script.replace(marker,CHOICE_SCRIPT+'\n'+marker,1)
        old='below=min!==null&&Number.isFinite(min)&&!(odd>1&&odd>=min)'
        if old not in script:raise ValueError('Missing expected odds filter')
        script=script.replace(old,'below=!filterChoices(row,min,pickValues)',1)
        script=re.sub(r'wrongPick=pickValues\.length>0&&!JSON\.parse\(row\.dataset\.picks\|\|\x27\[\]\x27\)\.some\(p=>pickValues\.includes\(p\)\)', 'wrongPick=false',script,count=1)
    script=script.replace("row.dataset.visibleMatchOutcome||row.dataset.matchOutcome||'pending'","row.dataset.matchOutcome||'pending'")
    script=script.replace("row.dataset.matchOutcome||'pending'","choiceViews.get(row)?.visibleOutcome||row.dataset.matchOutcome||'pending'")
    script=re.sub(r'row\.hidden=([^;]+);if\(!row.hidden\)n\+\+;',r'const hide=\1;if(row.hidden!==hide)row.hidden=hide;if(!hide)n++;',script,count=1)
    script=script.replace("addEventListener('input',filter)","addEventListener('input',queueFilter)").replace("addEventListener('change',filter)","addEventListener('change',queueFilter)").replace("addEventListener('focus',filter)","addEventListener('focus',queueFilter)")
    script=script.replace('setInterval(filter,30000)',"setInterval(()=>{if(started.checked)queueFilter();},30000)")
    return upgrade_mobile_odds_layout(upgrade_odds_range(upgrade_history_filters(head+script)))


ODDS_LAYOUT_STYLE='''.odds-range-fields{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;flex:1 0 100%;min-width:0}.odds-field{display:flex;flex-direction:column;gap:6px;min-width:0}.odds-field label{font-size:13px;line-height:1.4}.odds-filter .odds-field input{width:100%;min-width:0;box-sizing:border-box}@media(max-width:340px){.odds-range-fields{grid-template-columns:minmax(0,1fr)}}'''


def upgrade_mobile_odds_layout(doc):
    if 'class="odds-range-fields"' in doc or 'id="max-odds"' not in doc or '<label for="min-odds">' not in doc:return doc
    pattern=r'(<label for="min-odds">.*?</label><input\b[^>]*id="min-odds"[^>]*>)(<label for="max-odds">.*?</label><input\b[^>]*id="max-odds"[^>]*>)'
    doc,n=re.subn(pattern,lambda m:'<div class="odds-range-fields"><div class="odds-field">'+m[1]+'</div><div class="odds-field">'+m[2]+'</div></div>',doc,count=1)
    if n!=1:raise ValueError('Missing adjacent minimum/maximum odds controls')
    return doc.replace('</style>',ODDS_LAYOUT_STYLE+'</style>',1)
