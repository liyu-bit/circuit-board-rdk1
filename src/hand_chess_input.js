// Free movement previews only; a new pinch confirms a chess action.
class TapGate {
 constructor(){this.reset();}
 reset(){this.session=null;this.id=0;}
 consume(packet,enabled){
  const e=packet.pinch;
  if(this.session!==packet.session_id){this.session=packet.session_id;this.id=e?.id||0;return null;}
  if(!e||e.id<=this.id)return null;
  this.id=e.id;
  return enabled&&Number.isFinite(e.age)&&e.age>=0&&e.age<.8?e:null;
 }
}
const style=document.createElement('style');
style.textContent='#hud,#right-hud,#style-bar{display:none!important}#trial{position:fixed;right:0;top:0;bottom:0;width:380px;box-sizing:border-box;background:#14202b;color:#eef6ff;padding:18px;overflow:auto;font:15px/1.7 sans-serif;z-index:50}#trial h2{font-size:20px;margin:0 0 12px}#trial button{padding:10px 12px;margin:8px 5px 8px 0;background:#b9efff;border:0;border-radius:7px;color:#12202b;cursor:pointer}#trial button:disabled{opacity:.45}#trial p{margin:10px 0}#camera-wrap{position:relative;width:100%;aspect-ratio:4/3;background:#080e14}#camera-preview{width:100%;height:100%;object-fit:fill;cursor:crosshair}#corner-overlay{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}#trial small{color:#adc0d0}';
document.head.appendChild(style);
const panel=document.createElement('aside');panel.id='trial';
panel.innerHTML='<h2>捏合走棋 · 红黑对弈</h2><p id="trial-step"></p><div id="camera-wrap" hidden><img id="camera-preview" alt="摄像头画面"><svg id="corner-overlay" viewBox="0 0 640 480"></svg></div><p id="trial-help"></p><button id="trial-next"></button><button id="trial-back" hidden>重新圈定桌面</button><button id="trial-retry" hidden>重试/唤醒相机</button><button id="trial-switch" hidden>切换镜头(手机/内置)</button><p id="hand-cam-badge" style="margin:4px 0;font-size:13px;color:#7ee787"></p><p id="game-status"></p><p id="action-status">食指指向，拇指贴合确认</p><button id="new-game">重新开局</button><button id="cancel-selection">取消选子</button><p id="hand-status">摄像头尚未开启</p><small>左边是屏幕棋盘，右边是你的桌面。真实桌面上暂时没有投影。</small>';
document.body.appendChild(panel);
const pointer=document.createElement('div');pointer.style.cssText='position:fixed;width:30px;height:30px;border:3px solid cyan;border-radius:50%;transform:translate(-50%,-50%);pointer-events:none;color:white;font:12px sans-serif;z-index:40;display:none';document.body.appendChild(pointer);
resizeCanvas=function(){
 const dpr=window.devicePixelRatio||1,w=Math.max(220,innerWidth-380),h=innerHeight;
 canvas.width=Math.floor(w*dpr);canvas.height=Math.floor(h*dpr);canvas.style.width=w+'px';canvas.style.height=h+'px';document.getElementById('canvas-container').style.width=w+'px';ctx.setTransform(dpr,0,0,dpr,0,0);
 const cell=Math.min((w-80)/8,(h-100)/9);Board.width=cell*8;Board.height=cell*9;Board.cellW=Board.cellH=cell;Board.startX=(w-Board.width)/2;Board.startY=(h-Board.height)/2;
};window.addEventListener('resize',resizeCanvas);resizeCanvas();
let step=0,cameraOn=false,corners=[],saving=false,armed=false,gate=new TapGate();
const title=document.getElementById('trial-step'),help=document.getElementById('trial-help'),next=document.getElementById('trial-next'),status=document.getElementById('hand-status'),preview=document.getElementById('camera-preview'),overlay=document.getElementById('corner-overlay');
const labels=['左上','右上','右下','左下'];
function setStep(n){
 step=n;armed=false;gate.reset();
 title.textContent=['① 开启摄像头','② 圈定桌面区域','③ 只看光圈，暂不走棋','④ 捏合选子，再捏合落点'][n];
 help.textContent=['把手暂时移开，桌面留出一块空区域。点击下面按钮。','在上方画面依次点桌面区域的左上、右上、右下、左下。选完整可见的区域，无需纸张。','移动食指，确认右侧网格与左侧光圈位置对应，再开始对弈。','食指指向棋子，拇指贴合食指选中；松开后移动到目标，再捏合落子。红黑轮流。'][n];
 next.textContent=['开启摄像头','等待点击四个角','位置对应，开始对弈','暂停 / 继续'][n];next.disabled=n===1;
 document.getElementById('trial-back').hidden=n===0;document.getElementById('trial-retry').hidden=n===0;document.getElementById('trial-switch').hidden=n===0;
}
async function post(path,body){const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined});const data=await r.json();if(!r.ok)throw Error(data.error||'请求失败');return data;}
next.onclick=async()=>{try{
 if(step===0){await post('/start');cameraOn=true;document.getElementById('camera-wrap').hidden=false;setStep(1);}
 else if(step===2){initAudio();initPieces();setStep(3);armed=true;}
 else if(step===3){armed=!armed;gate.reset();}
 
}catch(e){status.textContent=e.message;}};
document.getElementById('trial-back').onclick=()=>{corners=[];overlay.innerHTML='';setStep(1);};
document.getElementById('trial-retry').onclick=async()=>{armed=false;try{await post('/start');}catch(e){status.textContent=e.message;}};
document.getElementById('trial-switch').onclick=async()=>{armed=false;try{await post('/switch');}catch(e){status.textContent=e.message;}};
preview.onclick=async e=>{
 if(step!==1||saving||!preview.naturalWidth)return;
 const r=preview.getBoundingClientRect();corners.push([(e.clientX-r.left)*640/r.width,(e.clientY-r.top)*480/r.height]);
 overlay.innerHTML=corners.map(([x,y],i)=>`<circle cx="${x}" cy="${y}" r="7" fill="yellow"/><text x="${x+10}" y="${y}" fill="yellow" font-size="20">${i+1}</text>`).join('');
 help.textContent=corners.length<4?`已选 ${corners.length} 个角。下一点：${labels[corners.length]}。`:'正在建立位置对应…';
 if(corners.length===4){saving=true;try{await post('/calibrate',corners);setStep(2);}catch(err){corners=[];overlay.innerHTML='';help.textContent=err.message;}finally{saving=false;}}
};
window.addEventListener('blur',()=>{armed=false;gate.reset();});
function handleHandConfirm(col,row){
 const feedback=document.getElementById('action-status');
 if(winner){feedback.textContent='本局结束，请重新开局';return false;}
 if(activeMoveAnim||flyingProjectile)return false;
 const target=getPieceAt(col,row);
 if(!selectedPiece&&(!target||target.side!==currentTurn)){
  feedback.textContent='请指向当前方棋子并捏合';return false;
 }
 if(selectedPiece&&target?.side!==currentTurn){
  const allowed=[...legalMoves,...legalCaptures].some(p=>p.col===col&&p.row===row);
  if(!allowed){feedback.textContent='此处不能落子，已保留选中棋子，请重新指向目标并捏合';return false;}
 }
 handleCellAction(col,row);
 feedback.textContent=activeMoveAnim||flyingProjectile?'正在走棋…':selectedPiece?'已选中棋子，请移动到目标并捏合':'已取消选择';
 return true;
}
function confirmPosition(u,v){
 if(!Number.isFinite(u)||!Number.isFinite(v)||u<-.12||u>1.12||v<-.12||v>1.12)return false;
 const x=Math.max(0,Math.min(8,u*8)),y=Math.max(0,Math.min(9,v*9));
 const col=Math.round(x),row=Math.round(y);
 if(Math.hypot(x-col,y-row)>.55){document.getElementById('action-status').textContent='离交叉点太远，请靠近后捏合';return false;}
 return handleHandConfirm(col,row);
}
document.getElementById('new-game').onclick=()=>{initPieces();gate.reset();document.getElementById('action-status').textContent='新局：红方先行';};
document.getElementById('cancel-selection').onclick=()=>{selectedPiece=null;legalMoves=[];legalCaptures=[];};
async function pollHand(){
 try{
  const r=await fetch('/hand',{cache:'no-store',signal:AbortSignal.timeout(1000)});if(!r.ok)throw Error('连接失败');const p=await r.json();
  const valid=p.detected&&Number.isFinite(p.u)&&Number.isFinite(p.v)&&p.u>=-.12&&p.u<=1.12&&p.v>=-.12&&p.v<=1.12;
  document.getElementById('hand-cam-badge').textContent='当前镜头: '+(p.camera_name||'未开启');
  status.textContent=p.status+(step===3?(armed?' · 捏合确认已开启':' · 已暂停，请点“暂停 / 继续”'):'')+(p.pinch_closed?' · 已捏合，请松开':' · 等待捏合');
  document.getElementById('game-status').textContent=(winner?'本局结束':(currentTurn==='red'?'红方回合':'黑方回合'))+(selectedPiece?' · 已选中棋子':' · 待选子');
  if(valid&&step>=2){
   const pos=gridToScreen(Math.max(0,Math.min(8,p.u*8)),Math.max(0,Math.min(9,p.v*9)));pointer.style.display='block';pointer.style.left=pos.x+'px';pointer.style.top=pos.y+'px';pointer.style.borderColor=p.snapped?'cyan':'orange';
  }else pointer.style.display='none';
  const event=gate.consume(p,step===3&&armed);
  if(event)confirmPosition(event.u,event.v);
 }catch(e){armed=false;gate.reset();pointer.style.display='none';status.textContent='联调服务未连接';}
 setTimeout(pollHand,70);
}
async function refreshCamera(){if(cameraOn){try{const r=await fetch('/camera.jpg',{signal:AbortSignal.timeout(1000)});if(r.ok){const url=URL.createObjectURL(await r.blob()),old=preview.src;preview.src=url;if(old.startsWith('blob:'))URL.revokeObjectURL(old);}}catch(e){}}setTimeout(refreshCamera,140);}
setStep(0);pollHand();refreshCamera();
