sessionStorage.clear();
const form=document.querySelector('form'),input=form.querySelector('input'),button=form.querySelector('button');
form.onsubmit=async e=>{
 e.preventDefault();button.disabled=true;
 try{
  const res=await fetch('/access',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({code:input.value.trim()}),redirect:'error',mode:'same-origin'});
  if(!res.ok)throw Error((await res.json()).detail);
  input.value='';location.replace('/');
 }catch(e){
  form.querySelector('[role=alert]').textContent=e.message||'连接中断，请稍后再试。';button.disabled=false;
 }
};
