/* Local, in-memory UX trial over six immutable, precomputed solutions. */
const $ = id => document.getElementById(id)
const options = new URLSearchParams(location.search)
const test = options.has('assist')
let online = test, data, view, active = 0, face = 0, mode = 'field', busy = false
let proposal, grant, report, revision = 0, epoch = 0, unavailable = false
const number = value => value.toFixed(3)
const row = () => data.records[active]
const quantity = key => ({mean:'Volume mean',high:'Nodal maximum',low:'Nodal minimum'})[key]
const boundary = id => ({'ec.pot':'Electric potential','ec.ground':'Ground',
                         'ht.heatflux':'Convection',internal:'Internal interface'})[id]
const signed = n => (n > 0 ? '+' : '') + number(n)
const selected = (b, yes) => b.setAttribute('aria-pressed', String(yes))
function button(label, click) {
  const b = document.createElement('button')
  b.textContent = label
  b.onclick = click
  return b
}

function chart(rows, key, current) {
  const values = rows.map(r => r[key])
  const low = Math.floor(Math.min(...values)), high = Math.ceil(Math.max(...values))
  const x = i => 44 + i*46, y = n => 147 - 122*(n-low)/(high-low)
  const color = '#00766b'
  // Only numeric, local data and fixed labels enter the SVG. Free text uses textContent.
  return '<svg class="chart" viewBox="0 0 292 192" role="img" aria-label="'+quantity(key)+' in kelvin by width in millimetres">'+
    '<g font-size="12" fill="#506473"><text x="9" y="11">K</text>'+
    [0,.5,1].map(i => {
      const v = low+(high-low)*i
      return '<path d="M40 '+y(v)+'H282" stroke="#d6e0e3"/><text x="34" y="'+(y(v)+4)+'" text-anchor="end">'+v+'</text>'
    }).join('')+
    '<path stroke="#87aaa8" stroke-dasharray="3 3" d="M'+x(current)+' 16V147"/>'+
    '<polyline fill="none" stroke="'+color+'" stroke-width="2.3" points="'+values.map((v,i)=>x(i)+','+y(v)).join(' ')+'"/>'+
    rows.map((r,i)=>'<circle cx="'+x(i)+'" cy="'+y(r[key])+'" r="'+(current===i?5:3.5)+'" fill="'+color+
      '" stroke="white" stroke-width="1.2"/><text x="'+x(i)+'" y="165" text-anchor="middle">'+r.width+'</text>').join('')+
    '<text x="160" y="187" text-anchor="middle">Width (mm)</text></g></svg>'
}

function axes() {
  const project = coords => {
    view.renderer.setWorldPoint(...coords,1)
    view.renderer.worldToDisplay()
    return view.renderer.getDisplayPoint()
  }
  const p = project([0,0,0])
  $('axes').innerHTML = ['X','Y','Z'].map((k,i) => {
    const q = project([0,1,2].map(j=>+(i===j)))
    const dx = (q[0]-p[0])*2*view.camera.getParallelScale()/view.stats.viewport[1]
    const dy = (p[1]-q[1])*2*view.camera.getParallelScale()/view.stats.viewport[1]
    const ink = ['#aa3a2a','#137651','#295e9b'][i]
    if (Math.hypot(dx,dy)<.05) return ''
    return '<path stroke="'+ink+'" stroke-width="1.8" d="M45 45l'+dx*29+' '+dy*29+'"/><text fill="'+ink+
      '" x="'+(45+dx*40)+'" y="'+(49+dy*40)+'" font-size="11" text-anchor="middle">'+k+'</text>'
  }).join('')
}

