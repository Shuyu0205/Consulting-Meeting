/* CONTRA · 中国好客户
 * Original meeting-room illustration. Expressions use discrete meeting states,
 * never facial recognition, timers or changes to a draft. No external assets.
 * Source identity stays attached to the seat when the chair moves to centre.
 */
import {esc as h, levels} from './ui.js';

const topics = {scope:'范围与推进',system:'既有能力',staffing:'资源排期',value:'经营成效',mandate:'权责与取舍'};
const rights = {approve:'审批权',consent:'会签权',advise:'建议权',inform:'知情权'};
const strength = ['','参考','重要','关键'];
const trust = ['明显受损','仍有疑虑','尚待观察','初步建立','较为稳固'];
const stance = {open:'待讨论',ready:'接受建议',reserved:'持保留意见',outside:'未表态'};
let sequence=0;

const svg = (name,box,body,mode='none') => `<svg aria-hidden="true" focusable="false" class="t14-${name}" viewBox="${box}" preserveAspectRatio="${mode}" xmlns="http://www.w3.org/2000/svg">${body}</svg>`;
const repeat = (n,draw) => Array.from({length:n},(_,i)=>draw(i)).join('');
const p = (fill,d,o=1) => `<path d="${d}" fill="${fill}" opacity="${o}"/>`;
const s = (stroke,width,d,opacity=1) => `<path d="${d}" fill="none" stroke="${stroke}" stroke-width="${width}" stroke-linecap="round" stroke-linejoin="round" opacity="${opacity}"/>`;
const e = (fill,cx,cy,rx,ry,opacity=1) => `<ellipse fill="${fill}" cx="${cx}" cy="${cy}" rx="${rx}" ry="${ry}" opacity="${opacity}"/>`;
const g = (tf,body,opacity=1) => `<g transform="${tf}" opacity="${opacity}">${body}</g>`;
const ref = id=>'url(#'+id+')';
const stops = colors=>colors.map((v,i)=>`<stop offset="${i/(colors.length-1)}" stop-color="${v}"/>`).join('');
const grad=(key,colors,x=1,y=0)=>`<linearGradient id="${key}" x2="${x}" y2="${y}">${stops(colors)}</linearGradient>`;
const soft=(key,colors)=>`<radialGradient id="${key}" cx=".36" cy=".42" r=".7">${stops(colors)}</radialGradient>`;
const mirror=draw=>[-1,1].map(v=>g('scale('+v+' 1)',draw(v))).join('');

function city(){
  return repeat(53,(i)=>{
    const w=15+i*7%15,x=i*18+40,y=151-(i*17+i*i*5+36)%54;
    return g('translate('+x+' '+y+')',p('#99adaf',`M0 52V0H${w}V68Z`)+
      p('#779195',`M${w} 0l-5 -4v69h5Z`)+
      s('#d8dfdb',1.8,`M4 3V46M8 3V58M12 5V61`,.72));
  }) + [175,246,597,783,856].map((x,i)=>g('translate('+x+' '+(61+i%3*11)+')',
      p('#8da6a8','M0 98V8L23 0V99Z')+p('#68868a','M22 0L29 8V99H22Z')+
      s('#e0e6df',1.2,'M2 8V96M7 9V96M12 6V96M17 4V96',.65))).join('');
}

