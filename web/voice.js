// Never send microphone audio to the site or a provider. Require on-device
// recognition and let the user edit the transcript before submitting.
window.ContraVoice=class{
 constructor({onState,onText}){
  this.onState=onState;this.onText=onText;
  this.Engine=window.SpeechRecognition||window.webkitSpeechRecognition;
  this.supported=!!(this.Engine&&'processLocally' in this.Engine.prototype);
  this.recording=false;this.busy=false;
  window.addEventListener('pagehide',()=>this.cancel());
  document.addEventListener('visibilitychange',()=>{if(document.hidden&&this.busy)this.cancel()});
 }
 update(state,message){
  this.recording=state==='recording';
  this.busy=['recording','processing','starting'].includes(state);
  this.onState({state,message,recording:this.recording});
 }
 start(){
  if(this.busy||!this.supported)return;
  const mic=this.mic=new this.Engine();
  this.update('starting','请允许麦克风。只使用本机中文听写。');
  const error=()=>{if(this.mic!==mic)return;this.mic=null;this.update('error','请检查麦克风权限和浏览器中文离线语音包，也可以使用键盘或系统听写。')};
  mic.onerror=error;
  mic.onstart=()=>{if(this.mic===mic)this.update('recording','正在本机听写，点击停止后可编辑。')};
  mic.onresult=e=>{if(this.mic===mic)this.onText(Array.from(e.results,x=>x[0].transcript).join(''))};
  mic.onend=()=>{if(this.mic!==mic)return;this.mic=null;this.update('ready','听写结束，请核对后提交。')};
  try{mic.lang='zh-CN';mic.processLocally=true;mic.continuous=true;mic.interimResults=true;mic.start()}catch{error()}
 }
 stop(){if(this.mic&&this.recording){this.update('processing','正在停止…');this.mic.stop()}}
 cancel(){if(!this.mic)return;const mic=this.mic;this.mic=null;mic.abort();this.update('cancelled','已取消，原稿保留。')}
};
