/* Original vector artwork for the meeting view. No photographs, external resources,
   inferred identities or facial analysis. Expression is a rendering of the seat's
   recorded assessment. Stance, trust, decision rights and influence stay separate. */
import {esc as h, levels, power} from './ui.js';
import {seatIssue} from './presence.js';

const responseText={ready:'可接受',reserved:'保留意见',open:'待确认',outside:'未涉及'};
const trustWords = ['明显受损', '仍有疑虑', '尚待观察', '初步建立', '较为稳固'];
const weightWords = ['', '参考', '重要', '关键'];
const titles = {
  '首席财务官':'CFO','首席技术官':'CTO','首席执行官':'CEO',
  '首席信息官':'CIO','首席运营官':'COO','首席风险官':'CRO'
};
const shortTitle = title => Object.hasOwn(titles,title)?titles[title]:title;
function canonicalTitle(value){
  const text=String(value||'').normalize('NFKC').replace(/\s+/g,'').toUpperCase();
  for(const [full,abbr] of Object.entries(titles)){
    if(text===full||text===full+'('+abbr+')'||text===abbr+'('+full+')')return abbr;
  }
  return text;
}

/** Keep a role-as-name once. Actual names retain the full job title in the profile. */
export function roomIdentity(p){
  const name=String(p.name||'').trim(),title=String(p.title||'').trim();
  if(!name)return title?[title]:[];
  return title&&canonicalTitle(title)!==canonicalTitle(name)?[name,title]:[name];
}
let instance=0;
const paint = key => 'url(#'+key+')';
const path = (fill, d, attrs='') => `<path fill="${fill}" d="${d}" ${attrs}/>`;
const ink = (stroke, w, d, opacity=1) => path('none', d, `stroke="${stroke}" stroke-width="${w}" opacity="${opacity}" stroke-linecap="round" stroke-linejoin="round"`);
const ellipse = (fill,x,y,rx,ry,opacity=1) => `<ellipse fill="${fill}" cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" opacity="${opacity}"/>`;
const gradient = (id,colors,vertical=false) => `<linearGradient id="${id}" x2="${vertical?0:1}" y2="${vertical?1:0}">${colors.map((v,k)=>`<stop offset="${(100*k/(colors.length-1)).toFixed(1)}%" stop-color="${v}"/>`).join('')}</linearGradient>`;
const svg = (box,body,cls,mode='xMidYMax meet') => `<svg aria-hidden="true" focusable="false" viewBox="${box}" class="${cls}" preserveAspectRatio="${mode}" xmlns="http://www.w3.org/2000/svg">${body}</svg>`;

