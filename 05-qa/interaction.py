"""Additional independent keyboard, content and motion checks for the reference."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import os,sys,json,tempfile
root=Path(__file__).resolve().parents[1]
out=Path(sys.argv[1]) if len(sys.argv)>1 else Path(tempfile.mkdtemp(prefix='interaction-'))
out.mkdir(parents=True,exist_ok=True)
data=json.loads((root/'02-input/exhibitions.json').read_text(encoding='utf8'))
reports=[]
if not __debug__:raise RuntimeError('Run without -O')
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.environ.get('BROWSER'),args=['--disable-gpu'])
 for width,height in [(1440,960),(390,844),(320,700)]:
  p=b.new_page(offline=True,viewport=dict(width=width,height=height),is_mobile=width<500,has_touch=width<500)
  p.set_default_timeout(6000)
  errors=[]
  p.on('request',lambda r:None if r.url.startswith('file:') else errors.append(r.url))
  p.on('pageerror',lambda e:errors.append(str(e)))
  p.on('console',lambda m:errors.append(m.text) if m.type=='error' else None)
  p.goto((root/'03-reference/index.html').as_uri())
  p.evaluate("""()=>{window.samples=[];const begin=performance.now();
  function sample(){
   let c=document.querySelector('.cover'), a=document.querySelector('article')
   if(a&&wall.className==='wait'){
    let m=new DOMMatrix(getComputedStyle(a,'::after').transform)
    samples.push(['x',Math.round(m.m41)])
   }else if(c)samples.push(['opacity',+getComputedStyle(c).opacity])
   if(performance.now()-begin<2000)requestAnimationFrame(sample)
  }sample()}""")
  p.wait_for_selector('.shown')
  p.wait_for_timeout(600)
  xs=[v for k,v in p.evaluate('samples') if k=='x']
  fade=[v for k,v in p.evaluate('samples') if k=='opacity']
  assert min(xs)<0<max(xs) and any(0<v<1 for v in fade) and fade[-1]==1
  assert p.evaluate("""()=>getComputedStyle(document.body).backgroundColor==='rgb(246, 245, 239)' &&
  getComputedStyle(document.body).color==='rgb(22, 34, 36)' &&
  getComputedStyle(document.querySelector('.season')).color==='rgb(20, 59, 188)' &&
  document.querySelector('#notice').getAttribute('role')==='status'""")
  seq=[]
  for _ in range(22):
   p.keyboard.press('Tab')
   name=p.evaluate("""()=>{let a=document.activeElement;
     if(!a.matches(':focus-visible,#visit:focus-within')||getComputedStyle(a).outlineStyle==='none')return 'missing'
     return a.dataset.net||a.dataset.type||a.id||a.className}""")
   seq.append(name)
   if name=='open':break
  assert seq[:7]==['normal','slow','error','全部','绘画','装置','摄影'] and set(seq[7:])=={'visit','reset','open'},seq
  for i,row in enumerate(data):
   item=p.locator('article').nth(i)
   assert item.locator('.kind').inner_text()==row['type']
   assert item.locator('.num').inner_text().endswith(row['id'])
   assert item.locator('img').get_attribute('src')=='../02-input/posters/'+row['poster']
   p.keyboard.press('Enter');p.wait_for_selector('dialog[open]')
   assert p.inner_text('#detailTitle')==row['title'] and p.inner_text('#intro')==row['intro']
   assert row['room'] in p.inner_text('#where') and item.locator('.period').inner_text() in p.inner_text('#where')
   p.keyboard.press('Escape' if i%2==0 else 'Enter')
   assert item.locator('.open').evaluate('e=>e===document.activeElement')
   if i!=5:p.keyboard.press('Tab')
  p.focus('[data-net=slow]');p.keyboard.press('Enter')
  p.focus('[data-type=摄影]');p.keyboard.press('Space')
  assert p.locator('[data-net=slow][aria-pressed=true]').count()==1
  p.wait_for_timeout(1350)
  assert p.locator('.wait article').count()==2
  p.focus('#reset');p.keyboard.press('Enter');p.wait_for_selector('.shown')
  p.wait_for_timeout(1300)
  assert p.locator('.shown article').count()==6 and not errors
  reports.append(dict(width=width,keyboard=seq,detailsChecked=6,colors=True,
      sweepTranslationRange=[min(xs),max(xs)],intermediateOpacityFrames=sum(0<v<1 for v in fade),
      slowFilterAndReset=True,errors=errors))
  print(reports[-1],flush=True)
  p.close()
 b.close()
(out/'interaction.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
