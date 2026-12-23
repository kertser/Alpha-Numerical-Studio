// Run in this directory. Pass a scratch folder, an output folder and a profile.
import assert from 'node:assert/strict'
import {spawn} from 'node:child_process'
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs'
import {resolve} from 'node:path'
import {once} from 'node:events'
import {createRequire} from 'node:module'

const [lab,out,profile='gl']=process.argv.slice(2)
const {chromium}=createRequire(resolve(lab,'package.json'))('playwright')
const gpu=profile.includes('gpu')
const software=profile==='gl'||profile==='gpu'
const args=software?['--use-angle=swiftshader','--enable-unsafe-swiftshader',
  '--enable-unsafe-webgpu','--enable-features=Vulkan','--use-vulkan=swiftshader']:
  profile==='default'?[]:['--enable-gpu','--use-angle=gl']
mkdirSync(out,{recursive:true})
const server=spawn('python3',['serve.py',lab],{stdio:['ignore','pipe','inherit']})
const [line]=await Promise.race([once(server.stdout,'data'),once(server,'exit').then(()=>{throw Error('Check assets')})])
const url=line.toString().trim()
const results={profile,args,errors:[],warnings:[],external:[],rss:[],tests:[]}
let browser
const ok=(flag,name)=>{assert.ok(flag,name); results.tests.push(name)}
const shot=(p,name)=>p.screenshot({path:resolve(out,name+'.png'),fullPage:true})
const stat=values=>{
  const s=[...values].sort((a,b)=>a-b)
  return {n:s.length,p50:s[Math.ceil(s.length*.5)-1],p95:s[Math.ceil(s.length*.95)-1],samples:values}
}
try {
  const bad=await fetch(new URL('/',url))
  ok(bad.status===403,'bare origin refused')
  ok((await fetch(url,{headers:{Origin:'https://example.invalid'}})).status===403,'foreign origin refused')
  ok((await fetch(url,{method:'POST'})).status===501,'no command route')
  browser=await chromium.launch({headless:false,chromiumSandbox:true,args})
  results.version=browser.version()
  const cdp=await browser.newBrowserCDPSession()
  async function memory(label) {
    const {processInfo}=await cdp.send('SystemInfo.getProcessInfo')
    const byType={}
    for(const {id,type} of processInfo) {
      try {
        const rss=Number(readFileSync('/proc/'+id+'/status','utf8').match(/VmRSS:\s+(\d+)/)[1])
        byType[type]=(byType[type]||0)+rss
      } catch {}
    }
    results.rss.push({label,KiB:byType})
  }
  const context=await browser.newContext({viewport:{width:1440,height:940},deviceScaleFactor:1})
  const p=await context.newPage()
  p.on('request',r=>{if(!r.url().startsWith(url)&&!r.url().startsWith('blob:')) results.external.push(new URL(r.url()).origin)})
  p.on('pageerror',e=>results.errors.push(e.message.replaceAll(url,'')))
  let disposing=false
  p.on('console',m=>{
    // VTK writes INFO to stderr when the test explicitly destroys the WebGPU device.
    if(disposing && gpu && m.text().includes('INFO| Device lost, reason=Destroyed. Device was destroyed.')){
      results.teardownInfo=m.text()
      return
    }
    const log=m.type()==='warning'?results.warnings:m.type()==='error'?results.errors:null
    if(log&&log.length<16) log.push(m.text().replaceAll(url,'').slice(0,230))
  })
  const wait=()=>p.waitForSelector('body[data-ready]',{timeout:70000})
  const idle=()=>p.waitForSelector('#stage[aria-busy=false]')
  const load=async(extra='')=>{
    await p.goto(url+'?measure'+(gpu?'&gpu':'')+extra)
    await wait()
    return p.evaluate(async()=>{await frame();await frame();return {stats:view.stats,ms:performance.now(),unavailable}})
  }
  await memory('empty')
  results.cold=await load()
  await memory('first')
  await shot(p,profile)
  if(results.cold.unavailable) {
    await p.click('#insert')
    ok(await p.locator('tbody tr').count()===6,'saved table available without graphics')
    throw Error('No viable viewport')
  }
  ok(await p.locator('#assist').isHidden(),'manual by default')
  results.warm=await load()
  if(results.warm.unavailable) throw Error('Warm load failed')
  const snap=()=>p.evaluate(()=>view.stats)
  const points=await p.evaluate(()=>Object.entries(view.scene.centers).map(([id,xyz])=>{
    view.renderer.setWorldPoint(...xyz,1)
    view.renderer.worldToDisplay()
    const [x,y]=view.renderer.getDisplayPoint()
    return [Number(id),x,view.stats.viewport[1]-y]
  }))
  results.probes=points
  for(const [id,x,y] of points) {
    await p.locator('#scene').click({position:{x,y}})
    await idle()
    ok(await p.locator('#face').inputValue()===String(id),'canvas pick '+id)
  }
  const timing=await p.evaluate(async points=>{
    const picks=[],frames=[]
    await inspect(0)
    for(let i=0;i<30;i++){
      const [id,x,y]=points[i%points.length]
      const t=clock(), hit=view.pick(x,y)
      if(hit?.face!==id) throw Error('Pick mismatch')
      picks.push(clock()-t)
      await view.mark(id)
    }
    await view.mark(0)
    await frame()
    let previous=clock()
    for(let i=0;i<40;i++){
      view.camera.azimuth(i<20?1:-1)
      await view.draw()
      axes()
      await frame()
      const now=clock()
      frames.push(now-previous)
      previous=now
    }
    return {picks,frames}
  },points)
  results.pickMs=stat(timing.picks)
  results.frameMs=stat(timing.frames)
  for(const mode of ['solid','mesh','section','iso','field']) {
    await p.locator('nav [data-view='+mode+']').click()
    await idle()
    ok(await p.evaluate(m=>view.mode===m&&!unavailable,mode),'view '+mode)
    if(['section','mesh','iso'].includes(mode)) await shot(p,profile+'-'+mode)
  }
  results.stats=await snap()
  ok(await p.evaluate(()=>view.stats.filters.length===2 && view.stats.filters.every(f=>{
    const native=view.scene.native[f.mode]
    return f.points===native.points && f.cells===native.cells &&
           f.bounds.every((v,i)=>Math.abs(v-native.bounds[i])<1e-9) &&
           f.range.every((v,i)=>Math.abs(v-native.range[i])<1e-9)
  })),'native cut and iso counts, bounds and temperature range')
  await memory('filters')
  for(let i=1;i<=20;i++){
    await p.evaluate(async i=>{await switchTo(i%2);await frame()},i)
    if([1,5,10,15,20].includes(i))await memory('swap '+i)
  }
  results.stats=await snap()
  ok(results.stats.cacheHits===19,'two-buffer reuse')
  const go=async i=>{await p.locator('#samples button').nth(i).click();await idle()}
  for(const i of [1,2,3,4,5,0]){
    await go(i)
    ok(await p.evaluate(i=>active===i&&view.scene.run===row().run&&!unavailable,i),'scene '+i)
  }
  await p.fill('#width','80 K')
  await p.click('#preview')
  ok(await p.locator('#review').isHidden()&&await p.locator('#feedback').isVisible(),'wrong unit refused')
  await p.fill('#width','80 mm')
  await p.press('#width','Enter')
  ok(await p.locator('#review').isVisible(),'keyboard preview')
  await p.getByText('Reject',{exact:true}).click()
  ok(await p.evaluate(()=>active===0&&!proposal),'reject preserves baseline')
  await p.click('#preview')
  await p.fill('#width','70 mm')
  ok(await p.locator('#review').isHidden(),'editing candidate clears preview')
  await p.fill('#width','80 mm')
  await p.click('#preview')
  await p.getByText('Open candidate').click()
  await idle()
  ok(await p.evaluate(()=>active===3&&face===0),'manual open and clear old pick')
  await p.click('#insert')
  await p.fill('#note','Across the six sampled widths, the volume mean decreases. The sweep alone cannot establish a safe operating limit.')
  await p.selectOption('#series','high')
  await p.selectOption('#precision','4')
  ok(await p.evaluate(()=>$('figure').querySelector('tbody td:nth-child(3)').textContent===data.records[0].mean.toFixed(4)),'table precision follows draft')
  await shot(p,profile+'-note')
  await p.locator('#refs').scrollIntoViewIfNeeded()
  await shot(p,profile+'-table')
  const download=p.waitForEvent('download')
  await p.click('#export')
  const file=await download
  const doc=JSON.parse(readFileSync(await file.path(),'utf8'))
  const block=doc.blocks.at(-1)
  ok(block.table.decimals===4&&block.series==='high'&&block.yUnit==='K'&&block.rows.length===6&&
    await p.evaluate(rows=>JSON.stringify(rows)===JSON.stringify(data.records),block.rows),'draft exact source rows')
  if(profile==='gl') writeFileSync(resolve(out,'note.json'),JSON.stringify(doc,null,2)+'\n')
  await p.click('#close')
  await go(0)
  await p.click('#report')
  ok((await p.textContent('#linked')).includes('differs')&&(await p.inputValue('#note')).startsWith('Across'),'draft stays pinned')
  await p.click('#close')
  const tamper=await p.evaluate(async()=>{
    const d=structuredClone(view.scene)
    const before=view.scene
    data.scenes[0]=d
    const refused=[]
    for(const [k,v] of [['association','cell'],['unit','Pa']]){
      d.field[k]=v
      try{await view.load(0)}catch{refused.push(k)}
      d.field[k]=before.field[k]
    }
    data.scenes[0]=before
    return refused
  })
  ok(tamper.length===2,'misassociated and wrong-unit scenes rejected')
  ok(await p.evaluate(async()=>{
    const bad={...view.scene, buffer:'0'.repeat(64),bytes:32*1024*1024+1}
    try {await view.read(bad)} catch(e) {return e.message.includes('limit')}
    return false
  }),'oversize scene refused before transfer')
  await p.setViewportSize({width:1024,height:768})
  await p.waitForTimeout(450)
  await shot(p,profile+'-compact')
  ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'compact width')
  await p.setViewportSize({width:1440,height:940})
  await load('&assist')
  await p.click('#potential')
  await idle()
  await p.click('#explain')
  ok((await p.textContent('#delegation')).includes('face 43'),'contextual test explanation')
  await p.click('#assist')
  await p.getByText('Deny',{exact:true}).click()
  ok(await p.evaluate(()=>!proposal&&!grant),'deny scripted scope')
  await p.click('#assist')
  await p.getByText('Allow once').click()
  await go(1)
  ok((await p.textContent('#review')).includes('Context changed')&&
     await p.getByText('Open candidate').count()===0,'stale proposal blocked')
  await p.getByText('Reject',{exact:true}).click()
  await go(0)
  await p.click('#potential')
  await idle()
  await p.click('#assist')
  await p.getByText('Allow once').click()
  await p.locator('#review').scrollIntoViewIfNeeded()
  await shot(p,profile+'-review')
  await p.getByText('Simulate offline').click()
  await shot(p,profile+'-offline')
  await p.getByText('Take over',{exact:true}).click()
  await p.getByText('Open candidate').click()
  await idle()
  ok(await p.evaluate(()=>!online&&!grant&&active===3),'offline takeover matches manual')
  if(!gpu){
    const lost=await p.evaluate(()=>{
      const ext=$('scene').getContext('webgl2').getExtension('WEBGL_lose_context')
      ext?.loseContext()
      return !!ext
    })
    if(lost){
      await p.waitForSelector('#status button')
      await p.click('#insert')
      ok(await p.locator('tbody tr').count()===6,'report remains usable after GL loss')
      await p.click('#close')
      await p.click('#status button')
      await idle()
      ok(await p.evaluate(()=>!unavailable&&view.scene.run===row().run),'manual rebuild after loss')
    }
  }
  await memory('before disposal')
  disposing=true
  results.disposed=await p.evaluate(()=>{view.dispose();return view.stats.disposed})
  ok(results.disposed,'session and runtime disposed')
  await memory('disposed')
  await p.close()
  await memory('closed')
  ok(results.external.length===0,'no external page requests')
  const hidpi=await browser.newPage({viewport:{width:1120,height:780},deviceScaleFactor:2})
  await hidpi.goto(url+'?measure'+(gpu?'&gpu':''))
  await hidpi.waitForSelector('body[data-ready]')
  results.hidpi=await hidpi.evaluate(()=>{
    view.renderer.setWorldPoint(...view.scene.centers[43],1)
    view.renderer.worldToDisplay()
    const [x,y]=view.renderer.getDisplayPoint()
    return {dpr:devicePixelRatio,viewport:view.stats.viewport,face:view.pick(x/2,(view.stats.viewport[1]-y)/2)?.face}
  })
  ok(results.hidpi.face===43,'HiDPI contact')
  ok(!results.errors.length,'no recorded page or console errors')
  results.complete=true
} finally {
  console.log(profile,results.tests.length,results.errors.slice(-3))
  writeFileSync(resolve(out,profile+'.json'),JSON.stringify(results,null,2)+'\n')
  await browser?.close()
  server.kill()
}