// Shared room in a shallow perspective, from the consultant's side of the table.
function setting(id,n){
  const skyline=Array.from({length:38},(_,i)=>{
    const x=i*16-18, y=38+(i*13+i*i*5)%31, w=13+(i*17)%14;
    return path(i%3===0?'#a8bab6':'#b3c5c0',`M${x} 96V${y}h${w}V96`)+
      path('#9cafab',`M${x} ${y}l4 2V95h-4Z`)+
      ink('#e4eee7',1,`M${x+8} ${y+5}V88M${x+11} ${y+5}V87`);
  }).join('');
  const panel = (x,mirror) => `<g transform="translate(${x} 0) scale(${mirror} 1)">
    ${path(paint(id+'wood'),'M0 0H56V126H0Z')}
    ${Array.from({length:9},(_,i)=>ink('#7b624c',1.7,`M${i*6+4} 0V126`,.23)+ink('#fff8e8',.65,`M${i*6+6} 0V126`,.52)).join('')}
    ${path('#ac9882','M55 0H62V126H55Z')}
    ${ink('#645b4f',1,'M62 0V126',.34)}
    ${ink('#fff5dc',1,'M56 0V126',.7)}</g>`;
  const leaves = `<g opacity=".8">
    ${ink('#6c715a',1.5,'M25 104Q31 67 8 28M29 85Q27 56 45 47M27 91Q18 73 1 71M26 98Q34 79 51 72')}
    ${path('#607367','M15 41Q-2 36 2 17Q16 22 15 41M36 56Q35 42 53 38Q53 52 36 56M23 64Q7 63 0 48Q16 46 23 64M25 87Q17 70 0 75Q8 86 25 87M35 87Q35 73 55 65Q48 84 35 87')}
    ${path('#82907d','M19 50Q19 32 33 27Q33 39 19 50M27 74Q35 60 49 62Q39 73 27 74M22 68Q9 56 0 60Q8 72 22 68M33 92Q46 83 53 88Q41 99 33 92M10 38Q4 36 0 36V42Q8 43 10 38')}
    ${path('#eee8da','M12 96H41L38 120H15Z')+ellipse('#ccbcaa',26.5,96,14.5,2)}</g>`;
  const body=`<defs>
    ${suits.slice(0,n).map((s,i)=>palette(id+i,s)).join('')}
    ${gradient(id+'day',['#d4e1df','#f3f4ec','#e8eddf'],true)}
    ${gradient(id+'wood',['#b9a18a','#d3beaa','#bca995'])}
    ${gradient(id+'ledge',['#d2cabd','#c1b7a5'],true)}
    ${gradient(id+'desk',['#946e53','#bd9371','#caa685','#b69272'],true)}
    ${gradient(id+'sheen',['#6f452e','#fdebcc','#fff8da','#8a593b','#f5d2ae','#724628'])}</defs>
    ${path(paint(id+'day'),'M0 0H560V120H0Z')}
    ${path('#fff','M70 0H140L88 99H0M172 0H185L133 99H120M365 0H517L452 99H310Z','opacity=".18"')}
    <g opacity=".33">${skyline}${path('#889f9c','M130 78V31H135V21H144V29H149V88M211 86V40L219 34V80M352 87V24H363V87M420 92V33L432 23V96Z')}</g>
    ${ink('#a0aaa2',2,'M40 83H530M40 86H530',.49)}
    ${[139,233,327,421].map(x=>`<g opacity=".65">${ink('#9aa39a',4,`M${x} 0V96`)}${ink('#f6f5eb',1.5,`M${x-2} 0V96`)}</g>`).join('')}
    ${path(paint(id+'ledge'),'M0 92H560V126H0Z')}
    ${ink('#a18e76',2,'M0 95H560M0 115H560',.5)}
    ${panel(0,1)}${panel(560,-1)}${leaves}
    ${path('#f7f2df','M507 91H550V93H507Z M516 85H547V88H516Z M511 79H544V81H511Z')}
    ${path('#7f8376','M510 88H548V91H510Z M516 81H544V85H516Z M514 76H544V79H514Z')}
    ${path('#97a69d','M522 72Q514 61 527 55L525 48H538L536 55Q549 63 541 72L538 76H526Z')}
    ${path('#c7d1bd','M526 51L527 55Q519 59 521 67Q521 61 531 56L530 51Z')}
    ${path(paint(id+'desk'),'M0 124Q280 92 560 124V154H0Z')}
    ${path(paint(id+'sheen'),'M0 125Q280 93 560 125V154H0Z','opacity=".12"')}
    ${ink('#6b462d',.6,'M0 138Q280 106 560 138M0 150Q280 132 560 150M0 154Q280 138 560 154M75 118L47 154M479 118L504 154',.15)}
    ${ink('#fbe9cf',.65,'M0 139Q280 107 560 139M0 151Q280 133 560 151M75 118L48 154M479 118L505 154',.4)}`;
  return svg('0 0 560 154',body,'cm-scenery','none');
}

const suits = [
  {a:'#405058',b:'#202f39',c:'#141f29',shirt:'#f4f1ea',fold:'#b1bec1',tie:'#2c6e66',accent:'#b7a38a',skin:['#e4ad89','#f7c7a2','#c58468'],hair:'#313b3c',sheen:'#687170',glasses:1},
  {a:'#f4ebda',b:'#e1d4bd',c:'#ad9e86',shirt:'#29544f',fold:'#1d3c3b',accent:'#c69d5d',skin:['#efb698','#ffe0c1','#d99779'],hair:'#302c29',sheen:'#57504a',female:true},
  {a:'#4f5d6d',b:'#2b3749',c:'#1e2635',shirt:'#d7e3ed',fold:'#94a7bd',accent:'#a3b6bf',skin:['#dfa984','#f7cfa8','#bc7d5e'],hair:'#292726',sheen:'#504945',glasses:2},
  {a:'#63807b',b:'#355954',c:'#213e3c',shirt:'#f8f4e9',fold:'#d7cabb',accent:'#c7ac72',skin:['#edb590','#ffdbb8','#cd8669'],hair:'#423433',sheen:'#6f5850',female:true},
  {a:'#756355',b:'#4d403a',c:'#2c2624',shirt:'#f1efe4',fold:'#cec6b8',tie:'#75433e',accent:'#baab91',skin:['#c68a63','#efb683','#ad7052'],hair:'#4b4d48',sheen:'#8b8b7e'},
  {a:'#596479',b:'#2d3a53',c:'#1e2331',shirt:'#fff8e6',fold:'#d0c8b5',accent:'#d3b682',skin:['#ecb798','#ffdbbb','#c58766'],hair:'#392f2b',sheen:'#5e4943',female:true,glasses:2},
  {a:'#556967',b:'#324b4a',c:'#203433',shirt:'#dbe3da',fold:'#acb8bd',tie:'#3f5260',accent:'#c2ac80',skin:['#e1ad8c','#f8cba3','#bd8768'],hair:'#282c32',sheen:'#53595b',glasses:1},
  {a:'#af8262',b:'#945e49',c:'#653f32',shirt:'#fffaf0',fold:'#c2b6a8',accent:'#dbbc88',skin:['#daa17d','#f8c7a6','#bc795c'],hair:'#43373a',sheen:'#796568',female:true}
];
const palette=(id,s)=>gradient(id+'skin',s.skin)+gradient(id+'cloth',[s.a,s.b,s.b,s.c]);
const pigments=id=>'--cm-skin:'+paint(id+'skin')+';--cm-cloth:'+paint(id+'cloth');