function setting(uid){
  const defs = grad(uid+'window',['#c2d6de','#e2ebed','#fff7e2','#f6e8d4'],0,1)+
    grad(uid+'stone',['#b1a58e','#ddd4c2','#ded7c8','#cbc3b4','#b4a693'])+
    grad(uid+'bronze',['#97795a','#f7e6bf','#dcb887','#faf2d9','#906f4a'])+
    grad(uid+'ledge',['#ad9980','#927d6a','#b29b82'],0,1)+
    grad(uid+'table',['#567975','#45756e','#285a55','#194742','#103333'],0,1)+
    grad(uid+'reflection',['#193c3c','#729586','#2c5851','#91ada0','#4b766d','#1a4646','#103030'])+
    grad(uid+'wood',['#40372d','#735844','#553e2f','#604834'])+
    grad(uid+'trim',['#493528','#926d4c','#bda077','#60432e']);
  const id=k=>ref(uid+k);
  const panel = mirror(()=>[
    p(id('wood'),'M410 0H510V189H410Z'),
    repeat(11,(i)=>g(`translate(${414+i*8} 0)`,s('#271f1a',3.6,'M0 0V196',.45)+s('#ffe5b2',1,'M2.5 0V196',.45))),
    p('#291f13','M396 0H410V191H396Z',.5),
    p(id('bronze'),'M398 0H402V192H398Z'),
    p(id('stone'),'M183 0H213V170H183Z'),
    p('#897c68','M212 0H219V169H212Z'),
    p('#fff4d9','M181 0H184V164H181Z'),
    p('#81735f','M177 0H180V169H177Z'),
    p('#a09c8e','M87 0H93V159H87Z'),
    p('#fdf8e9','M86 0H88V160H86Z'),
    p('#383e36','M93 0H96V160H93Z',.65),
    p('#86765f','M364 0H368V156H364Z'),
    p('#fffaed','M362 0H364V160H362Z'),
    p('#e4ddca','M118 155H396V163H118Z'),
    p('#a69780','M120 162H397V166H120Z')].join(''));
  const leaves = g('translate(36 195)',s('#293d30',2,'M-5 6Q9 -50-16 -104M-1 -28Q3 -62 46 -92M-4 -17Q-12 -58 -43 -64M-3 -4Q12 -35 58 -44')+
    p('#234c46','M-14 -96Q-41 -122-22 -148Q-1 -131 -14 -96M-1 -45Q-16 -83 17 -103Q25 -64 -1 -45M8 -51Q30 -94 61 -90Q46 -63 8 -51M6 -12Q29 -59 69 -58Q66 -30 6 -12M-16 -33Q-56 -65 -55 -87Q-26 -84 -16 -33Z')+
    p('#71836d','M-1 -48Q9 -75 17 -103Q25 -64 -1 -48M-14 -96L-22 -148Q-1 -131 -14 -96M8 -51Q28 -67 61 -90Q46 -63 8 -51M11 -18L69 -58Q61 -33 11 -18Z')+
    p('#465f50','M-3 -55Q-42 -78 -44 -111Q-11 -99 -3 -55M-5 -17Q-8 -51 -37 -59Q-34 -28 -5 -17M0 -15Q12 -47 41 -59Q25 -29 0 -15M31 -77Q38 -103 79 -118Q73 -88 31 -77Z')+
    p('#c0b59f','M-21 -6H20L14 56H-15Z')+e('#6d6455',0,-6,20,3));
  const stage=
    p(id('window'),'M0 0H1000V266H0Z')+g('',city(),.4)+
    p('#fff','M130 0H281L136 160H0ZM304 0H324L181 160H163ZM611 0H873L736 160H465Z',.23)+
    s('#85908a',1.8,'M82 139H918M82 143H918',.75)+
    p(id('ledge'),'M0 156H1000V212H0Z')+
    p('#d4c7b0','M84 161H916V188H84Z')+
    g('translate(500 0)',panel)+
    p('#f7eddc','M715 0H982L851 136H589Z',.08)+
    p('#332c23','M832 0H1000V58L981 78H832Z',.05)+
    // A single pendant and slatted wall frame the foreground on the right.
    s('#292f2e',1.6,'M947 0V65')+p(id('trim'),'M941 43H953V63L970 80H924L941 63Z')+
    e('#e2bb79',947,80,23,3.5)+e('#fff4d2',947,80,21,2.6)+
    p('#fbd598','M925 80H970L1028 217H861Z',.12)+leaves+
    p('#f6dfb8','M77 0H125L16 154H-25Z',.04)+
    s('#d4bd96',1.5,'M928 12V45M931 0V22M981 63V99',.28);
  // The rear arc, two inlaid seams and the front edge converge to the
  // same vanishing line. No scene text is painted into the illustration.
  const desk=p('#7b6047','M0 187Q500 83 1000 187V280H0Z')+
    p(id('bronze'),'M0 191Q500 87 1000 191V280H0Z')+
    p(id('table'),'M0 195Q500 91 1000 195V280H0Z')+
    p(id('reflection'),'M0 195Q500 91 1000 195V276H0Z',.19)+
    p('#ddf8e9','M212 161L280 153L127 260H0ZM559 144L589 144L635 257H585ZM675 149L729 151L835 255H758Z',.065)+
    s('#acc1ac',1,'M0 208Q500 104 1000 208',.5)+
    s('#c3a875',1.4,'M0 259Q500 155 1000 259',.58)+
    s('#133d39',2,'M0 262Q500 158 1000 262',.67)+
    s('#b4c8a2',1.2,'M268 266L366 147M732 266L634 147',.46)+
    s('#1e403d',2,'M270 266L368 147M734 266L636 147',.67)+
    s('#c7c59d',.8,'M4 222Q500 117 996 222',.23)+
    s('#fef4dc',1,'M352 164L316 208M650 168L686 209',.29)+
    p(id('trim'),'M0 273Q500 175 1000 273V282H0Z',.58)+
    p('#103333','M0 278Q500 180 1000 278V284H0Z')+
    s('#ecd3a1',1.3,'M-2 273Q500 175 1002 273',.78);
  return svg('panorama','0 0 1000 258',`<defs>${defs}</defs>${stage}${desk}`);
}

const people=[
  {fabric:['#465261','#223346','#122231'],linen:'#fffef8',shade:'#bec9cc',ink:'#101d29',accent:'#b89863',
   hair:'#313433',salt:'#83827a',glint:'#bbb7ac',skin:['#ffdfbd','#ebbb97','#c48265'],shadow:'#995a42',lip:'#934b40'},
  {fabric:['#f8f1e3','#dcd1bc','#bca88e'],linen:'#284e51',shade:'#0e383c',ink:'#9b876e',accent:'#b4864d',
   hair:'#352926',salt:'#6e4f40',glint:'#967a60',skin:['#ffe3c7','#f2bc98','#cc8a6e'],shadow:'#a95b41',lip:'#a03f3e'},
  {fabric:['#56697a','#304456','#243344'],linen:'#d8e7f5',shade:'#94afbc',ink:'#192535',accent:'#b7c4bb',
   hair:'#232730',salt:'#4c5158',glint:'#82847e',skin:['#ffddba','#e6b38e','#c47f5f'],shadow:'#935032',lip:'#8a4a3a'}
];
// Alternate faces and tailoring are independent of the role or its stance.
for(const [base,fabric,hair,salt,frames,style] of [
 [1,['#527974','#235752','#0e3337'],'#251f23','#70584b',0,3],
 [0,['#8b8a87','#595b61','#3c4047'],'#434143','#9c9b93',1,4],
 [1,['#b18f83','#874e46','#552b30'],'#3a2a28','#866651',1,5],
 [2,['#56585c','#303438','#181e24'],'#555456','#b1aeaa',1,6],
 [1,['#6d829c','#445571','#23314a'],'#2b2528','#765e59',2,7]
]) people.push({...people[base],fabric,hair,salt,frames,style,base,linen:'#f3f1eb',shade:'#b6c5c5',ink:fabric[2]});
function palettes(u,c){
  return grad(u+'fabric',c.fabric,1,.34)+grad(u+'satin',[c.fabric[0],c.fabric[1],c.ink],.85,.35)+
    soft(u+'skin',c.skin)+grad(u+'shirt',[c.linen,c.linen,c.shade],1,.4)+
    grad(u+'hair',[c.salt,c.hair,c.hair],.55,.78)+grad(u+'silver',['#bfaa78','#f9eedd','#b4935e']);
}