function refresh() {
  const d = data.scenes[active], r = row(), key = $('metric').value
  $('heading').textContent = ({field:'Temperature',solid:'Geometry',mesh:'Surface mesh',
                              section:'Midplane',iso:'Isosurface'})[mode]
  $('source').textContent = 'Stationary  /  '+r.width+' mm  /  Frame '+r.frame
  $('subtitle').textContent = ({field:'Point field · Full range',solid:'Mesh-derived surface · '+d.domains+' domains',
    mesh:'4 triangles per quadratic face',section:'Y = '+(d.sectionY*1000).toFixed(1)+' mm',
    iso:'T = '+number(d.iso)+' K'})[mode]
  $('legend').hidden = unavailable || mode==='solid' || mode==='mesh'
  $('ticks').replaceChildren(...[1,.75,.5,.25,0].map(f=>{
    const span=document.createElement('span')
    span.textContent = (r.low+(r.high-r.low)*f**3).toFixed(2)
    return span
  }))
  const ctx = $('scale').getContext('2d')
  data.lut.forEach((rgb,i)=>{ctx.fillStyle='rgb('+rgb.join(',')+')'; ctx.fillRect(0,255-i,12,1)})
  document.querySelectorAll('[data-view]').forEach(b=>selected(b,b.dataset.view===mode))
  Array.from($('samples').children).forEach((b,i)=>selected(b,active===i))
  $('plot').innerHTML = chart(data.records,key,active)
  $('outcome').innerHTML = '<strong>'+number(r[key])+' K</strong> '+r.width+' mm · '+r.status
  $('mesh').textContent = r.nodes.toLocaleString('en-US')+' nodes · '+d.cells.toLocaleString('en-US')+' tet10'
  $('stamp').textContent = r.run+' · '+d.topology.slice(0,8)
  $('face').replaceChildren(new Option('No boundary', 0), ...Object.entries(d.faces).map(
    ([id,role])=>new Option(id+'  ·  '+boundary(role),id)))
  $('face').value=face
  $('faceLabel').textContent=face?'Boundary '+face:'Select a face on the model'
  const role = d.faces[face]
  $('detail').innerHTML = face ? '<strong>'+boundary(role)+'</strong>'+({
    'ec.pot':'V₀ = Vtot = 20 mV','ec.ground':'V = 0 V','ht.heatflux':'h = 5 W/(m² K) · 293.15 K',
    internal:'Shared by adjacent domains'})[role]+'<br>Topology '+d.topology.slice(0,8) :
    'Use the list for hidden faces.'
  $('explain').hidden = !face || !online
  const derived = ['section','iso'].includes(mode)
  $('hint').textContent = unavailable ? 'Use the inspector and saved data' :
    derived ? 'Derived view · Pick on the original surface' : 'Drag to orbit  ·  Pick a boundary'
  $('evidence').textContent = '7 domains. At 50 mm, peak '+number(data.records[0].high)+
    ' K > 300 K and span '+number(data.records[0].high-data.records[0].low)+
    ' K < 10 K. Volume mean decreases at all six sampled widths. These are tutorial checks. Mesh independence and experimental agreement remain open.'
  if (!unavailable) axes()
  review()
}

function lost() {
  unavailable = true
  $('scene').hidden = $('legend').hidden = $('axes').hidden = true
  $('driver').textContent = '3D unavailable'
  $('status').replaceChildren('Graphics unavailable. Saved data is still accessible. ',
    button('Retry WebGL2',()=>run(async()=>{
      view.dispose()
      const canvas = $('scene').cloneNode(false)
      $('scene').replaceWith(canvas)
      canvas.hidden = false
      await startView('webgl')
      refresh()
    })))
  document.querySelectorAll('[data-view],#fit').forEach(b=>b.disabled=true)
}

async function run(fn) {
  if (busy) return
  busy=true
  $('stage').setAttribute('aria-busy','true')
  try {await fn()} catch(e) {
    if (options.has('measure') && view) view.stats.failure=String(e).replaceAll(location.href.split('?')[0],'')
    console.error(e)
    lost()
  }
  finally {busy=false; $('stage').setAttribute('aria-busy','false')}
}

async function switchTo(i, next = 'field') {
  if (!unavailable) {
    if (active!==i) await view.load(i,next)
    else await view.show(next)
  }
  if (active!==i) {face=0; epoch++}
  active=i
  mode=next
  if (face && !unavailable) await view.mark(face)
  refresh()
}

async function inspect(n) {
  if (!unavailable && view.wasDerived) await switchTo(active)
  if (n && !Object.hasOwn(data.scenes[active].faces,n)) return
  if (face!==n) epoch++
  face=n
  if (!unavailable) await view.mark(face)
  refresh()
}

function controls(canvas) {
  let down, last, moved
  const orbit = (az,el,zoom=1)=>run(async()=>{
    view.camera.azimuth(az)
    view.camera.elevation(el)
    view.camera.orthogonalizeViewUp()
    view.camera.zoom(zoom)
    await view.draw()
    axes()
  })
  canvas.onpointerdown=e=>{
    canvas.setPointerCapture(e.pointerId)
    down=last=[e.clientX,e.clientY]; moved=false
  }
  canvas.onpointermove=e=>{
    if (!down || busy) return
    if (Math.hypot(e.clientX-down[0],e.clientY-down[1])>3) moved=true
    if (!moved) return
    orbit((last[0]-e.clientX)*.4,(e.clientY-last[1])*.4)
    last=[e.clientX,e.clientY]
  }
  canvas.onpointercancel=()=>{down=null}
  canvas.onpointerup=e=>{
    if (down && !moved && !busy && !view.wasDerived) {
      const hit=view.pick(e.offsetX,e.offsetY)
      run(()=>inspect(hit?.face || 0))
    }
    down=null
  }
  canvas.onkeydown=e=>{
    const a={ArrowLeft:[-10,0],ArrowRight:[10,0],ArrowUp:[0,10],ArrowDown:[0,-10],
             '+':[0,0,1.1],'-':[0,0,1/1.1]}[e.key]
    if(a){e.preventDefault();orbit(...a)}
  }
}