// Brow pitch, eyebrow lift, lip curve, tilt, eye-line height, head drop.
// The same face never changes identity as a speaker accepts, reserves or corrects.
const moods = {
  listening:  [ .25,0, .4, 0,0, 0],
  asking:     [ .9,2, .0,-3,0, 0],
  supportive: [-.1,.6,1.5, 2,.1,0],
  nodding:    [-.4,.4,2.3, 3,.3,1],
  skeptical:  [1.1,1.8,-.3,-1,.0,0],
  reserved:   [1.6,1,-1.2,-4,.1,0],
  concerned:  [2.5,0,-2.1,-5,.4,1],
  checking:   [1.6,.3,-1,-3,1.2,3],
  considering:[ .7,.4,.45,4, .9,2],
  measured:   [1.1,1,.6, 3,.2,0]
};
function expression(z,speaking){
  if(z.signal==='overreach')return 'checking';
  if(z.signal==='limited'&&z.trust<=0)return 'considering';
  if(z.trust<-1)return 'concerned';
  if(z.trust<0)return 'reserved';
  if(z.issue==='reserved'||z.support<0)return z.trust>0?'measured':'skeptical';
  if(z.signal==='grounded'&&z.issue==='ready'&&z.support>0)return z.trust>0?'nodding':'considering';
  if(z.signal==='grounded'||z.signal==='limited')return 'considering';
  if(z.support>0)return 'supportive';
  return speaking?'asking':'listening';
}