function jacket(u,c,i){
  const f=i===1, fabric=ref(u+'fabric'), silk=ref(u+'satin'), skin=ref(u+'skin');
  const chair=p('#152c2c','M-104 210L-98 109Q-98 97-78 95Q0 90 78 95Q98 97 98 109L104 210Z')+
    p('#324543','M-98 204L-93 109Q-93 99-73 99H73Q92 100 92 109L98 204Z')+
    s('#9c987e',1.25,'M-97 202L-92 112Q-92 102-77 101H78Q92 102 92 112L97 202',.65)+
    p('#203532','M-88 109Q0 104 89 109V205H-88Z');
  const neck=p(skin,'M-20 87H22L24 116L37 129L9 156H-22L-34 124L-20 113Z')+
    p(c.shadow,'M-21 88H22V111L1 132L-21 112Z',.44)+
    p('#632c1e','M-20 90H22L21 108L3 117Q-13 111-20 100Z',.34);
  const shirt=f?p(ref(u+'shirt'),'M-38 123Q0 149 34 123L28 210H-30Z')+
    s('#669288',1.5,'M-29 130Q-9 139 9 137M-7 139Q-17 166-4 186M9 142Q5 149 11 165',.5)+
    s('#d7b16b',1.3,'M-25 116Q-23 135 -7 148L-2 152Q20 138 24 117')+e('#fae6bf',-2,154,2.1,3.5):
    p(ref(u+'shirt'),'M-28 116L0 129L28 116L38 203H-31Z')+
    (i===0? p('#174e51','M-12 132L-7 126H6L12 132L6 145L13 208H-14L-6 145Z')+
      p('#082e37','M-11 132L-3 128L-6 135L6 145L-2 150L-7 146L-1 144Z M1 146L13 208H3Z',.75)+
      repeat(5,k=>s('#7e9996',1.25,`M${-7-k} ${154+k*11}l${14+k*2} -7`,.75))+
      s('#cfbd98',1.4,'M-6 139L8 132M-8 166L8 159M-10 189L11 180',.8):
      p(skin,'M-17 117L0 129L18 117L-1 157Z')+
      p(c.shade,'M-4 154L4 148L4 214L-3 202Z',.48)+
      s('#9eb7c6',1,'M-3 151L-3 208M5 149L6 202')+e('#fffef3',1,171,2,2)+e('#fffef3',1,194,2,2))+
    mirror(v=>p(c.shade,'M0 127L21 108L37 131L20 155Z')+
      p(v===-1?'#fffef6':c.linen,'M0 127L21 108L33 124L21 148Z')+
      s('#899e9f',1,'M3 130L21 148L33 127',.6));
  const shoulders=p(fabric,'M-33 117L-86 134Q-100 137-106 152L-119 195L-113 207H111L117 193L106 152Q101 138 86 134L32 117L0 145Z')+
    p(c.ink,'M75 134Q84 148 83 165L69 193L72 162L55 207H104L95 161L84 136ZM-89 138L-80 167L-77 194L-92 170L-88 199L-107 190Z',.7)+
    s(c.fabric[0],1.2,'M-88 136L-49 126M83 136L46 124',.7);
  const lapels=mirror(v=>p(c.ink,'M28 117L57 132L65 151L51 149L62 158L12 209H5L42 139Z',.7)+
    p(v===1?c.fabric[1]:silk,f?'M24 110L44 121L54 143L44 140L55 151L8 210H0L26 131Z':
      'M25 110L47 122L64 145L47 142L61 154L12 208H2L31 133Z')+
    s(v===-1?'#fdf8ea':c.fabric[0],1.2,f?'M25 113Q28 151 2 203M48 158L13 202':'M26 112Q30 133 4 204M56 155L17 198',.46)+
    s(c.ink,1.2,f?'M39 139L46 144':'M44 142L50 144',.93));
  const pin=f?
    g('translate(55 156) rotate(-25)',p(ref(u+'silver'),'M0 3Q-9 2 -7 -7Q-1 -6 0 0Q0 -10 8 -9Q7 -1 1 2Q10 -1 11 5Q7 9 1 3Z')+
      s(c.accent,1.3,'M-1 -1L-2 8')+e('#fff9de',0,2,2.2,2.2)):
    p(c.ink,'M46 174L73 171V174L46 177Z')+s(c.fabric[0],1,'M46 178L73 175',.7)+
    (i===0?p('#e7e1ce','M48 173L59 166L63 169L68 165L71 171Z'):'')+
    s(c.ink,1.6,'M39 149L48 152');
  return chair+neck+shoulders+shirt+lapels+pin;
}

