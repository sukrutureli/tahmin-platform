import json,subprocess,unittest
from selection_filter import CHOICE_SCRIPT,HISTORY_SCRIPT,history_attributes,upgrade_rule_html

class SelectionFilterTests(unittest.TestCase):
    def test_maximum_odds_inclusive_and_combined_on_each_choice(self):
        harness=r'''
const tiles=[['Alt','1.77'],['KG Yok','1.56']].map(([caption,price])=>({querySelector:s=>({textContent:s==='small'?price:caption})}));
const cell={innerHTML:'Alt: ✅ Tuttu<br>KG Yok: ❌ Yattı'},meta={innerHTML:'old',appendChild(){}};
const row={dataset:{picks:'["Alt","KG Yok"]'},querySelectorAll:()=>tiles,querySelector:s=>s==='.bet-meta'?meta:cell};
const rows=[row],document={createElement:()=>({style:{}})};
'''+CHOICE_SCRIPT+r'''
const out=[];
for(const [min,max] of [[null,null],[null,1.56],[1.56,1.56],[1.57,1.77],[1.6,1.7],[1.8,1.5],[null,1.55],[null,null]]){
 out.push([filterChoices(row,min,[],max),choiceViews.get(row).visibleOutcome]);
}
out.push([filterChoices(row,null,['Alt'],1.56),choiceViews.get(row).visibleOutcome]);
console.log(JSON.stringify(out));
'''
        out=json.loads(subprocess.run(['node','-e',harness],text=True,capture_output=True,check=True).stdout)
        self.assertEqual(out,[[True,'partial'],[True,'lost'],[True,'lost'],[True,'won'],[False,'no-choice'],[False,'no-choice'],[False,'no-choice'],[True,'partial'],[False,'no-choice']])

    def test_history_metadata_preserves_frozen_per_choice_denominators(self):
        import copy,html
        entry={'sport':'basketball','calculation':{'teamScopes':{'home':'Bu turnuva (doğrudan turnuva listesi)','away':'Bu turnuva'}},
               'choices':[{'market':'MS','option':1,'teamDenominators':[6,6],'h2hDenominator':6},
                          {'market':'OU','option':1,'teamDenominators':[5,6],'h2hDenominator':4}]}
        before=copy.deepcopy(entry)
        value=json.loads(html.unescape(history_attributes(entry).split('="',1)[1][:-1]))
        self.assertEqual(value,{'source':'tournament','choices':{'MS2':{'team':[6,6],'h2h':6},'Alt':{'team':[5,6],'h2h':4}}})
        self.assertEqual(entry,before)
        entry['calculation']['teamScopes']['away']='Genel (turnuva kimliği doğrulanamadı)'
        self.assertIn('general',history_attributes(entry))
        self.assertIn('unknown',history_attributes({'sport':'football'}))

    def test_history_filters_compose_with_choice_prices_presets_and_clear(self):
        harness=r'''
const controls={};
for(const [id,value] of [['history-source',''],['history-team-min','0'],['history-h2h-min','0'],['history-complete','']])controls[id]={value,events:{},addEventListener(k,f){this.events[k]=f;},setAttribute(k,v){this[k]=v;}};
const document={getElementById:id=>controls[id],createElement:()=>({style:{}})};
const frames=[];function requestAnimationFrame(f){frames.push(f);return frames.length;}
function flush(){while(frames.length)frames.shift()();}
function make(source,choices){
 const tiles=choices.map(c=>({querySelector:s=>({textContent:s==='small'?String(c.price):c.pick})}));
 const cell={innerHTML:choices.map(c=>c.pick+': '+(c.won?'✅ Tuttu':'❌ Yattı')).join('<br>')},meta={innerHTML:'original',appendChild(){}};
 return {dataset:{picks:JSON.stringify(choices.map(c=>c.pick)),history:JSON.stringify({source,choices:Object.fromEntries(choices.map(c=>[c.pick,{team:c.team,h2h:c.h2h}]))})},querySelectorAll:()=>tiles,querySelector:s=>s==='.bet-meta'?meta:cell};
}
const c=(pick,team,h2h,won,price=1.5)=>({pick,team,h2h,won,price});
const rows=[make('tournament',[c('MS1',[6,6],6,true)]),make('tournament',[c('MS1',[5,6],6,false)]),make('general',[c('MS1',[6,6],6,true)]),make('tournament',[c('MS1',[6,6],6,true),c('Alt',[5,6],5,false,1.8)]),make('tournament',[c('MS1',[6,6],0,false)]),make('unknown',[c('MS1',null,null,true)])];
'''+CHOICE_SCRIPT.replace('const show=','const show=historyChoicePasses(row,item)&&',1)+HISTORY_SCRIPT+r'''
let min=1.3,picks=[],result;
function filter(){readHistoryFilters();result=rows.map(row=>[filterChoices(row,min,picks),choiceViews.get(row).visibleOutcome]);}
filter();const baseline=result;
controls['history-complete'].events.click();flush();const full=result,preset=controls['history-complete']['aria-pressed'];
min=1.7;filter();const conjunction=result;
min=1.3;clearHistoryFilters();controls['history-source'].value='general';filter();const general=result;
clearHistoryFilters();controls['history-h2h-min'].value='3';filter();const h3=result;
clearHistoryFilters();filter();const reset=result;
console.log(JSON.stringify({baseline,full,preset,conjunction,general,h3,reset}));
'''
        out=json.loads(subprocess.run(['node','-e',harness],text=True,capture_output=True,check=True).stdout)
        self.assertTrue(all(x[0] for x in out['baseline']))
        self.assertEqual(out['baseline'][3],[True,'partial'])
        self.assertEqual([x[0] for x in out['full']],[True,False,False,True,False,False])
        self.assertEqual(out['full'][3],[True,'won'])  # OU pushes cannot borrow MS coverage.
        self.assertEqual(out['preset'],'true')
        self.assertFalse(any(x[0] for x in out['conjunction']))  # No separate choices may satisfy separate filters.
        self.assertEqual([x[0] for x in out['general']],[False,False,True,False,False,False])
        self.assertEqual([x[0] for x in out['h3']],[True,True,True,True,False,False])
        self.assertEqual(out['reset'],out['baseline'])

    def test_history_upgrade_wires_controls_once_and_keeps_ranks(self):
        from new_reports import FILTER_SCRIPT,MATCH_SUMMARY_SCRIPT
        script=FILTER_SCRIPT
        start=script.index('function updateSummary(');end=script.index('function normalize(',start)
        script=script[:start]+MATCH_SUMMARY_SCRIPT+script[end:]
        script=script.replace('rows.map(row=>row.dataset.pick)',"rows.flatMap(row=>JSON.parse(row.dataset.picks||'[]'))")
        doc='<style></style><div data-history="{}" data-match-outcome="won" data-rank="7" data-confidence="0.65"></div><label class="check-filter"><input id="hide-finished"></label>'+script
        upgraded=upgrade_rule_html(doc)
        self.assertEqual(upgraded.count('id="history-source"'),1)
        self.assertIn('function filter(){readHistoryFilters();',upgraded)
        self.assertIn("click',()=>{clearHistoryFilters();",upgraded)
        self.assertIn('data-rank="7" data-confidence="0.65"',upgraded)
        self.assertEqual(upgraded,upgrade_rule_html(upgraded))

    def test_maximum_upgrades_previously_published_history_html(self):
        from new_reports import FILTER_SCRIPT
        # Model the existing v2 client with its original three-argument choice helper.
        old=CHOICE_SCRIPT.replace(',max=null','').replace('&&(max===null||!Number.isFinite(max)||(item.price>1&&item.price<=max))','').replace('&&max===null','')
        script=FILTER_SCRIPT.replace('function filter(){',old+'function filter(){',1).replace('below=min!==null&&Number.isFinite(min)&&!(odd>1&&odd>=min)','below=!filterChoices(row,min,pickValues)')
        doc='<style></style><input id="min-odds"><tr data-match-outcome="partial"></tr>'+script
        upgraded=upgrade_rule_html(doc)
        self.assertEqual(upgraded.count('id="max-odds"'),1)
        self.assertIn('filterChoices(row,min,pickValues,max)',upgraded)
        self.assertIn('item.price<=max',upgraded)
        self.assertIn("maxInput.value='';",upgraded)
        self.assertIn('min>max',upgraded)
        self.assertEqual(upgraded,upgrade_rule_html(upgraded))

    def test_each_price_and_visible_match_result(self):
        harness=r'''
const makeTile=(caption,price)=>({hidden:false,querySelector:s=>({textContent:s==='small'?price:caption})});
const tiles=[makeTile('2.5 Alt','1.77'),makeTile('KG Yok','1.56')];
const cell={innerHTML:'Alt: ✅ Tuttu<br>KG Yok: ❌ Yattı'};
const meta={innerHTML:'old',appendChild(){}};
const row={dataset:{picks:'["Alt","KG Yok"]',mbs:'3'},querySelectorAll:()=>tiles,querySelector:s=>s==='.bet-meta'?meta:cell};
const rows=[row],document={createElement:()=>({style:{}})};
'''+CHOICE_SCRIPT+r'''
const out=[];
for(const min of [1.5,1.7,1.8,null]){const show=filterChoices(row,min,[]);out.push([show,tiles.map(t=>!t.hidden),choiceViews.get(row).visibleOutcome,cell.innerHTML]);}
filterChoices(row,null,['KG Yok']);out.push([choiceViews.get(row).visibleOutcome,tiles.map(t=>!t.hidden)]);
console.log(JSON.stringify(out));
'''
        out=json.loads(subprocess.run(['node','-e',harness],text=True,capture_output=True,check=True).stdout)
        self.assertEqual(out[0][:3],[True,[True,True],'partial'])
        self.assertEqual(out[1][:3],[True,[True,True],'won'])
        self.assertNotIn('KG Yok',out[1][3])
        self.assertEqual(out[2][:3],[False,[True,True],'no-choice'])
        self.assertEqual(out[3][:3],[True,[True,True],'partial'])
        self.assertEqual(out[4],['lost',[True,True]])

    def test_no_mutation_of_frozen_markup_and_idempotence(self):
        doc='<style></style><tr data-match-outcome="partial">unchanged</tr><script>function updateSummary(){return row.dataset.matchOutcome||\'pending\';}function filter(){const below=min!==null&&Number.isFinite(min)&&!(odd>1&&odd>=min);}</script>'
        upgraded=upgrade_rule_html(doc)
        self.assertIn('<tr data-match-outcome="partial">unchanged</tr>',upgraded)
        self.assertIn('below=!filterChoices(row,min,pickValues)',upgraded)
        self.assertEqual(upgraded,upgrade_rule_html(upgraded))
        self.assertEqual(upgrade_rule_html('<html>legacy</html>'),'<html>legacy</html>')

    def test_600_rows_repeat_filter_has_no_dom_writes(self):
        harness=r"""
let writes=0,creates=0;
function cell(initial){let value=initial;return {get innerHTML(){return value;},set innerHTML(v){writes++;value=v;},appendChild(){writes++;}};}
function row(){const status=cell('Alt: ✅ Tuttu<br>KG Yok: ❌ Yattı'),meta=cell('original');const tiles=[['Alt','1.77'],['KG Yok','1.56']].map(([caption,price])=>({querySelector:s=>({textContent:s==='small'?price:caption})}));return {dataset:{picks:'["Alt","KG Yok"]'},querySelectorAll:()=>tiles,querySelector:s=>s==='.bet-meta'?meta:status};}
const rows=Array.from({length:600},row),document={createElement:()=>{creates++;return {style:{}};}};
"""+CHOICE_SCRIPT+r"""
for(let i=0;i<20;i++)for(const row of rows)filterChoices(row,null,[]);
const unchanged=[writes,creates];
for(const row of rows)filterChoices(row,1.7,[]);
const once=[writes,creates];
for(let i=0;i<20;i++)for(const row of rows)filterChoices(row,1.7,[]);
const repeated=[writes,creates];
for(const row of rows)filterChoices(row,1.8,[]);
console.log(JSON.stringify({unchanged,once,repeated,excluded:[writes,creates]}));
"""
        result=json.loads(subprocess.run(['node','-e',harness],text=True,capture_output=True,check=True).stdout)
        self.assertEqual(result['unchanged'],[0,0])
        self.assertGreater(result['once'][0],0)
        self.assertEqual(result['repeated'],result['once'])
        self.assertEqual(result['excluded'],result['once'])

    def test_existing_published_script_is_upgraded_and_frame_coalesced(self):
        doc='<style></style><tr data-match-outcome="partial">unchanged</tr><script>function updateSummary(){return row.dataset.visibleMatchOutcome||row.dataset.matchOutcome||\'pending\';}const choiceViews=new Map();oldHelper();function filter(){row.hidden=below;if(!row.hidden)n++;}input.addEventListener(\'input\',filter);setInterval(filter,30000);</script>'
        changed=upgrade_rule_html(doc)
        self.assertNotIn('oldHelper()',changed)
        self.assertIn('requestAnimationFrame',changed)
        self.assertIn("addEventListener('input',queueFilter)",changed)
        self.assertIn('if(row.hidden!==hide)',changed)
        self.assertEqual(changed,upgrade_rule_html(changed))