function bust(s,index){
  const {a,b,c,shirt,fold,female,accent,tie}=s;
  const collar=female?
    path(fold,'M-13 61L-7 67L0 70L9 66L13 61L13 78Q2 88-13 78Z')+
    path(shirt,'M-17 70Q0 88 17 70L15 118H-17Z')+
    ink(fold,1,'M-12 78L-4 87L-5 98M6 78L3 90L6 94',.6)+
    ink(accent,.9,'M-14 72Q-1 97 14 72',.85)+ellipse(accent,.2,84,1.6,2.2)
    :path(shirt,'M-16 62L0 71L16 62L25 115L0 123L-25 118Z')+
    (tie?
      path(tie,'M-7 75L-3 69L4 69L7 75L3 81L8 119H-7L-3 81Z')+
      path('#14252c','M-4 79L0 82L4 79L3 85L-3 88Z M1 82L6 119H1Z','opacity=".4"')+
      ink('#d1c3a1',1.05,'M-4 88L4 85M-5 98L5 94M-6 107L6 103',.65)
      :path(s.skin[2],'M-7 68L0 70L8 68L1 87Z')+ink(fold,1,'M0 86V116')+ellipse(fold,1,94,1.35,1.35))+
    path(fold,'M-13 58L0 71L-12 86L-18 70Z M13 58L0 71L12 85L18 70Z')+
    path('#fffdf7','M-13 58L0 71L-11 81L-17 67Z M13 58L0 71L11 81L17 67Z');
  const lapel=female?'M-15 64L-27 71L-28 83L-23 82L-28 87L-4 121Z':'M-16 63L-26 69L-31 81L-25 81L-30 85L-4 122Z';
  const lapelShadow=female?'M-27 82L-22 81L-27 87L-3 121L-22 86L-19 80Z':'M-31 81H-23L-29 85L-4 122L-24 85L-21 79Z';
  return `<g class="cm-silhouette">
    ${path('#40514d','M-50 119L-48 68Q-47 59-37 59H36Q46 59 47 69L50 119Z')}
    ${path('#263b39','M-46 119L-44 70Q-44 63-34 63H34Q43 63 43 73L46 119Z')}
    ${ink('#70807a',.8,'M-45 115L-43 70Q-43 65-37 65H37Q42 65 42 73L45 115',.63)}
    ${path(s.skin[2],'M-12 49H12L13 67L18 73Q0 87-18 73L-12 63Z')}
    ${path(s.skin[0],'M-11 56L11 55L12 64L-1 71L-11 65Z')}
    ${path('#8b4a3d','M-11 54L12 55L11 64L1 70L-10 61Z','opacity=".43"')}
    ${path('var(--cm-cloth)','M-17 64Q-25 67-43 73Q-51 76-54 86L-63 119L-45 122H45L62 119L54 85Q52 77 45 74L15 64Z')}
    ${path(c,'M-48 77Q-39 99-37 116L-30 98L-34 119H-58L-54 104L-49 109Z M46 76Q40 90 40 100L35 116L29 101L34 121H57L47 110Z','opacity=".7"')}
    ${path('#fff','M-18 67L-42 76L-47 82L-38 80L-26 77Z M33 75L48 81L50 93L46 87L41 80Z','opacity=".1"')}
    ${collar}
    ${[-1,1].map(dir=>`<g transform="scale(${dir} 1)">${path(dir===1?a:b,lapel)}${path(c,lapelShadow,'opacity=".74"')}
      ${ink('#f4ead4',.8,'M-17 67L-5 112M-26 86L-5 117',female?.53:.26)}
      ${ink(c,1,'M-41 101L-42 87L-46 81M-42 103L-49 98',.6)}</g>`).join('')}
    ${female?
      path(accent,'M29 88Q24 84 27 81Q30 83 29 88Q33 79 36 85L30 89Q37 90 33 93L29 89Q24 94 24 90Z')+ellipse('#faf7db',29,88,1.45,1.45)
      :ink(c,2,'M25 96L36 94',.7)+ink(a,1,'M25 97L36 95',.9)+(index===0?path('#e9e6d9','M26 94L29 91L31 92L33 90L36 93Z'):'')
    }
  </g>`;
}
function coiffure(s,index){
  const {hair,sheen,female}=s;
  const gray= index===0||index===4;
  if(female){
    const bun=index===3||index===7;
    const back=(bun?ellipse(hair,12,17,14,11)+ellipse(sheen,13,10,8,2,.48):'')+
      path(hair,bun?'M-25 45Q-32 17-11 12Q22 2 27 32Q29 43 20 53L15 60L-14 60Z':
        'M-22 66L-28 70Q-35 54-30 39Q-33 9-9 10Q-4 7 4 9Q27 10 29 30Q35 44 31 67L23 64L26 70Q15 68 11 65H-11L-23 71Z');
    const front=path(hair,bun?
      'M-24 44Q-30 29-22 19Q-7 4 10 12Q33 15 25 43Q14 35 3 19Q-4 30-17 32L-21 44Z':
      'M-26 53Q-32 26-19 16Q-7 5 10 12Q34 19 24 50Q22 29 10 24L6 20Q2 29-7 34L-3 29Q-10 34-18 34Q-22 43-20 55L-26 64Z')+
      path(sheen,'M-23 32Q-17 12 3 15Q-8 16-17 29L-9 23Q-16 32-23 32Z M8 15Q23 18 23 34L17 22Z','opacity=".73"')+
      ink(sheen,1.4,'M-22 29Q-14 15-4 15M-26 27Q-20 12-7 13M14 16Q21 18 24 26',.85);
    return {back,front};
  }
  const front=path(hair,gray?
    'M-24 45L-28 27Q-29 20-22 16L-25 13L-17 14Q-7 4 8 9L21 9L17 13Q30 17 26 33L23 43L20 29L17 25Q9 27 1 24L3 27Q-11 26-17 22Q-23 30-21 43Z':
    'M-24 43L-27 27L-24 20L-26 17L-21 17L-17 12L-16 9L-10 11L-4 8L10 12L14 10L19 15Q29 17 25 38L22 45L20 31L15 24L4 26L-1 24L-9 26L-17 24L-21 31L-22 43Z')+
    path(sheen,gray?'M-25 36Q-30 22-17 18L-25 28L-21 26L-23 40Z M25 39L23 27Q28 23 17 15Q29 19 25 39 M-20 17Q-8 4 10 11L4 14L16 11Q1 20-9 15L-6 17Z':
      'M-21 19Q-17 10-2 12L-8 16L-3 15L-11 19Z M10 19L15 16L22 24L15 20L14 22Z')+
    ink(sheen,1,'M-15 17Q-11 20 2 20M-16 18Q-5 24 10 22M-24 24L-26 30M25 31L23 26',.72);
  return {back:'',front};
}
function eyewear(s,index){
  if(!s.glasses)return '';
  const round=s.glasses===2;
  return [-1,1].map(dir=>`<g transform="scale(${dir} 1)">
    ${path('#edf8ef',round?'M2 39C1 51 18 52 20 40Q13 36 2 39Z':'M2 38Q12 36 20 38L19 45Q13 50 4 45Z','opacity=".12"')}
    ${ink(index===0?'#453e34':'#363839',1.35,round?'M2 39C1 51 18 52 20 40Q13 36 2 39L0 40M20 40L24 38':'M2 38Q12 36 20 38L19 45Q13 50 4 45L2 38L0 39M20 39L24 37')}
    ${ink('#fff',1,'M15 40L11 44',.46)}
    </g>`).join('');
}
function face(s,index,mood,active,gaze){
  const [pitch,lift,lip,tilt,down,drop]=moods[mood];
  const {skin,female}=s;
  const {back,front}=coiffure(s,index);
  const eye='#3e2a24',shade='#ad6150';
  const width=[1,.94,1.02,.96,1.03,.98,.97,1.0][index];
  const angle=active?tilt*.64:tilt+gaze*1.8;
  const open=active||mood==='asking';
  const skull=female?'M-23 33Q-24 11 0 12Q24 10 23 34L21 48Q18 57 6 64Q0 67-6 64Q-19 56-21 48Z':
    'M-23 33Q-23 10 0 12Q23 10 23 33L21 49L19 55Q8 66 4 66H-5Q-14 62-20 54L-22 45Z';
  const lips=female?'#a3473d':'#803f36';
  return `<g transform="translate(${gaze*1.7} ${drop}) rotate(${angle} 0 62) scale(${width} 1)">
    <g class="cm-head">${back}
    ${[-1,1].map(dir=>`<g transform="scale(${dir} 1)">
      ${path(skin[0],'M19 39Q30 32 26 45Q24 51 19 49Z')}
      ${ink(skin[2],1.45,'M23 41Q26 37 24 45L22 46')}
      ${female?ellipse('#f9efd3',22,49,2,2)+ellipse('#c79a56',22,50,1.5,.9):''}
    </g>`).join('')}
    ${path('var(--cm-skin)',skull)}
    ${path(shade,'M17 24L21 30L19 39L21 45L13 49L10 57L3 65Q21 57 21 45L23 30L18 24Z','opacity=".24"')}
    ${path('#fff2d0','M-19 29Q-12 22 1 27L11 33L-7 31L-17 38Z','opacity=".27"')}
    <g transform="translate(${gaze*1.65} 0)">
      ${[-1,1].map(dir=>{
        const high=dir===1?lift:0;
        const browY=34-high;
        const start=4,end=16;
        const pupil=10+dir*gaze*1.15;
        return `<g transform="scale(${dir} 1)">
          ${ellipse('#ca6652',14,47,6,3,female?.22:.11)}
          ${path('#b47059',`M3 ${browY+pitch+2}L14 ${browY-1}L19 37L14 38L5 41Z`,'opacity=".25"')}
          ${ink(s.hair,female?1.85:2.26,`M3.5 ${browY+pitch}Q10 ${browY-2.4-pitch} 17 ${browY-.2}`)}
          ${ink(eye,.8,`M15 ${browY-1}L19 ${browY+1}`)}
          <g class="cm-eyes">
          ${path('#fff4e7',`M${start} 41Q10 36.3 ${end} 40Q12 45 4 41Z`)}
          ${ellipse(eye,pupil,40.55+down*.63,2.12,2.2)}
          ${ellipse('#fff4df',pupil-.7,39.8+down*.63,.63,.63,.92)}
          ${ink(eye,female?1.28:1.07,`M4 41Q9 36.8 16 40${female?'L17.6 39.3':''}`)}
          ${ink('#9c5945',.75,'M6 42Q10 44 14 42',.61)}</g>
          ${index%2===0?ink('#9a5340',.7,'M10 45Q13 46 17 43M9 50Q13 53 14 57',.48):''}
        </g>`;
      }).join('')}
      ${path('#bb6e54',`M1 39L${gaze*2+3} 47L5 49L2 51L-3 50L0 47Z`,'opacity=".45"')}
      ${ink('#a35b42',1.05,`M-2 43L${-3+gaze*1.5} 48M-4 49Q-2 48 -1 50L2 50L4 49`,.88)}
      ${path('#fff4d1','M-1 42L1 47H-2Z','opacity=".54"')}
      ${eyewear(s,index)}
      <g class="cm-mouth">
      ${path(lips,`M-8 ${56-lip}Q-3 54 0 55Q3 54 8 ${56-lip}Q1 ${59+lip*.65} -8 ${56-lip}Z`,'opacity=".67"')}
      ${open?path('#753a32',`M-7 ${56-lip}Q0 55 7 ${56-lip}Q0 ${62+lip} -7 ${56-lip}Z`)+ink('#fff6e9',1.1,`M-4 ${56-lip*.4}Q0 56.6 4 ${56-lip*.4}`,.9):''}
      ${ink(lips,1.25,`M-8 ${56-lip}Q0 ${56+lip*.45} 8 ${56-lip}`)}
      ${ink('#9c5b4c',1,'M-3.5 60L2 60',.52)}
      </g>
    </g>${front}
    </g>
  </g>`;
}