function cut(u,c,i){
  const base=ref(u+'hair'), dark=c.hair, light=c.salt, fine=c.glint;
  if(c.style===3)return [
    e(dark,0,43,44,41)+e(dark,-28,78,24,20),
    p(base,'M-43 70Q-53 25 -29 13Q-9 -1 16 9Q51 12 42 66L35 49L29 34Q12 33 -12 18Q-14 33 -34 44L-37 66Z')+
    s(light,2,'M-39 41Q-26 30 -20 15M-34 19Q-7 3 15 12M-7 14Q14 29 31 26',.65)];
  if(c.style===4)return [e(dark,0,39,43,33),p(base,'M-40 65Q-58 6 4 9Q55 14 41 66L33 39Q27 22 10 25Q-13 31 -28 27L-37 64Z')+s(light,3,'M-39 58L-43 34M36 41L42 51M-20 14Q5 9 28 22',.8)];
  if(c.style===5)return [p(dark,'M-44 36Q-19 -16 26 14Q57 29 44 89L21 105H-39L-49 76Z'),
    p(base,'M-47 91Q-51 32 -34 18Q-10 -2 10 9Q57 2 45 90L35 96L34 56Q19 32 17 28Q9 43 -29 48Q-39 69 -30 96Z')+
    s(light,2,'M-35 39Q6 34 15 15M-37 33Q-17 8 7 14M26 17Q47 33 42 78',.8)];
  if(i===1)return [
    p(dark,'M-25 8C-43 11 -47 35 -49 63Q-49 77 -58 92Q-58 113 -41 121L-42 109Q-33 125 -15 116L-23 98H22L15 116Q30 122 45 105L39 119Q63 105 55 75C49 57 55 20 29 13Q14 1 -5 7Z'),
    p(base,'M-43 80Q-57 24 -30 14Q-11 -3 20 11C42 8 54 34 49 53Q46 82 55 96Q47 96 43 81L37 48L33 40Q28 23 15 21Q7 33 -15 38Q-26 41 -32 49Q-42 60 -43 80Z')+
    p(light,'M-50 65Q-47 17 -18 11Q-40 25 -41 49L-27 24L-29 32Q-42 48 -50 65M15 15Q36 24 38 40Q42 47 46 75Q42 52 40 32Q30 12 15 15Z',.6)+
    s(light,2,'M-42 57Q-35 29 -9 18M-28 35Q0 26 7 15M14 15C1 40 -28 30 -38 55M27 18Q48 26 47 63',.67)+
    s(fine,1,'M-41 36Q-29 13 -11 14M-36 45Q-26 27 -8 24M-24 33L-10 27M31 23Q42 33 43 43',.56)
  ];
  if(i===0)return [
    p(dark,'M-42 67Q-60 2 1 8Q58 6 41 66Z'),
    p(base,'M-43 64Q-50 47 -47 35Q-45 20 -36 19Q-27 -1 -2 6Q19 3 39 20L46 19L43 24Q54 29 43 67L39 64L34 43Q29 28 25 26Q5 32 -18 30L-29 29Q-36 39 -37 62Z')+
    p(dark,'M-44 45L-38 31L-31 31Q-13 33 4 31L29 27L24 22L13 25L22 21Q-16 29 -29 21L-43 36Z',.65)+
    p(light,'M-46 48L-47 31L-38 22L-30 16L-32 23L-40 31L-32 28L-36 36L-39 59L-43 66ZM44 62L38 56L37 38L32 24L43 31L46 39Z',.86)+
    p(fine,'M-32 19Q-19 1 7 6Q23 7 35 16Q13 8 -3 13L4 15Q-13 10 -32 19M-46 38L-41 30L-43 42L-43 55Z',.53)+
    s(fine,1.1,'M-39 52L-37 38M-44 54L-42 33M-42 29L-36 23M-27 15Q-6 1 13 12M-19 12Q-5 11 3 14M4 8Q23 7 31 19M39 32L42 54',.8)+
    s(light,1.5,'M-23 23Q2 11 22 19M-26 26Q12 26 22 21M-31 18Q-3 10 6 19M42 27L45 41',.87)
  ];
  return [
    p(dark,'M-40 63Q-53 3 5 8Q56 11 40 64Z'),
    p(base,'M-42 64L-45 39L-42 23L-36 22L-27 12L-28 8L-20 10L-14 6L1 8L7 5L15 9L23 8L26 13L37 16L37 19L44 24L46 38L41 66L36 62L34 40L26 31L13 28L1 33L-13 31L-24 33L-31 37L-35 48L-37 64Z')+
    p(light,'M-42 57L-44 32L-37 26L-39 43L-35 38L-38 64Z M39 60L35 41L42 28L44 49L42 58ZM-32 22Q-23 11 -2 12L-13 15L-4 17L-19 20L-14 15Z M12 14L22 12L31 21L21 17L23 23Z',.94)+
    s(fine,.9,'M-40 53L-41 34M-39 47L-39 38M-36 24L-29 16M-25 15L-14 10M39 39L40 54M42 40L43 29',.78)+
    s(light,1.7,'M2 22L-9 26M10 18L4 24M19 27L12 22M-32 29L-23 24',.74)
  ];
}

function glasses(i){
  if(i===1)return '';
  const full=i===2;
  return mirror(()=>p('#cbe1e7',full?'M4 58Q9 51 30 54Q38 56 35 65Q33 75 21 75Q4 76 4 58Z':'M4 56Q22 51 36 56L33 69Q16 73 6 68Z',.15)+
    s(full?'#172534':'#372f28',full?2.7:1.8,full?'M0 58Q2 58 5 59Q11 51 30 54L37 55L42 54M4 59Q4 74 21 74Q34 74 35 64L36 56':'M0 57L5 58L5 56Q21 52 36 56L43 54M36 56L35 61M5 56L5 61')+
    (!full?s('#765743',1.3,'M35 60L33 67Q24 72 9 69L5 63L5 58'):'')+
    s('#fff5e4',1.3,'M29 57L25 62M30 60L28 62',.56)+e('#b1afa6',36,56,.9,1));
}

// Brow pitch and lift, mouth corners, head tilt and vertical gaze.
// Speaking changes the mouth, never the judgement or approval status.
const moods={
  measured:[.4,.4,.8,0,0], listening:[0,0,0,0,0],
  supportive:[-.3,.6,1.98,1,0], nodding:[-.5,.7,2.5,2,.9],
  skeptical:[1.6,2.2,-.5,-2.2,0], reserved:[2.4,1.2,-1.7,-2,.45],
  concerned:[2.6,.3,-2.4,-2.5,1], considering:[.9,.3,.4,1.7,1.1]
};
function expression(z){
  const item=z.assessed?z.issue:'';
  if(z.trust<-1)return 'concerned';
  if(z.trust<0||item==='reserved')return 'reserved';
  if(item==='ready')return z.trust>0?'nodding':'supportive';
  if(z.support<0)return z.trust>0?'measured':'skeptical';
  if(z.support>0)return 'supportive';
  return item==='open'?'considering':'listening';
}

