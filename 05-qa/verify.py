"""Run against the local entry. No HTTP server or downloads. Writes to a new output directory."""
from pathlib import Path
import os, time, sys, json, tempfile
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[1]) if len(sys.argv)>1 else Path(tempfile.mkdtemp(prefix='foldbank-'))
OUT.mkdir(exist_ok=True, parents=True)
if not __debug__:raise RuntimeError('Run without -O to enable assertions')
def read(name):return json.loads((ROOT/'02-input'/name).read_text(encoding='utf8'))
fixtures=read('scenarios.json')
data=read('exhibitions.json')
byid={item['id']:item for item in data}
assert list(byid)==['01','02','03','04','05','06']
assert all((ROOT/'02-input/posters'/item['poster']).is_file() for item in data)
for medium,date,expected in fixtures['filters']:
    assert [r['id'] for r in data if medium in ['全部',r['type']] and
            (not date or r['start']<=date<=r['end'])]==expected
results={'entry':'03-reference/index.html','network':'offline','viewports':[]}
def test(browser,w,h):
    log={'viewport':[w,h],'touchEmulation':w<500,'checks':[]}
    results['viewports'].append(log)
    def ok(name):log['checks'].append(name)
    errors=[];remote=[];files=set()
    ctx=browser.new_context(viewport={'width':w,'height':h},offline=True,locale='zh-CN',
                            has_touch=w<500,is_mobile=w<500)
    p=ctx.new_page()
    p.set_default_timeout(6500)
    p.on('request',lambda r:files.add(r.url.split('/')[-1]) if r.url.startswith('file:') else remote.append(r.url))
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.on('console',lambda m:errors.append(m.text) if m.type=='error' else None)
    p.on('requestfailed',lambda r:errors.append(r.url.split('/')[-1]))
    p.add_init_script("""window.shifts=[];window.intervals=[];let since;
    new MutationObserver(rs=>{for(const r of rs){
      if(r.target.id!=='wall')continue
      if(r.target.className==='wait')since=performance.now()
      else if(since){intervals.push([r.target.className,Math.round(performance.now()-since)]);since=null}
    }}).observe(document,{attributes:true,subtree:true,attributeFilter:['class']});
    if(PerformanceObserver.supportedEntryTypes.includes('layout-shift'))
    new PerformanceObserver(list=>list.getEntries().forEach(e=>shifts.push(e.value))).observe({type:'layout-shift',buffered:true})""")
    p.goto((ROOT/'03-reference/index.html').as_uri())
    assert p.evaluate('catalog.shows')==data and p.evaluate('catalog.timing')==fixtures['delaysMs']
    ok('JSON bridge equals fixtures')
    def key(selector,button='Enter'):
        p.focus(selector);p.keyboard.press(button)
    def activate(sel):
        if w<500:p.tap(sel)
        else:p.click(sel)
    def shot(name):p.screenshot(path=OUT/f'{w}-{name}.png',full_page=(name!='skeleton'))
    def geometry():
        return p.evaluate("""()=>Array.from(document.querySelectorAll('#wall article,#wall .slot'),el=>{
            const r=el.getBoundingClientRect();return [r.x,r.y,r.width,r.height]})""")
    def fit():
        assert p.evaluate("""()=>document.documentElement.scrollWidth<=innerWidth&&
        [...document.querySelectorAll('.info,.title,.tail,.period,article,button')].every(e=>
        e.scrollWidth<=e.clientWidth+1&&e.scrollHeight<=e.clientHeight+1)""")
    def busy():
        assert p.locator('#wall.wait[aria-busy=true][aria-hidden=true]').count()==1
        assert not p.locator('.open:visible').count()
        fit();return geometry()
    def ready(expected):
        p.wait_for_selector('#wall.shown[aria-busy=false]')
        assert not p.locator('#message:visible').count()
        assert p.locator('article').evaluate_all('(els)=>els.map(e=>e.dataset.id)')==expected
        assert p.locator('.title').all_text_contents()==[byid[x]['title'] for x in expected]
        assert p.locator('.room').all_text_contents()==[byid[x]['room'] for x in expected]
        assert p.locator('.period').all_text_contents()==[byid[x]['start'].replace('-','.')+' — '+byid[x]['end'][5:].replace('-','.') for x in expected]
        assert p.evaluate('Array.from(document.images).every(e=>e.complete&&e.naturalWidth>0)')
        assert f'共 {len(expected)} 场' in p.inner_text('#notice')
        fit()
    def compare(before,tag):
        after=geometry()
        assert len(before)==len(after)>0
        delta=max(abs(x-y) for a,b in zip(before,after) for x,y in zip(a,b))
        assert delta<=1,(tag,delta)
        log[tag]={'rectangles':len(before),'maxDeltaPx':delta,'firstCard':after[0]}
    all_ids=list(byid)
    first=busy()
    assert len(first)==36
    assert p.evaluate("getComputedStyle(document.querySelector('article'),'::after').animationDuration")=='1.45s'
    p.wait_for_timeout(370);shot('skeleton')
    ready(all_ids)
    assert p.evaluate("getComputedStyle(document.querySelector('.cover')).animationDuration")=='0.32s'
    compare(first,'atReveal')
    p.wait_for_timeout(400);compare(first,'settled')

    log['initialLayoutShiftSum']=p.evaluate('shifts.reduce((x,y)=>x+y,0)')
    assert log['initialLayoutShiftSum']<.001,log['initialLayoutShiftSum']
    shot('ready')
    cover=first[1];title=first[3]
    assert (cover[0]+cover[2]<=title[0] if w>670 else cover[1]+cover[3]<=title[1])
    ok('6 decoded posters, 36 slots, layout direction, sweep and reveal durations')
    p.keyboard.press('Tab')
    assert p.evaluate('document.activeElement.dataset.net')=='normal'
    p.keyboard.press('Tab');p.keyboard.press('Space')
    assert p.evaluate('document.activeElement.dataset.net')=='slow'
    p.wait_for_timeout(1500);before=busy()
    ready(all_ids)
    log['normalMs'],log['slowMs']=p.evaluate('intervals.slice(0,2).map(r=>r[1])')
    assert 1150<=log['normalMs']<1700
    assert 3400<=log['slowMs']<5600
    compare(before,'slow')
    ok('Tab, Space, slow pending at 1500 ms, resolved')
    key('.open');p.wait_for_selector('dialog[open]')
    assert p.inner_text('#intro')==data[0]['intro']
    assert p.evaluate("document.activeElement.matches('dialog button')")
    p.keyboard.press('Escape')
    assert p.evaluate("document.activeElement.matches('.open')")
    ok('detail modal, Escape and focus return')
    # Each external control is exercised using the actual UI.
    activate('[data-net=normal]')
    for medium,date,expected in fixtures['filters']:
        activate('[data-type="'+medium+'"]')
        if p.input_value('#visit')!=date:p.fill('#visit',date)
        if expected:
            before=busy();ready(expected);compare(before,'filtered')
        else:
            p.wait_for_selector('#message:visible')
            assert not p.locator('article').count() and '没有展览' in p.inner_text('#message')
            fit()
            if date=='2027-05-01':shot('empty')
    log['filtersPassed']=len(fixtures['filters'])
    key('#message button')
    ready(all_ids);assert p.input_value('#visit')==''
    ok('inclusive date endpoints, intersection, empty and clear')
    activate('[data-type=绘画]');p.fill('#visit','2027-04-13')
    activate('[data-net=error]');busy();p.wait_for_selector('#message:visible')
    assert '重试'==p.inner_text('#message button') and not p.locator('article').count()
    log['errorMs']=p.evaluate('intervals.at(-1)[1]')
    assert 850<=log['errorMs']<1400
    fit();shot('error');key('#message button')
    busy();ready(['04'])
    assert p.input_value('#visit')=='2027-04-13' and p.locator('[data-type=绘画][aria-pressed=true]').count()
    assert p.evaluate("document.activeElement.dataset.net==='normal'")
    ok('failure, keyboard retry preserves both filters, valid focus')
    activate('#reset');ready(all_ids)
    p.evaluate("""()=>{window.historyLog=[];new MutationObserver(()=>{
       if(wall.className!=='wait')historyLog.push([wall.className,[...wall.children].map(c=>c.dataset.id)])
       }).observe(wall,{attributes:true,attributeFilter:['class']})}""")
    started=time.monotonic()
    actual=[]
    for t,action in fixtures['race']:
        p.wait_for_timeout(max(0,t-(time.monotonic()-started)*1000))
        activate(('[data-net=' if action in fixtures['delaysMs'] else '[data-type=')+action+']')
        actual.append(round((time.monotonic()-started)*1000))
    assert actual[-1]<900,actual
    p.wait_for_timeout(fixtures['raceExpected']['afterMs'])
    ready(fixtures['raceExpected']['ids'])
    log['rapidOffsetsMs']=actual
    log['rapidCommits']=p.evaluate('historyLog')
    assert log['rapidCommits']==[['shown',['02','05']]]
    assert p.locator('[data-net=normal][aria-pressed=true]').count()==1
    ok('race: no stale results or error for 4000 ms after last intent')
    p.emulate_media(reduced_motion='reduce')
    key('#reset');before=busy()
    assert p.evaluate('document.getAnimations().length===0')
    ready(all_ids);compare(before,'reduced')
    assert p.evaluate('document.getAnimations().length===0')
    ok('reduced motion: no active animations, same content')
    # Simulate a late asynchronous image response without any network traffic.
    p.evaluate("""()=>{const original=HTMLImageElement.prototype.decode;
        window.historyLog.length=0
        HTMLImageElement.prototype.decode=function(){
          HTMLImageElement.prototype.decode=original
          return original.call(this).then(()=>new Promise(done=>window.releaseOld=done))
        }
    }""")
    key('[data-type=绘画]');p.wait_for_timeout(1380);busy()
    key('[data-type=摄影]');ready(['03','06'])
    p.evaluate('releaseOld()');p.wait_for_timeout(120)
    assert p.evaluate('historyLog')==[['shown',['03','06']]]
    ok('delayed decode injected for one stale request, last filter retained')
    p.fill('#visit','2027-07-01');key('[data-net=error]')
    p.wait_for_selector('#message:visible')
    assert p.inner_text('#message button')=='重试'
    key('#message button');p.wait_for_selector('#message:visible')
    assert p.inner_text('#message button')=='查看全部展览'
    ok('failure takes priority over zero matches, retry resolves empty')
    if w==1440:
        key('#reset');ready(all_ids)
        widths=[671,860,861,1050,1051,670,768,1024]
        for width in widths:
            p.set_viewport_size({'width':width,'height':900});fit()
            g=geometry()
            assert (g[0][1]==g[6][1])==(width>=861)
            assert (g[1][1]+g[1][3]<=g[3][1])==(width<=670)
        log['extraWidths']=widths
        ok('resize breakpoints, no horizontal overflow')
    assert not errors and not remote,(errors,remote)
    log.update(jsAndResourceErrors=errors,externalRequests=remote,localFiles=sorted(files))
    log['pass']=True
    print(w,'PASS',log['slowMs'],actual,flush=True)
    ctx.close()
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.environ.get('BROWSER'),args=['--disable-gpu'])
    results['chromium']=browser.version
    for size in [(1440,960),(390,844),(320,700)]:test(browser,*size)
    browser.close()
(OUT/'report.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print('Evidence:',OUT)
