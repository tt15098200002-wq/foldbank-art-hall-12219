"""Optional silent evidence capture. Requires Playwright, Chromium and FFmpeg."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import os, time, subprocess, json, sys, bisect
root=Path(__file__).resolve().parents[1]
target=Path(sys.argv[1] if len(sys.argv)>1 else 'replay')
target.mkdir(parents=True,exist_ok=True)
actions=[(2.05,'[data-net=slow]'),(6.25,'[data-type=摄影]'),(6.75,'[data-net=error]'),
         (8.55,'#message button'),(10.9,'#visit'),(13.25,'#message button'),(15.45,'.open')]
frames=[];times=[];events=[]
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=os.environ.get('BROWSER'),args=['--disable-gpu'])
    page=b.new_page(offline=True,viewport={'width':1280,'height':900},locale='zh-CN')
    page.set_default_timeout(1500)
    page.goto((root/'03-reference/index.html').as_uri())
    start=time.monotonic()
    while True:
        elapsed=time.monotonic()-start
        if elapsed>=17.5:break
        if actions and elapsed>=actions[0][0]:
            _,sel=actions.pop(0)
            if sel=='#visit':page.fill(sel,'2027-05-01')
            else:page.locator(sel).first.click()
            events.append([round(time.monotonic()-start,3),sel,page.inner_text('#notice')])
        times.append(time.monotonic()-start)
        frames.append(page.screenshot(type='jpeg',quality=94))
        time.sleep(max(0,times[-1]+.04-(time.monotonic()-start)))
    assert not actions and page.locator('dialog[open]').count()
    b.close()
# Resample actual screenshot timestamps to a constant frame rate without speeding up waits.
proc=subprocess.Popen(['ffmpeg','-v','error','-y','-f','image2pipe','-vcodec','mjpeg','-r','25','-i','-',
 '-an','-c:v','libx264','-crf','17','-threads','3','-pix_fmt','yuv420p','-movflags','+faststart',
 str(target/'walkthrough.mp4')],stdin=subprocess.PIPE)
for i in range(round(elapsed*25)):
    proc.stdin.write(frames[max(0,bisect.bisect_right(times,i/25)-1)])
proc.stdin.close()
assert proc.wait()==0
log=dict(actions=events,screenshots=len(frames),longestGapSeconds=round(max(b-a for a,b in zip(times,times[1:])),3))
(target/'capture.json').write_text(json.dumps(log,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
print(log)