function compare(index, owner) {
  $('feedback').textContent=''
  if(index===active || index<0) {
    $('feedback').textContent='Choose a different solved width from 50 to 100 mm in steps of 10 mm. No new solve will start.'
    return
  }
  proposal={index,owner,epoch,base:active,face,metric:$('metric').value}
  review()
}

function review() {
  const box=$('review')
  box.hidden=!proposal
  if(!proposal) return
  const p=proposal, candidate=data.records[p.index], base=data.records[p.base]
  const stale=p.epoch!==epoch
  const assisted=p.owner==='test'
  box.innerHTML='<h3>'+(assisted?'Test proposal':'Comparison preview')+'</h3>'+
    'Width '+base.width+' → '+candidate.width+' mm'+
    '<p>'+quantity(p.metric)+' changes by <b>'+signed(candidate[p.metric]-base[p.metric])+' K</b>.</p>'+
    '<p>'+candidate.run+' · New topology. Opening clears the face selection. The model stays unchanged.</p>'
  if(stale) box.append('Context changed. Rebuild this preview before opening. ')
  if(assisted) {
    box.append(button('Take over',()=>{
      grant=null; p.owner='human'; $('width').value=candidate.width+' mm'
      $('delegation').hidden=true; review()
    }))
  }
  if(!stale) box.append(button('Open candidate',()=>run(async()=>{
    proposal=null;grant=null;$('delegation').hidden=true
    await switchTo(p.index)
  })))
  box.append(button('Reject',()=>{
    proposal=grant=null; $('delegation').hidden=true; review()
    $('feedback').textContent='Discarded. The selected run is unchanged.'
  }))
}

function delegate(explain) {
  if (!online) return
  const box=$('delegation'), d=data.scenes[active], pick=face, pinned=epoch
  box.hidden=false
  if(explain) {
    box.textContent='Scripted test · '+row().run+' / face '+pick+' · '+boundary(d.faces[pick])+
      '. The boundary assignment comes from the model. The temperature is a computed nodal field.'
    return
  }
  const target=active===3?0:3
  box.textContent='Scripted UX test · Compare '+row().width+' and '+data.records[target].width+
    ' mm. Read two saved summaries for '+quantity($('metric').value)+'. Context '+row().run+
    (pick?' / boundary '+pick:' / all domains')+'. No writes, solves or network. Face IDs cannot transfer.'
  box.append(button('Allow once',()=>{
    if (epoch!==pinned || !online) {box.textContent='Context changed. Reopen the test.';return}
    grant={base:row().run, candidate:data.records[target].run, reads:2}
    compare(target,'test')
    box.textContent='Scripted test · 2 of 2 summaries read. The candidate remains separate.'
    box.append(button('Simulate offline',()=>{
      online=false; grant=null; $('assist').hidden=$('explain').hidden=true
      box.textContent='Test assistant offline. Review or take over the saved proposal.'
    }))
  }),button('Deny',()=>{box.textContent='Access denied. Manual comparison is available.'}))
}

function compose(insert) {
  const dialog=document.querySelector('dialog')
  if(insert) {
    report={rows:structuredClone(data.records),index:active,face,topology:data.scenes[active].topology}
    $('count').textContent='1'
    $('series').value=$('metric').value
  }
  $('precision').disabled=$('series').disabled=$('pin').disabled=!report
  if(report) {
    const r=report.rows[report.index], key=$('series').value
    const digits=Number($('precision').value), cell=v=>v.toFixed(digits)
    $('linked').textContent='Pinned to '+r.run+' · '+r.width+' mm · frame '+r.frame+
      (report.face?' · context face '+report.face:'')+' · evaluation over all domains.'+
      (r.run!==row().run?' Current view differs. Source unchanged.':'')
    $('figure').innerHTML=chart(report.rows,key,report.index)+
      '<table><thead><tr><th>Run</th><th>mm</th><th>Mean K</th><th>Max K</th><th>Min K</th></tr></thead><tbody>'+
      report.rows.map(a=>'<tr><td>'+a.run+'</td><td>'+a.width+'</td><td>'+cell(a.mean)+'</td><td>'+
        cell(a.high)+'</td><td>'+cell(a.low)+'</td></tr>').join('')+'</tbody></table>'
    $('refs').textContent=data.evaluation+' Table rounded to '+cell(10**-digits)+' K. Draft JSON retains source values. Tutorial checks only. No experimental validation.'
  } else $('linked').textContent='Use Insert plot and table in the investigation to attach evidence.'
  if(!dialog.open) dialog.showModal()
}