function head(u,c,i,mood,live,turn){
  const f=i===1,[pitch,lift,lip,tilt,down]=moods[mood];
  const skin=ref(u+'skin'),[back,hair]=cut(u,c,i);
  const skull=f?'M-38 49Q-42 18 -2 15Q37 16 38 48L34 78Q28 91 10 105Q4 110 -7 108Q-31 93 -34 75Z':
    i===0?'M-40 44Q-40 12 0 13Q42 15 39 48L36 78L32 93Q25 105 9 111H-8Q-22 108 -33 94L-38 77Z':
      'M-37 43Q-38 14 0 14Q38 14 37 49L34 82L29 93L9 108Q0 112 -9 108L-28 95L-35 78Z';
  const ears=mirror(v=>p(c.skin[1],'M33 55Q47 47 47 58Q46 74 40 79L34 80Z')+
    p(c.skin[2],'M37 60Q43 51 45 59L43 70Q41 76 37 74L39 69L37 66Z')+
    s(c.shadow,.9,'M40 59Q46 52 43 65L41 69M40 70L38 72',.8)+
    (f?e('#765633',38,78,4.3,4.2)+e('#eed7a1',38,77.7,4,3.7)+e('#fffeef',37.2,76.3,1.75,1.6):''));
  const modelling=p(c.shadow,'M26 26L37 41L35 51L31 68L33 75L22 83L16 95L1 109L10 109L28 97L35 84L39 61L38 42L31 28Z',.28)+
    p(c.shadow,'M-31 43Q-18 29 6 35L23 29L34 40L24 21H-25L-37 36Z',.16)+
    p('#fff4cb','M-28 41Q-16 31 5 36L21 43L-6 42L-23 49Z',.26)+
    p(c.skin[0],'M-28 69L-8 67L-16 80L-28 78Z',.43)+
    p(c.shadow,'M-26 83L-17 98L-8 105L2 109L-11 106L-29 92Z',.29)+
    p('#fff3db','M-11 102Q-6 98 6 100L8 103Q3 108 -11 102',.35)+
    (!f?s(c.shadow,.9,'M-18 42Q-8 40 -1 41M4 40L16 42M-11 37Q3 36 12 38',.28):'');
  const eyes=mirror(v=>{
    const brow=49-lift*(v===1?1:.18), pt=pitch;
    const pupil=17.1+v*turn*1.85;
    return e('#d66a54',22,73,10.8,5.3,f?.2:.095)+
      p(c.shadow,`M3 ${brow+pt+2}Q14 ${brow-3} 26 ${brow+1}L31 53L25 56L15 56L7 61L4 65Z`,.24)+
      p(f?'#52352a':'#352d2b',`M5 ${brow+pt+1}Q8 ${brow+pt-3} 20 ${brow-2.8-pt*.4}Q26 ${brow-2-pt*.3} 31 ${brow+2}L21 ${brow+.3}L9 ${brow+pt+(f?1.25:2.5)}Z`)+
      s(c.hair,.8,`M9 ${brow+pt-1}L6 ${brow+pt-2}M11 ${brow+pt-1}L9 ${brow+pt-2.5}`,.75)+
      s(c.shadow,1.22,'M8 58Q17 52 27 56',.56)+
      '<g class="t14-eyes">'+p('#ffeedb','M8 61Q14 55 26 59Q23 65 8 61Z')+
      e('#503327',pupil,59.6+down,2.88,2.55)+e('#291e1c',pupil,59.4+down,2.13,2.12)+
      e('#fff8dd',pupil-v,58.1+down,.9,.85,.92)+
      s('#432726',f?1.68:1.48,`M8 61Q14 55 26 59${f?'l2 -1.3':''}`)+
      s(c.shadow,1.1,'M11 62Q20 64 25 61',.65)+'</g>'+
      s(c.shadow,1.12,'M11 66Q19 69 25 64',.44)+
      (i!==2?s(c.shadow,.95,'M27 61L31 62M11 69Q18 72 26 67M12 81Q19 85 22 93M23 95L21 91',i===0?.48:.29):'')+
      (f?'':s(c.shadow,1.2,'M10 80L17 87L19 94',.6));
  });
  const nose=p(c.shadow,'M2 54L7 66L6 72L10 77L7 81L1 82L-6 79L3 75Z',.36)+
    p('#fff0ce','M-2 59L-1 70L-4 76L2 76L3 73L0 58Z',.47)+
    s(c.shadow,1.2,'M-5 66L-7 73Q-12 77 -8 79M-6 79Q-2 79 -1 81H3Q5 79 8 79M10 78L8 74',.8)+
    e('#703522',-5,79,1.6,.73,.63)+e('#703522',5,79,1.7,.73,.63)+
    s(c.shadow,1.1,'M-2 84L-3 86M3 84L4 86',.38);
  const mark=91-lip*.8, open=live?2.8:0;
  const lips=p(c.lip,`M-15 ${mark}Q-7 89 -4 88L0 89L5 88L14 ${mark}Q7 ${98+open} -4 ${96+open}Q-12 ${94+open} -15 ${mark}Z`,f?.85:.57)+
    (live?p('#5b3030',`M-13 ${mark}Q-3 90 2 91L13 ${mark}Q1 ${99+lip*.5} -13 ${mark}`)+
      s('#fff2e0',1.3,`M-9 ${91.5-lip*.35}Q0 93 9 ${91.5-lip*.35}`,.86):'')+
    s('#6e332a',f?1.48:1.34,`M-14 ${mark}Q-7 90 0 91Q6 90 14 ${mark}`)+
    s(c.shadow,1.5,`M-6 ${98+open*.7}Q0 ${99+open*.7} 6 ${98+open*.7}`,.55);
  return g(`translate(${turn*2} ${down*.9}) rotate(${tilt+turn*.9} 0 108)`,`<g class="t14-head">${back+ears+p(skin,skull)+modelling+
    g(`translate(${turn*2.08} 0)`,eyes+nose+lips+glasses(c.frames??i))+hair}</g>`);
}

