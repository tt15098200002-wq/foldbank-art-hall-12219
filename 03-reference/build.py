"""Optional offline refresh of the classic script data bridge (Python 3.9+)."""
from pathlib import Path
import json
here = Path(__file__).resolve().parent
read = lambda name: json.loads((here.parent/'02-input'/name).read_text(encoding='utf-8'))
data = {'shows':read('exhibitions.json'), 'timing':read('scenarios.json')['delaysMs']}
(here/'catalog.js').write_text('const catalog = '+json.dumps(data,ensure_ascii=False,indent=2)+';\n',encoding='utf-8')
