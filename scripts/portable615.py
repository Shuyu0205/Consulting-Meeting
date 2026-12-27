"""Build a single offline rehearsal from the same UI. No third-party bundler or requests."""
from pathlib import Path
import sys
import base64
import re
import hashlib

base=Path(__file__).resolve().parents[1] / 'v6' / 'web'
output=Path(sys.argv[1]) if len(sys.argv)>1 else Path('CONTRA-6.15.html')
def get(name):
    return (base/name).read_text(encoding='utf-8')
def image64(f,mime):
    return 'data:'+mime+';base64,'+base64.b64encode(f.read_bytes()).decode()
def body(name):
    return re.sub(r'^(?:import[^\n]+;|export )','',get(name+'.js'),flags=re.M)
ui=body('ui').split("async function api(")[0]
front=body('work615')
# Even on a server, this build can neither submit inputs nor import documents.
front=front[:front.index('async function call(')]+"""
async function call(){throw Error('独立演示不连接会谈服务。')}
"""+front[front.index('// Only the draft'):]
front=front[:front.index('async function upload(')]+"""
async function upload(){return}
function removeFile(){return}
"""+front[front.index('function editPerson('):]
front=front.replace("const PORTABLE=Boolean(document.body.hasAttribute('data-portable'))","const PORTABLE=true").replace('contra615.workspace.2','contra615.portable.2')
code="""'use strict';
(()=>{
""" + ui+"""
const h=esc;
const table=(()=>{
""" +body('table615')+"""
return table;
})();
""" + body('sample614')+'\n'+body('practice615')+'\n'+front+'\n})();\n'
assert all(key not in code for key in ['</script','fetch(','getUserMedia(','/api/','XMLHttpRequest','WebSocket('])
css=get('work615.css')+'\n'+get('table615.css')+'\n'
doc=get('work615.html').replace('<body>','<body data-portable>')
doc=doc.replace('./mark.svg',image64(base/'mark.svg','image/svg+xml'))
doc=doc[:doc.index('  <link rel="stylesheet"')]+'  <style>'+css+'</style>\n'+doc[doc.index('</head>'):]
doc=doc[:doc.index('<script src="./voice.js"')]+'<script>'+code+'</script>\n</body></html>\n'
digest=base64.b64encode(hashlib.sha256(code.encode()).digest()).decode()
policy=f"default-src 'none';script-src 'sha256-{digest}';style-src 'unsafe-inline';img-src data:;object-src 'none';connect-src 'none';base-uri 'none';form-action 'none'"
doc=doc.replace('<meta charset="utf-8">','<meta charset="utf-8">\n  <meta http-equiv="Content-Security-Policy" content="'+policy+'">')
doc=doc.replace('  <noscript>请下载完整 HTML 并用允许 JavaScript 的桌面浏览器打开。</noscript>','')
fallback='<div id="fallback"><b>CONTRA 中国好客户　·　6.15 离线情景演示</b><p>下载本文件，在允许 JavaScript 的桌面浏览器中打开。演示内置虚构方案，不连接模型。</p><p>进入会谈，填入开场示例并结束开场。再试写一段主稿，稍作停顿，回应下方插问即可返回主稿。</p></div>'
if len(sys.argv)>2:
    fallback+='<img src="'+image64(Path(sys.argv[2]),'image/png')+'" alt="虚构演示中的插问与主稿" style="display:block;width:100%;margin-top:18px">'
doc=doc.replace('<span role="status">正在打开会谈室…</span>', '<span role="status">正在打开会谈室…</span>'+fallback)
doc=doc.replace('<style>', '<style>#loading:has(#fallback){max-width:1060px;margin:5vh auto;text-align:left}#fallback p{margin:10px 0}#loading span[role=status]{display:none}#loading:has(#reload:not([hidden])) span[role=status]{display:block;color:#9a431f}\n')
output.write_text(doc,encoding='utf8')
print(output,output.stat().st_size,hashlib.sha256(output.read_bytes()).hexdigest())