function notebook(i){
  const notebookColor=['#315752','#794639','#455260','#326260'][i%4];
  const rotate=(i%2?5:-4);
  return `<g transform="rotate(${rotate} 0 124)">
    ${path('#4c301e','M-33 139L-21 119H27L34 141H-33Z','opacity=".27"')}
    ${path(notebookColor,'M-33 140L-24 118H25L33 140Z')}
    ${path('#ded6c6','M-31 139L-23 117H24L31 139Z')}
    ${path('#faf8ee','M-31 137L-23 117H24L31 137Z')}
    ${ink('#b8bcaf',.7,'M-18 123H5M-19 126H14M-20 129H9M-21 132H2')}
    ${ink('#506661',1.2,'M-17 120H-9M-8 120H-4')}
    ${ink('#c4ac8a',.9,'M19 117L24 137')}
    ${path(notebookColor,'M23 136L25 141L27 139L29 141L26 136Z')}
  </g>`;
}
function tea(i){
  if(i%2===1){
    return `<g transform="translate(-50 116)">
    ${ellipse('#573e31',2,18,16,3,.28)}
    ${ink('#b0a897',2.25,'M6 4Q16 1 12 10Q12 14 5 13')}
    ${ellipse('#ddd4c6',0,16,14,2.5)}
    ${path('#fffdf6','M-9 0H9L7 13Q6 17 0 17Q-7 17-7 13Z')}
    ${path('#e2dad0','M8 0H9L7 13Q6 17 1 17L2 0Z')}
    ${ellipse('#c8bfae',0,0,9,2)}
    ${ellipse('#8b5f40',0,.35,7.2,1.15)}
    </g>`;
  }
  return `<g transform="translate(-51 111)">
    ${ellipse('#5d473c',1,21,13,3,.32)}
    ${ellipse('#3f514b',0,20,11,2.9)}
    ${path('#ebb','M-7 0H7V19H-6Z','opacity=".12"')}
    ${path('#d0e2df','M-7 7H7V19H-6Z','opacity=".58"')}
    ${ink('#f6ffff',1.2,'M-7 0L-6 19Q0 23 6 19L7 0',.87)}
    ${ellipse('#e6f2ef',0,7,6.5,1.7,.58)}
    ${ink('#fff',1,'M-4 3V15M5 0V8',.82)}
    <ellipse cy="0" rx="7" ry="1.9" stroke="#fff" opacity=".82" stroke-width="1.2" fill="none"/>
    </g>`;
}
function microphone(active){
  return `<g transform="translate(52 134)">
    ${ellipse('#58341f',-.25,.7,14.5,2.7,.35)}
    ${path('#1d2b2d','M-14 0L-10-5H8L12 0L11 2H-14Z')}
    ${path('#43514d','M-14 0L-10-5H8L12 0Z')}
    ${ink('#232b2c',2.1,'M-1-4Q-1-23-15-33L-22-37')}
    ${ink('#202a2c',5,'M-17-34L-24-38')}
    ${ink('#758080',.7,'M-20-37L-24-39')}
    ${ink(active?'#e5ac60':'#8b9994',1.15,'M-20-35L-18-37.5')}
    ${ink(active?'#f1cd90':'#73857f',1.4,'M-7-1L-3-1')}
  </g>`;
}
function sleeves(s,active,write,mood){
  const [skin,light,dark]=s.skin;
  const hand='var(--cm-skin)',jacket='var(--cm-cloth)';
  const cuff=s.female?s.fold:'#f7f5ee';
  const rest=`<g>
    ${path(hand,'M23 114Q17 111 13 112L1 118Q-2 121 3 121L10 119L5 123Q3 126 7 126L13 125L21 124L28 120Z')}
    ${ink(dark,1,'M7 126L14 121M13 125L18 121M19 124L22 121M11 119L15 117')}
    ${path(cuff,'M23 112L31 110L34 124L26 125Z')}
    ${path(jacket,'M44 82Q49 77 54 86L62 112Q64 121 54 123L31 127L27 110L40 106Z')}
    ${path(s.a,'M29 111L47 103L52 97L47 105L30 115Z')}
    ${path(s.c,'M44 93L44 105L39 107ZM30 120L57 117L62 111Q62 121 54 123L31 127Z','opacity=".7"')}
    ${ellipse(s.accent,36,122,1.25,1.25)}${ellipse(s.accent,40,121,1.25,1.25)}
  </g>`;
  const pen=`<g class="cm-note">
    ${path(hand,'M-29 115L-16 109Q-10 107-6 111L-2 115Q0 117-2 118L-1 120Q-2 123-4 122Q-5 125-8 124L-16 125L-27 123Z')}
    ${ink(dark,1,'M-12 112L-6 113L-3 117M-11 116L-5 119L-4 121M-10 120L-6 122')}
    ${ink('#202c30',2.3,'M-18 99L-5 123')}
    ${ink('#caac74',1.7,'M-16 103L-14 107')}
    ${path('#362f26','M-7 122L-3 126L-4 121Z')}
    ${path(light,'M-19 115L-12 112L-6 114Q-3 118-6 118L-12 116L-16 118Z')}
    ${ink(dark,.95,'M-16 118L-12 116L-6 118Q-3 117-6 115')}
    ${path(cuff,'M-27 111L-22 113L-22 125L-30 125Z')}
    ${path(s.b,'M-48 79Q-53 80-56 90L-62 112Q-63 122-56 123L-27 126L-26 110L-41 106Z')}
    ${path(s.a,'M-56 94Q-55 85-48 80L-43 104L-53 100L-59 108Z')}
    ${path(s.c,'M-53 104L-42 106L-47 93L-41 101L-38 107L-28 109L-38 113L-43 109Z M-62 114Q-62 121-56 123L-27 126L-27 120L-52 118Z','opacity=".65"')}
    ${ellipse(s.accent,-33,122,1.25,1.25)}${ellipse(s.accent,-37,121,1.25,1.25)}
    </g>`;
  const palm=`
    ${path(hand,'M-49 100L-44 85L-45 78L-43 71Q-40 67-39 73L-39 77L-30 67Q-27 63-26 66Q-25 68-28 71L-21 67Q-17 65-18 69L-25 76L-18 73Q-14 73-17 76L-26 83L-21 82Q-18 82-20 85L-34 92L-37 102Z')}
    ${path(skin,'M-43 78L-42 84L-36 89L-26 83L-34 92L-38 102L-45 100Z')}
    ${ink(dark,.9,'M-38 78L-36 82L-33 82M-28 71L-33 76M-25 76L-30 80M-26 83L-29 84M-40 77L-39 80')}`;
  const stylus=`
    ${path(hand,'M-45 94L-44 84L-39 76L-29 73Q-24 73-25 77L-34 80L-29 81L-26 84L-29 88L-36 93L-38 97Z')}
    ${ink('#2e3838',2.4,'M-36 66L-25 93')}
    ${ink('#cfa263',1.3,'M-36 68L-34 73M-27 88L-25 93')}
    ${path(light,'M-39 79L-32 77L-24 74Q-20 74-22 78L-27 81Q-22 80-24 84L-27 87Q-27 91-34 90L-38 87Z')}
    ${ink(dark,.95,'M-39 80L-33 78L-25 75M-35 83L-27 81M-33 86L-26 84M-31 89L-27 87')}
    ${path(skin,'M-41 83L-37 87L-30 90L-36 94L-40 97L-45 96Z')}`;
  const raised=`<g>
    ${path(s.b,'M-49 79Q-56 83-58 104L-60 114Q-60 123-51 124L-40 123L-37 97Z')}
    <g class="cm-gesture">
    ${['skeptical','reserved','measured'].includes(mood)?stylus:palm}
    ${path(cuff,'M-48 90L-33 96L-36 104L-53 100Z')}
    ${path(jacket,'M-52 94L-33 100L-40 121Q-48 129-58 121Q-63 116-52 94Z')}
    ${path(s.a,'M-52 95L-46 98L-55 118L-58 117Z')}
    ${ink(s.c,1.5,'M-35 102L-42 119M-52 118L-43 115',.67)}
    ${ellipse(s.accent,-38,104,1.25,1.25)}${ellipse(s.accent,-39,108,1.25,1.25)}
    </g></g>`;
  const gesture=active&&!['checking','concerned','considering'].includes(mood);
  return rest+(gesture?raised:write||active?pen:`<g transform="translate(-3 4) scale(-.99 .965)">${rest}</g>`);
}