function snapshot() {
  const blocks=['title','note','caption','equation','cite'].map(id=>({id,text:$(id).value,origin:'editable'}))
  if(report) blocks.push({id:'sweep',kind:'chart-table',...report,series:$('series').value,
    table:{columns:['run','width','mean','high','low'],decimals:Number($('precision').value)},
    x:'width',xUnit:'mm',yUnit:'K',source:data.fixture,commit:data.source,solver:data.solver,
    scope:data.evaluation,checks:data.checks,limits:'Tutorial checks only. No experimental validation.'})
  return {schema:'p1.note/1',id:'busbar-local',revision:++revision,status:'draft',blocks}
}

async function startView(backend) {
  const canvas=$('scene')
  view=new View(canvas,data,lost)
  await view.init(backend)
  await view.load(active,mode)
  if(view.lost) throw Error('Lost context')
  if(face) await view.mark(face)
  controls(canvas)
  $('driver').textContent='VTK / '+(backend==='webgpu'?'WebGPU':'WebGL2')+
    (/swiftshader|llvmpipe/i.test(view.stats.renderer || '') || (backend==='webgpu' && view.stats.gpu?.[4])?' · Software':' · Preview')
  unavailable=false
  $('axes').hidden=false
  $('status').replaceChildren()
  document.querySelectorAll('[data-view],#fit').forEach(b=>b.disabled=false)
}

async function main() {
  data=await (await fetch('manifest.json')).json()
  if(data.schema!=='p1.busbar/1' || !Object.values(data.checks).every(Boolean)) throw Error('Unverified fixture')
  $('series').replaceChildren(...Array.from($('metric').options,o=>o.cloneNode(true)))
  data.records.forEach((r,i)=>{
    const b=button('',()=>run(()=>switchTo(i)))
    b.innerHTML='<b>'+r.width+'</b><span>'+number(r.mean)+'</span>'
    $('samples').append(b)
  })
  $('face').onchange=e=>run(()=>inspect(Number(e.target.value)))
  $('potential').onclick=()=>run(()=>inspect(data.scenes[active].contacts[2]))
  $('ground').onclick=()=>run(()=>inspect(data.scenes[active].contacts[0]===face?
    data.scenes[active].contacts[1]:data.scenes[active].contacts[0]))
  $('study').onclick=()=>$('width').focus()
  $('fit').onclick=()=>run(async()=>{view.fit();await view.draw();axes()})
  document.querySelectorAll('[data-view]').forEach(b=>b.onclick=()=>run(()=>switchTo(active,b.dataset.view)))
  $('metric').onchange=()=>{epoch++;refresh()}
  $('width').oninput=()=>{
    $('feedback').textContent=''
    if (proposal?.owner!=='test') {proposal=null;review()}
  }
  $('preview').onclick=()=>{
    const m=/^(\d+)\s*mm$/.exec($('width').value.trim())
    proposal=grant=null; $('delegation').hidden=true; review()
    compare(m ? data.records.findIndex(r=>r.width===Number(m[1])):-1,'manual')
  }
  $('width').onkeydown=e=>{if(e.key==='Enter') $('preview').click()}
  $('assist').hidden=!test
  $('assist').onclick=()=>delegate(false)
  $('explain').onclick=()=>delegate(true)
  $('insert').onclick=() => compose(true)
  $('report').onclick=()=>compose(false)
  $('precision').onchange=$('series').onchange=()=>compose(false)
  $('pin').onclick=()=>compose(true)
  $('close').onclick=()=>document.querySelector('dialog').close()
  $('export').onclick=()=>{
    const blob=new Blob([JSON.stringify(snapshot(),null,2)],{type:'application/json'})
    const a=document.createElement('a')
    a.href=URL.createObjectURL(blob)
    a.download='busbar-draft-'+revision+'.json'
    a.click()
    setTimeout(()=>URL.revokeObjectURL(a.href),5000)
  }
  await run(()=>startView(options.has('gpu')?'webgpu':'webgl'))
  refresh()
  window.addEventListener('resize',()=>{
    if (!unavailable) run(async()=>{view.resize();await view.draw();axes()})
  })
  window.addEventListener('pagehide',e=>{if(!e.persisted) view.dispose()})
  if(options.has('measure')) window.lab={view, data, switchTo, inspect, snapshot, refresh}
  document.body.dataset.ready='true'
}
main().catch(error=>{$('status').textContent='Fixture unavailable. Check the local data.'; console.error(error)})
