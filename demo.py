"""Loopback-only browser demonstration of the actual offline Brain."""
import json
import secrets
from http.server import BaseHTTPRequestHandler, HTTPServer
from rover import Brain, Memory

PAGE = r"""<!doctype html><html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>ROVER Lab</title><style>
body{background:#101820;color:#edf6fa;font:16px system-ui;max-width:720px;margin:40px auto;padding:20px}small{color:#a4bac8}section{background:#1b2a35;padding:20px;border-radius:16px;margin:16px 0} .eyes{display:flex;justify-content:center;gap:32px;margin:25px}.eyes b{background:#7ee6e0;width:48px;height:68px;border-radius:25px}button,input{font:inherit;padding:12px;border-radius:8px;border:1px solid #45606f}button{background:#7ee6e0;color:#10212b;cursor:pointer;margin:4px}input{background:#101820;color:white;width:65%}#log{white-space:pre-wrap;min-height:120px;max-height:350px;overflow:auto}h1{margin-bottom:0}</style>
<h1>ROVER / Lab</h1><small>Offline software demonstration · No connected hardware</small><section><div class="eyes"><b></b><b></b></div><div id="log" role="log" aria-live="polite">ROVER: Ready to test.</div><form id="form"><input id="msg" maxlength="2000" required placeholder="Talk to ROVER"><button>Send</button></form></section>
<section><small>Try these commands</small><div id="examples"></div><label><input style="width:auto" type="checkbox" id="speak"> Read replies using browser voice (not Piper)</label></section>
<script>
const log=document.querySelector('#log'), msg=document.querySelector('#msg'), form=document.querySelector('#form');let busy=false;
async function send(text){if(busy)return;busy=true;log.textContent+='\nYou: '+text;try{const r=await fetch('/chat',{method:'POST',headers:{'Content-Type':'application/json','X-Rover-Token':'TOKEN'},body:JSON.stringify({text})});if(!r.ok)throw Error('Request failed');const d=await r.json();log.textContent+='\nROVER: '+d.reply;if(document.querySelector('#speak').checked&&'speechSynthesis' in window)speechSynthesis.speak(new SpeechSynthesisUtterance(d.reply));}catch(e){log.textContent+='\nUnable to reach ROVER.'}finally{busy=false;log.scrollTop=log.scrollHeight;}}
form.onsubmit=e=>{e.preventDefault();send(msg.value);msg.value='';};for(const t of ['Remember my name is Alex','What is my name?','Remind me in 1 minute to study','List reminders','Look left','Tell me the time']){const b=document.createElement('button');b.textContent=t;b.onclick=()=>send(t);document.querySelector('#examples').append(b);}
</script></html>"""

def serve(port=8765):
    memory=Memory(':memory:')
    brain=Brain(memory)
    token=secrets.token_hex(32)
    class Handler(BaseHTTPRequestHandler):
        def send_data(self, status, data, kind):
            self.send_response(status)
            self.send_header('Content-Type',kind)
            self.send_header('Content-Length',str(len(data)))
            self.send_header('Cache-Control','no-store')
            self.end_headers()
            self.wfile.write(data)
        def do_GET(self):
            if self.headers.get('Host') != f'127.0.0.1:{self.server.server_port}':
                self.send_error(403)
                return
            if self.path != '/':
                self.send_error(404)
                return
            self.send_data(200,PAGE.replace('TOKEN',token).encode(),'text/html; charset=utf-8')
        def do_POST(self):
            if self.headers.get('Host') != f'127.0.0.1:{self.server.server_port}' or self.path != '/chat' or self.headers.get('X-Rover-Token') != token:
                self.send_error(403)
                return
            try:
                length=int(self.headers.get('Content-Length','0'))
                if not 0 < length <= 16000:
                    raise ValueError()
                text=json.loads(self.rfile.read(length))['text']
                if not isinstance(text,str) or len(text)>2000:
                    raise ValueError()
            except (ValueError,KeyError,TypeError):
                self.send_error(400)
                return
            self.send_data(200,json.dumps({'reply':brain.respond(text)}).encode(),'application/json')
    try:
        with HTTPServer(('127.0.0.1',port),Handler) as server:
            print(f'ROVER demo: http://127.0.0.1:{server.server_port}',flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        memory.close()

if __name__=='__main__':
    serve()