function figure(i,z,mood,live,focus,n){
  const index=i%suits.length,s=suits[index];
  const props=ellipse('#513522',0,121,65,7,.2)+notebook(index);
  const note=z.signal==='grounded'||z.signal==='overreach'||z.signal==='limited'||index%2===1;
  const gaze=live||focus<0?0:Math.sign(focus-i);
  const dir=index%2===1?-1:1;
  // Match the curve of the shared table. Seats at either end sit nearer the viewer.
  const side=n<2?0:2*i/(n-1)-1, edge=side*side;
  return svg('-75 0 150 154',
    `<g transform="translate(0 ${3-2*edge}) scale(${.91+.12*edge})">
       <g transform="translate(0 104) skewX(${side*2.2}) translate(0 -104)">`+
       bust(s,index)+face(s,index,mood,live,gaze)+'</g>'+props+
    `<g transform="scale(${dir} 1)">${sleeves(s,live,note,mood)}${tea(index)}${microphone(live)}</g></g>`,
    'cm-portrait portrait');
}

/** Detail view uses the same drawing, independent of whether this seat is speaking. */
export function roomPortrait(i,z={}){
  const index=Number.isInteger(i)&&i>=0?i%suits.length:0,s=suits[index];
  const id='cm'+(++instance)+'-', mood=expression(z,false);
  const drawing=`<defs>${palette(id,s)}</defs>`+bust(s,index)+face(s,index,mood,false,0);
  return `<span class="face cm-identity" style="${pigments(id)}" data-expression="${mood}" aria-hidden="true">${svg('-42 0 84 84',drawing,'portrait')}</span>`;
}

