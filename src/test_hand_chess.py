"""Run: python -B test_hand_chess.py. No camera is opened."""
import json
import subprocess
import threading
import time
import urllib.request
from pathlib import Path
import hand_chess_bridge as b

assert b.worker is None
assert not b.calib.is_calibrated()
assert b.validate_corners([[50,50],[550,50],[550,430],[50,430]])
for bad in ([[50,50],[550,430],[550,50],[50,430]], [[0,0]]*4, [[-1,0],[500,0],[500,400],[0,400]]):
    try: b.validate_corners(bad)
    except ValueError: pass
    else: raise AssertionError('Invalid corners accepted')
server=b.ThreadingHTTPServer(('127.0.0.1',0),b.Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
base=f'http://127.0.0.1:{server.server_port}'
try:
    assert '/hand_chess_input.js' in urllib.request.urlopen(base).read().decode()
    b.state={'detected':True,'status':'test'};b.last_frame=time.monotonic()-1
    assert not json.load(urllib.request.urlopen(base+'/hand'))['detected']
    assert b.worker is None
finally: server.shutdown();server.server_close()
js=r'''
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const html=fs.readFileSync('stage5_hologram_chess.html','utf8');
const input=fs.readFileSync('hand_chess_input.js','utf8');
const elements=new Map();
const ctx={setTransform(){},scale(){}};
const element=()=>({style:{},classList:{toggle(){}},appendChild(){},addEventListener(){},getContext(){return ctx;}});
const sandbox={document:{head:element(),body:element(),createElement:element,getElementById(id){if(!elements.has(id))elements.set(id,element());return elements.get(id);}},window:{innerWidth:1280,innerHeight:720,devicePixelRatio:1,addEventListener(){}},innerWidth:1280,innerHeight:720,performance:{now:()=>0},requestAnimationFrame(){},setTimeout(){},fetch:()=>new Promise(()=>{}),AbortSignal:{timeout(){}},console};
vm.createContext(sandbox);
vm.runInContext(html.match(/<script>([\s\S]*?)<\/script>/)[1],sandbox);
vm.runInContext(input,sandbox);
vm.runInContext(`
initAudio=()=>{};
const g=new TapGate();g.consume({session_id:'x'},true);
const pkt={session_id:'x',pinch:{id:1,age:.1}};
if(!g.consume(pkt,true)||g.consume(pkt,true))throw Error('Dedup');
pkt.pinch.id=2;if(g.consume(pkt,false)||g.consume(pkt,true))throw Error('Paused replay');
if(!confirmPosition(-.02,6/9))throw Error('Edge pawn not selected');
if(selectedPiece?.side!=='red')throw Error('Edge selection failed');
selectedPiece=null;legalMoves=[];legalCaptures=[];
function move(c,r,x,y){
 if(!handleHandConfirm(c,r)||!selectedPiece)throw Error('Selection');
 if(!handleHandConfirm(x,y)||!activeMoveAnim)throw Error('Move');
 finalizeMove(activeMoveAnim.piece,activeMoveAnim.destCol,activeMoveAnim.destRow,null);activeMoveAnim=null;
}
if(handleHandConfirm(0,3))throw Error('Wrong side');
handleHandConfirm(0,6);
if(handleHandConfirm(1,5)||!selectedPiece||currentTurn!=='red')throw Error('Invalid move');
selectedPiece=null;legalMoves=[];legalCaptures=[];
move(0,6,0,5);if(currentTurn!=='black')throw Error('Turn');
move(0,3,0,4);move(1,9,2,7);move(1,0,2,2);
if(getPieceAt(2,7)?.type!=='N'||currentTurn!=='red')throw Error('Multi turn');
if(step!==0||cameraOn||armed)throw Error('Camera or controls enabled on load');
`,sandbox);
console.log('PASS: combined page JS, event dedup, invalid moves, four alternating moves, starts idle');
'''
subprocess.run(['node','-e',js],check=True,cwd=Path(__file__).parent)
print('PASS: corner validation, local page serving, stale detection suppression, camera stays off')