function papers(u,i){
  const color=['#173c39','#85472e','#29445a'][i];
  const light='#f9f6ea';
  const wall=p('#2b423e','M-56 227L-47 186H51L67 235H-56Z',.54)+
    p(color,'M-56 226L-46 187H48L64 233H-56Z')+
    p('#c2c5b8','M-53 228L-45 185H46L60 230H-53Z')+
    p(light,'M-54 226L-45 185H46L59 227Z')+
    s('#b9c4bf',1.25,'M-38 204H25M-38 208H4M-38 212H26M-38 216H16M-38 220H13')+
    s('#769592',1.7,'M-38 199H-10M-7 199H1')+
    p('#b8915e','M37 186H39L48 227H46Z')+
    p(color,'M44 226L45 234L48 231L52 234L49 226Z')+
    (i===1?p('#c5d2c5','M-54 225L-47 179L-10 182L-22 225Z',.4):'');
  return g('rotate('+[-3,5,-6][i]+' 0 202)',wall);
}
function drink(u,i){
  const ceramic='#f8f4e6', dark='#9daca5';
  if(i===2)return e('#102c28',0,34,26,6,.55)+e('#c2b698',0,32,21,5)+e('#294641',0,31,20,4.6)+
    p('#c9dfdb','M-14 0H14L12 29Q11 35 -12 30Z',.28)+
    p('#d8ebf0','M-13 10H13L11 28Q-2 33 -11 28Z',.33)+
    e('#d4e5e7',0,10,13.2,3,.64)+
    e('#f1ffff',2,29,9.2,1.6,.52)+
    s('#fffef0',1.6,'M-12 5L-9 5M2 16L3 21',.45)+
    s('#f1faf3',1.5,'M-14 0L-12 29Q-5 35 12 30L14 0 M-14 0Q0 6 14 0Q0 -6 -14 0',.82)+
    s('#fff',2.5,'M-9 6L-8 26M10 13L9 27',.68);
  return e('#0c2d2b',1,31,28,6,.68)+e(dark,0,29,25,5.5)+e(ceramic,0,27,25,5.5)+
    e(dark,0,27,15,3)+s(dark,4,'M13 7Q28 5 22 17Q19 21 13 21')+
    s(ceramic,3.5,'M12 6Q27 4 21 16Q19 20 12 20')+
    p(ceramic,'M-16 0H16L12 24Q9 29 0 29Q-11 29 -13 24Z')+
    p('#bdc4bb','M8 0L16 0L12 24Q7 29 -3 29L6 26Z')+
    s('#e0d9c8',.9,'M-13 23Q0 29 12 23')+
    s('#cabe99',.82,'M-15 3Q0 9 15 3')+
    e('#c5c7bd',0,0,16,3)+
    (i===0?e('#fffcec',0,-1,17,4)+p(ceramic,'M-12 -3Q0 -9 12 -3Z')+e(dark,0,-6,4,3)+e('#fff9e6',0,-7,4,2):
      e('#75553a',0,.6,14,2.4)+e('#c89964',-3,.9,9,1,.72));
}
function mic(live){
  const dot=live?'#ffcd7d':'#738984';
  return e('#0c2524',1,6,26,4,.63)+
    p('#101f20','M-22 1L-16 -9H15L22 0V6H-22Z')+
    p('#3d504f','M-22 1L-16 -9H15L21 1Z')+
    s(dot,2.4,'M-16 3H-9')+
    s('#141f23',3.7,'M0 -5Q1 -17 -9 -36L-25 -65L-42 -75')+
    s('#839393',1.1,'M-2 -7Q-2 -18 -10 -34L-26 -64',.78)+
    s('#263332',9,'M-31 -68L-45 -76')+
    s('#82938c',1.5,'M-39 -76L-31 -71',.71)+
    s(dot,2.4,'M-35 -67L-31 -74')+
    (live?e('#ffbc58',-12,2,11,4,.11):'');
}
function arms(u,c,i,live){
  const silk=ref(u+'fabric'), skin=ref(u+'skin'), shadow=c.shadow, dark=c.ink;
  const sleeve=mirror(v=>
    p(v>0?c.fabric[1]:silk,'M87 135Q102 138 108 153L119 190Q121 208 106 213L48 219L44 194L74 185L83 158Z')+
    p(dark,'M45 201L91 175L84 180L89 162L82 171L75 185L44 194Z M110 196L82 205L50 204L48 219L108 213Q120 209 119 195Z',.55)+
    p(c.fabric[0],'M55 193L89 186L101 179L91 190L67 194Z',.7)+
    s(dark,1.3,'M90 158L82 180M97 184L104 190M57 191L62 213',.7)+
    s(c.fabric[0],1.2,'M109 157L115 181M53 194L83 184',.62)+
    p(c.shade,'M38 192L48 190L54 216L44 217Z')+
    p(c.linen,'M38 193L47 191L50 207L41 212Z')+
    e(c.accent,62,211,2.1,2.1)+e(c.accent,69,210,2.1,2.1)+
    s(dark,.9,'M57 217L93 213',.8));
  const relaxed=p(skin,'M42 195L28 190Q22 188 14 191L1 196Q-4 199 1 202L14 201L8 207Q2 211 5 213Q8 215 12 213Q13 218 18 214Q20 218 26 215L38 212L46 208Z')+
    s(shadow,1.45,'M3 202L14 200L20 195M12 213L23 205M18 214L27 208M26 215L33 211',.75)+
    s('#fff3de',1.6,'M8 204L15 199M18 192L27 192M29 196L37 198',.5);
  const note=p(skin,'M-42 196L-25 187Q-17 184 -11 188L-5 194Q-3 197 -5 199L-3 204Q-3 208 -7 209Q-9 214 -14 212L-23 214L-32 213L-45 209Z')+
    s(shadow,1.5,'M-17 192L-10 194L-5 199M-19 198L-12 201L-7 208M-20 204L-15 207L-14 211',.68)+
    s('#192c33',4.6,'M-35 170L-6 211')+
    s('#c7a466',4.2,'M-31 176L-28 180')+
    s('#9f8e6c',1,'M8 209L-3 216',.7)+
    p('#242b2b','M-8 211L-2 217L-4 210Z')+
    e('#273333',-2,217,1,.83)+
    p(skin,'M-28 195L-22 189Q-16 187 -12 190L-9 195Q-8 199 -12 199L-18 195L-24 199Z')+
    s(shadow,1,'M-24 191Q-17 185 -12 190L-9 195Q-8 198 -12 199',.72)+
    p(skin,'M-35 199L-24 193Q-20 192 -12 198Q-10 202 -15 202L-22 199L-27 205Z')+
    s(shadow,1.2,'M-29 204L-23 198L-14 202Q-9 201 -13 197',.68);
  const offer=p(skin,'M42 199L35 186L33 172Q32 167 29 167Q25 168 26 176L27 182L13 177L5 170Q1 165 -2 169L-10 166Q-17 166 -13 171L-3 182L4 191L12 198Q17 204 30 205L44 209Z')+
    s(shadow,1.35,'M-2 169L5 178L14 184M-8 173L1 184L10 190M12 193L17 197L28 199M27 181L23 185L22 190',.73)+
    s('#ffeecc',1.7,'M-9 168L-3 172M10 177L17 181',.65);
  // Reader lifts a leaf between right forefinger and thumb. Keep the page
  // below the collar and the microphone capsule clear of the eyes.
  const leaf=g('rotate(-4 0 205)',
    p('#0b2321','M-34 199L20 173L52 214L-27 221Z',.26)+
    p('#babbac','M-34 215L-43 159L31 152L39 210Z')+
    p('#e9e8de','M-31 216L-42 158L31 153L37 211Z')+
    p('#f9f8ef','M-31 214L-41 156L29 152L36 209Z')+
    s('#abbcb9',1.3,'M-31 172L18 169M-30 177L20 174M-29 182L9 180M-24 202L21 198')+
    s('#507068',2.2,'M-32 166L-13 165M-8 165L-4 165')+
    p('#d1b489','M-22 196L-24 191L-17 190L-16 195Z')+
    p('#5d8078','M-13 195L-15 188L-8 187L-7 194Z M-4 194L-6 185L1 184L2 193Z')+
    s('#ccc9b9',1,'M-40 157L-31 213L16 211'));
  const hold=p(skin,'M39 193L34 181Q31 177 27 180L24 194L21 198Q20 204 27 207L41 209Z')+
    p(c.skin[1],'M40 194L35 190L30 187Q21 179 19 184L21 189Q18 192 19 195L18 197Q17 202 25 205L35 207L44 208Z')+
    s(shadow,1.44,'M24 185Q20 182 19 184 Q17 187 22 189L29 195M21 189Q16 190 19 195L27 200M19 195Q11 201 25 205L32 206',.8)+
    s('#fff4da',1.2,'M29 187L34 191M28 198L36 202',.7);
  const turnPage=p(skin,'M-44 196L-34 190L-24 187L-16 182Q-9 178 -12 185L-22 193Q-19 193 -18 197L-19 201Q-17 204 -22 208L-28 210L-46 209Z')+
    s(shadow,1.3,'M-12 181Q-6 183 -21 193L-26 196M-22 193Q-14 192 -19 201L-26 203M-19 202Q-17 204 -24 209',.88)+
    s('#fff4da',1.22,'M-28 190L-18 185M-32 199L-24 197',.73);
  const reading=i===2&&!live;
  const suffix=reading?hold:live?offer:relaxed;
  const leadHand=p(skin,'M-43 195L-28 189L-15 188L9 197Q13 201 8 202L-3 200L8 206Q12 210 8 211L2 211Q4 215 -2 215L-10 213Q-12 217 -18 215L-32 212L-45 207Z')+
    s(shadow,1.2,'M-3 200L-14 196M2 211L-14 203M-10 213L-19 208M-5 199Q-11 193 -17 194',.76)+
    s('#fff3de',1.42,'M-25 191L-17 191M-16 199L-4 204M-28 204L-24 206',.64);
  const leader=reading?turnPage:i===0?leadHand:note;
  const shadowHand=e('#533920',-18,210,28,6,.21)+(live?'':e('#573a24',21,213,22,6,.19));
  const sleeveShadow=mirror(()=>p('#071b18','M37 207L101 202L119 209L104 219L47 221Z',.2));
  return sleeveShadow+shadowHand+sleeve+(reading?leaf:'')+g(i===1?'scale(-1 1)':'scale(1 1)',
    '<g class="t14-palm">'+suffix+'</g>'+leader);
}
function figure(uid,n,slot,mood,live,focus,count,target){
  const c=people[n],i=c.base??n,mid=(count-1)/2;
  const dir=live?target:focus;
  const turn=dir<0?(live?0:Math.sign(mid-slot)*.55):Math.sign(dir-slot)*1.43;
  const edge=Math.abs(slot-mid)/mid,angle=(mid-slot)*.65;
  const id=uid+n, face=c.style===7?'translate(0 18) scale(-.85 .84)':c.style===6?'translate(0 14) scale(.96 .86)':'translate(0 14) scale(.89 .88)';
  const drawing=`<defs>${palettes(id,c)}</defs>`+
    g('rotate('+angle+' 0 180)',g('translate(0 '+(live?1:0)+')',jacket(id,c,i)+g(face,head(id,c,i,mood,live,turn))))+
    e('#0b2d2b',0,210,121,14,.42)+papers(id,i)+arms(id,c,i,live)+
    g(i===1?'scale(-1 1)':'scale(1 1)',g('translate(-109 198) scale(.9)',drink(id,i))+g('translate(101 220)',mic(live)));
  return svg('person',count>4?'-118 0 236 250':'-134 0 268 266',g('translate(0 '+(3+edge*10)+') scale('+(.93+.07*edge)+')',drawing),'xMidYMax meet');
}

