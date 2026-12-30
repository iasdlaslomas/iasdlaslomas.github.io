// npm install --no-save jsdom@26.1.0 (o NODE_PATH con jsdom disponible)
// node --test tests/test_escuela_page.cjs
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM } = require('jsdom');

const root = path.join(__dirname, '..');
const html = fs.readFileSync(path.join(root, 'escuela.html'), 'utf8');
const base = 'https://sabbath-school-media.adventech.io/';
function lesson(n, inicio, fin, clase) {
  return { n, titulo: 'Lección de prueba ' + n, inicio, fin, clase,
    leer: 'https://www.sabbath.school/LessonBook?lang=2',
    dias: [{fecha: inicio, titulo: 'Día de prueba', audio: base+'audio/test.mp3'}], videos: [] };
}
const old = {trimestre:{id:'2026-04',titulo:'Trimestre anterior',numero:4},lecciones:[
  lesson(13,'2026-12-19','2026-12-25','2026-12-26')
]};
const current = {trimestre:{id:'2027-01',titulo:'Trimestre vigente',numero:1},lecciones:[
  lesson(1,'2026-12-26','2027-01-01','2027-01-02'),
  lesson(2,'2027-01-02','2027-01-08','2027-01-09')
]};

async function render(payload, iso) {
  const dom = new JSDOM(html, {
    url:'https://iasdlaslomas.example/escuela.html',
    runScripts:'dangerously',
    beforeParse(win) {
      const RealDate=win.Date;
      win.Date=class extends RealDate {
        constructor(...args){super(...(args.length?args:[iso]));}
        static now(){return new RealDate(iso).getTime();}
      };
      win.HTMLMediaElement.prototype.pause=function(){};
      win.fetch=async url=>({ok:true,json:async()=>url==='escuela.json'?payload:{content:'<p>Lectura de prueba</p>',bible:[]}});
    }
  });
  // Las promesas del script real de escuela.html cargan el JSON y la lectura del día.
  for(let i=0;i<10 && !dom.window.document.getElementById('l-clase').textContent.startsWith('Clase:');i++){
    await new Promise(resolve=>setImmediate(resolve));
  }
  return dom;
}
const scenarios=[
  ['sábado de cierre',old,'2026-12-26T18:00:00Z','Esta semana','26 de diciembre',false],
  ['nuevo trimestre',current,'2026-12-29T18:00:00Z','Esta semana','2 de enero',false],
  ['datos vencidos',old,'2026-12-29T18:00:00Z','Lección anterior','26 de diciembre',true],
  ['sábado de clase',current,'2027-01-02T18:00:00Z','Esta semana','2 de enero',false],
  ['semana siguiente',current,'2027-01-03T18:00:00Z','Esta semana','9 de enero',false],
  ['cambio de día UTC no adelanta Monterrey',old,'2026-12-27T03:00:00Z','Esta semana','26 de diciembre',false],
];
for(const [name,payload,iso,label,due,fallback] of scenarios) {
  test(name,async ()=>{
    const dom=await render(payload,iso);
    try{
      const d=dom.window.document;
      assert.equal(d.getElementById('l-kicker').textContent,label);
      assert.ok(d.getElementById('l-clase').textContent.includes(due));
      assert.equal(d.getElementById('l-aviso').hidden,!fallback);
      assert.equal(d.querySelectorAll('#lista .actual').length,fallback?0:1);
      if(fallback){
        assert.ok(!d.getElementById('temario-actual').textContent.includes('Esta semana'));
        assert.equal(d.querySelector('#l-aviso a').href,'https://www.sabbath.school/LessonBook?lang=2');
      }
    } finally {dom.window.close();}
  });
}
test('la página usa el JSON real del trimestre nuevo si está disponible',async()=>{
  const actual=JSON.parse(fs.readFileSync(path.join(root,'escuela.json'),'utf8'));
  if(actual.trimestre.id!=='2027-01') return; // fixture histórica: la prueba de fechas anterior sigue siendo válida
  const dom=await render(actual,'2026-12-29T18:00:00Z');
  try{
    const d=dom.window.document;
    assert.equal(d.getElementById('l-kicker').textContent,'Esta semana');
    assert.ok(d.getElementById('l-clase').textContent.includes('2 de enero'));
    assert.equal(d.querySelectorAll('#dias .dia').length,7);
    assert.equal(d.querySelectorAll('#dias .play:not([disabled])').length,7);
    assert.equal(d.getElementById('v-vacio').hidden,false);
    assert.equal(d.getElementById('l-aviso').hidden,true);
  } finally{dom.window.close();}
});