function delta(before,after){
  return Number.isInteger(before)&&Number.isInteger(after)&&before!==after?(before<after?'↗':'↘'):'';
}
function seat(id,p,i,z,prior,focus,board,topic,animate,previous){
  const last=previous?.positions.find(s=>s.id===p.id),opinion=last?.issue;
  const reaction=seatIssue(previous,last)||responseText[opinion];
  const response=reaction?'上轮「'+previous.title+'」'+reaction:'';
  const live=i===focus,mood=expression(z,live);
  const rights=p.powers?.[topic],weight=p.influence?.[topic]||1,chair=board.highest===p.id;
  const identity=roomIdentity(p);
  const title=identity.map((v,k)=>k?shortTitle(v):v);
  const position=levels[z.support+2]||'尚未表态';
  const trust=trustWords[z.trust+2]||'未记录';
  const powerLabel=power[rights]||'待确认';
  const influence=weightWords[weight]||'参考';
  const speak=live?'发言中':'';
  const supportMove=delta(prior?.support,z.support),trustMove=delta(prior?.trust,z.trust);
  const shift=trustMove||supportMove;
  const engaged=animate&&shift?(shift==='↗'?' cm-nod':' cm-reflect'):'';
  const label=[...new Set([...identity,speak,chair?'最高决策席':'','本议题'+powerLabel,
    '影响力'+influence,response,'项目立场'+position,'信任'+trust,z.cue,z.reason,z.trustReason])].filter(Boolean).join(' · ');
  const tip=[...identity,chair?'最高决策席':'','本议题'+powerLabel,'影响力'+influence,response,'查看判断依据'].filter(Boolean).join(' · ');
  const signal=live?'<span class="cm-wave" aria-hidden="true"><i></i><i></i><i></i></span>':'';
  const authority=chair?'<svg aria-hidden="true" class="cm-mark" viewBox="0 0 14 14"><path d="M2 2h10v10H2zM5 5h4v4H5z" fill="none" stroke="currentColor" stroke-width="1.25"/></svg>':'';
  const weightMark=`<span class="cm-weight" aria-hidden="true">${[1,2,3].map(n=>`<i class="${n<=weight?'set':''}"></i>`).join('')}</span>`;
  const record=(key,text,motion,score)=>`<span class="cm-score ${key==='信任'?'seat-trust':'seat-support'}" data-polarity="${score<0?'minus':score>0?'plus':'none'}">
    <span class="cm-dim">${key}</span><span class="cm-value">${motion?'<span class="cm-delta">'+motion+'</span>':''}${h(text)}</span></span>`;
  return `<button type="button" data-act="person:${h(p.id)}" data-id="${h(p.id)}"
    data-support="${h(z.support)}" data-trust="${h(z.trust)}" data-expression="${mood}"
    data-issue="${h(opinion||"unassessed")}" data-power="${h(rights)}" data-influence="${h(weight)}" data-chair="${chair}"
    style="--cm-blink:${6.1+(i*2.89)%5.1}s;--cm-lag:${1.2+(i*1.94)%4.9}s"
    class="seat cm-chair${live?' talking':''}${engaged}" title="${h(tip)}" aria-label="${h(label)}"${live?' aria-current="true"':''}>
    <span class="cm-body" aria-hidden="true" style="${pigments(id+i)}">${figure(i,z,mood,live,focus,board.people.length)}</span>
    <span class="cm-name">${signal}<span class="cm-person">${h(title[0])}</span>${title[1]?`<span class="cm-role">${h(title[1])}</span>`:''}</span>
    <span class="cm-data">
      <span class="cm-terms"><span class="cm-power">${authority}${h(powerLabel)}</span>
      <span class="cm-impact" title="本议题影响力 · ${influence}">${weightMark}${influence}</span></span>
      ${record('项目',position,supportMove,z.support)}
      ${record('信任',trust,trustMove,z.trust)}
      ${reaction?`<span class="cm-score last-issue" data-opinion="${h(opinion)}"><span class="cm-dim">上轮</span><span class="cm-value">${h(reaction)}</span></span>`:''}
    </span>
  </button>`;
}

/** Pure view for the latest submitted turn. The parent owns navigation and actions. */
export function room({board,positions,past=[],ask,animate=false,previous=null}){
  const n=board.people.length;
  const key='cm'+(++instance)+'-';
  const speaker=board.people.findIndex(p=>p.id===ask.speaker);
  return `<div class="seats cm-room" role="group" aria-label="会议席位 · 立场与信任均为模拟" data-count="${n}">
    <div class="cm-table${previous?.positions.some(z=>responseText[z.issue])?' with-reply':''}" style="--cm-n:${n}">
      ${setting(key,n)}
      ${board.people.map((p,i)=>seat(key,p,i,positions.find(z=>z.id===p.id)||p,
        past?.find(z=>z.id===p.id),speaker,board,ask.topic,animate,previous)).join('')}
    </div></div>`;
}