function shift(before,after){
  if(!Number.isInteger(before)||!Number.isInteger(after)||before===after)return '';
  return before<after?'上升':'下降';
}
function member(key,person,slot,position,before,focus,chair,topic,board,animate,interrupt,target,echo){
  const {id,title,name}=person;
  const i=board.people.indexOf(person);
  const active=slot===focus;
  const mood=expression(position);
  const authority=rights[person.powers?.[topic]]||'待确认';
  const weight=person.influence?.[topic]||1;
  const fullTitle=name&&name!==title?name+' · '+title:title||name;
  const issue=position.assessed&&stance[position.issue];
  const support=levels[position.support+2]||'尚未表态';
  const trustText=trust[position.trust+2]||'尚待观察';
  const trustShort=['受损','存疑','待察','初建','稳固'][position.trust+2]||'待察';
  const m=shift(before?.support,position.support);
  const t=shift(before?.trust,position.trust);
  const links=(board.relations||[]).filter(r=>r.from===id||r.to===id).map(r=>{
    const other=board.people.find(q=>q.id===(r.from===id?r.to:r.from));
    if(!other)return '';
    if(r.type==='协同')return '与'+other.title+'协同';
    return (r.from===id?'向':'来自')+other.title+' · '+r.type;
  });
  const current=active?(interrupt?'插问':'发言'):'';
  const speech=[fullTitle,current,chair?'公司最高决策席':'',topics[topic],authority,'议题影响力'+strength[weight],
    '方案'+support+(m?'（'+m+'）':''),'信任'+trustText+(t?'（'+t+'）':''),issue,position.reason,...links,'查看本席'].filter(Boolean).join(' · ');
  const arrow=direction=>direction==='上升'?'↗':direction==='下降'?'↘':'';
  const intent=position.support>0?'positive':position.support<0?'negative':'neutral';
  const motion=animate&&(t||m)?(t||m)==='上升'?'raise':'reflect':'';
  const emblem=chair?'<span class="t14-chair-mark" aria-hidden="true"></span>':'';
  const light=active?`<span class="t14-live" aria-hidden="true"><i></i><i></i><i></i><i></i></span>`:'';
  const influence=`<span class="t14-impact" aria-hidden="true">${repeat(3,i=>`<i class="${i<weight?'on':''}"></i>`)}</span>`;
  return `<button type="button" class="t14-seat${active?' talking':''}" data-id="${h(id)}" data-addressed="${target===slot}" data-echo="${h(echo||'')}" data-slot="${slot}"
    data-expression="${mood}" data-motion="${motion}" data-chair="${chair}" data-power="${h(person.powers?.[topic])}" data-influence="${h(weight)}"
    data-issue="${h(position.assessed?position.issue:'unassessed')}" data-support="${h(position.support)}" data-trust="${h(position.trust)}" data-shift="${t==='上升'?'up':t==='下降'?'down':''}"
    aria-label="${h(speech)}" title="${h([fullTitle,current,authority,topics[topic],'影响力'+strength[weight],'方案'+support,'信任'+trustText,issue,'点选席位查看详情'].filter(Boolean).join(' · '))}"${active?' aria-current="true"':''}>
    <span class="t14-art">${figure(key,i,slot,mood,active,focus,board.people.length,target)}${active?`<span class="t14-mic">${light}${current}</span>`:echo?`<span class="echo-badge">${h(echo)}</span>`:target===slot?'<span class="echo-badge">接话对象</span>':''}</span>
    <span class="t14-nameplate">
      <span class="t14-who">${emblem}<strong>${h(fullTitle)}</strong></span>
      <span class="t14-stance ${intent}"><i></i>${arrow(m)}${support}</span>
      <span class="t14-power">${authority}${influence}<span class="t14-weight">${strength[weight]}影响</span>
        ${t?`<span class="t14-short-shift">信任${arrow(t)}</span>`:''}</span>
      <span class="t14-trust">信任${arrow(t)}<span class="t14-long">${trustText}</span><span class="t14-short">${trustShort}</span></span>
    </span>
  </button>`;
}

/** No timers or mutable board state. Stable mid-seat privileges follow the configured chair. */
export function table({board,positions=[],past=[],ask={},animate=false,interrupt=''}) {
  const key='contra-table'+(++sequence)+'-';
  const chair=board.people.find(p=>p.id===board.highest);
  const order=board.people.filter(p=>p!==chair);
  const count=board.people.length;
  if(chair)order.splice(Math.floor((count-1)/2),0,chair);
  const target=order.findIndex(p=>p.id===ask.target);
  const current=typeof interrupt==='object'?interrupt?.id:interrupt;
  const focus=order.findIndex(p=>p.id===(current||ask.speaker));
  const topic=Object.hasOwn(topics,ask.topic)?ask.topic:'value';
  const labels=new Map(order.map(p=>[p.id,p.title]));
  const links=(board.relations||[]).filter(r=>labels.has(r.from)&&labels.has(r.to)&&r.from!==r.to);
  // Draw only actual reporting relationships to the company chair. A veto,
  // a supporting stance or high influence does not create a reporting line.
  const reports=links.filter(r=>r.type==='汇报'&&r.to===chair?.id);
  const relation=reports[0]||links.find(r=>r.type==='汇报')||links[0];
  const side=slot=>reports.some(r=>r.from===order[slot]?.id)
    ?`<span class="t14-route t14-route-${slot}"><span class="t14-end">${h(order[slot].title)}</span><span class="t14-line"><span>汇报</span></span></span>`
    :'<span class="t14-route"></span>';
  const summary=chair?`<span class="t14-chair-mark"></span><span class="t14-lead">最高决策席 · </span>${h(chair.title)}`:'未指定最高席';
  const connect=(!reports.length&&relation)
    ?`<span class="t14-relation">${h(labels.get(relation.from))}<span> ${h(relation.type)} ${relation.type==='协同'?'↔':'→'} </span>${h(labels.get(relation.to))}</span>`:'';
  const original=reports.length?side(0)+`<span class="t14-chief">${summary}</span>`+side(2):
    connect+`<span class="t14-chief">${summary}</span>`;
  const speaking=order[focus],support=labels.get(ask.extra);
  const address=labels.get(ask.target)||({'@advisor':'顾问','@all':'全席'}[ask.target]||'顾问');
  const peer=labels.has(ask.target)?ask.target:ask.extra;
  const pair=(l,a,b)=>(l.from===a&&l.to===b)||(l.to===a&&l.from===b);
  const edge=(!speaking?relation:null)||links.find(l=>pair(l,speaking?.id,peer))
    ||links.find(l=>pair(l,speaking?.id,chair?.id))||links.find(l=>l.from===speaking?.id)
    ||links.find(l=>l.from===peer&&l.to===chair?.id);
  const direction=edge?`<span class="org">${h(labels.get(edge.from))}　${h(edge.type)} ${edge.type==='协同'?'↔':'→'}　${h(labels.get(edge.to))}</span>`:'';
  const expanded=count>3||!!ask.target||!!support;
  const line=!expanded?original:`${speaking?`<span class="route-active">${h(speaking.title)}　${current?'插问':'发言'} → ${h(address)}</span>`:''}${direction}<span class="t14-chief">${summary}</span>`;
  return `<div class="t14${count>3?' expanded':''}${count>=6?' large':''}" data-size="${count}" style="--seats:${count};--cols:${Math.ceil(count/2)}" role="group" aria-label="模拟会议桌，点选席位查看主张与职责">
    ${setting(key)}
    <div class="t14-lineup">
    ${order.map((p,slot)=>member(key,p,slot,positions.find(z=>z.id===p.id)||p,past?.find(z=>z.id===p.id),
      focus,p===chair,topic,board,animate,!!current,target,p.id===ask.extra?(ask.kind||'补充'):'')).join('')}
    </div>
    <div class="t14-readout${expanded?' routing':reports.length?' t14-reporting':''}" aria-hidden="true">
      <span class="t14-subject">${topics[topic]}</span>
      ${line}
      <span class="t14-rule">仅收反馈</span>
    </div>
  </div>`;
}
