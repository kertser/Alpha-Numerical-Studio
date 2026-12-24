// Falsify strict CSP compatibility. Emulate two links on the same local fixture.
import assert from 'node:assert/strict'
import {spawn} from 'node:child_process'
import {writeFileSync,mkdirSync} from 'node:fs'
import {resolve} from 'node:path'
import {once} from 'node:events'
import {createRequire} from 'node:module'

const [lab,out]=process.argv.slice(2)
const {chromium}=createRequire(resolve(lab,'package.json'))('playwright')
mkdirSync(out,{recursive:true})
const server=spawn('python3',['serve.py',lab],{stdio:['ignore','pipe','inherit']})
const results={}
let browser
try {
  const [line]=await Promise.race([once(server.stdout,'data'),once(server,'exit').then(()=>{throw Error('Check assets')})])
  const url=line.toString().trim()
  browser=await chromium.launch({headless:false,chromiumSandbox:true,
    args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']})
  results.version=browser.version()
  const newPage=()=>browser.newPage({viewport:{width:1440,height:940}})
  const load=async p=>{
    await p.goto(url+'?measure')
    await p.waitForSelector('body[data-ready]',{timeout:65000})
    return p.evaluate(async()=>{
      await frame()
      await frame()
      return {ms:performance.now(),unavailable,stats:view.stats,
        resources:performance.getEntriesByType('resource').filter(r=>r.name.startsWith(location.origin))
          .map(r=>[r.name.split('/').pop(),r.transferSize,r.duration])}
    })
  }
  const strict=await newPage()
  await strict.route(url+'?measure',async route=>{
    const response=await route.fetch(),headers=response.headers()
    const csp='content-security-policy'
    headers[csp]=headers[csp].replace("'unsafe-eval'","'wasm-unsafe-eval'")
    await route.fulfill({response,headers})
  })
  const diagnostics=[]
  strict.on('console',m=>{
    if(m.type()==='error' && diagnostics.length<4)
      diagnostics.push(m.text().replaceAll(url,'').slice(0,500))
  })
  results.strict=await load(strict)
  results.strict.diagnostics=diagnostics
  await strict.click('#insert')
  results.strict.rows=await strict.locator('tbody tr').count()
  await strict.close()
  for(const [mbps,latency] of [[20,100],[100,40]]){
    const page=await newPage()
    const session=await page.context().newCDPSession(page)
    const rate=mbps*1e6/8
    await session.send('Network.enable')
    await session.send('Network.emulateNetworkConditions',{
      offline:false,latency,downloadThroughput:rate,uploadThroughput:rate
    })
    const link=results[mbps]={mbps,latency}
    link.first=await load(page)
    link.reload=await load(page)
    assert.ok(!link.first.unavailable && !link.reload.unavailable)
    // Deliberately populate the browser's Cache API with immutable runtime
    // bytes only. Keep the uncached and ordinary reload observations above.
    await page.evaluate(async()=>{
      const cache=await caches.open('runtime-lab')
      await cache.add('vtk.tar.gz')
    })
    await page.addInitScript(()=>{
      const upstream=window.fetch.bind(window)
      const target=new URL('vtk.tar.gz',location.href).href
      window.fetch=async(resource,options)=>{
        if(new URL(resource.url||resource,location.href).href===target){
          const hit=await (await caches.open('runtime-lab')).match(target)
          if(hit){window.servedFromCache=true;return hit}
        }
        return upstream(resource,options)
      }
    })
    link.pinnedRuntime=await load(page)
    link.pinnedRuntime.cacheHit=await page.evaluate(()=>window.servedFromCache)
    assert.ok(link.pinnedRuntime.cacheHit && !link.pinnedRuntime.unavailable)
    await page.close()
  }
  const p=await newPage()
  await load(p)
  // A network error on an unseen sample must not promote it.
  await p.route('**/*.bin',async route=>{
    const response=await route.fetch()
    const data=await response.body()
    data[0]^=1
    await route.fulfill({response,body:data})
  })
  results.corrupt=await p.evaluate(async()=>{
    const before=row().run
    await run(()=>switchTo(1))
    return {before,after:row().run,unavailable,failure:view.stats.failure}
  })
  assert.ok(results.corrupt.before===results.corrupt.after && results.corrupt.unavailable)
  await p.click('#insert')
  await p.selectOption('#precision','4')
  results.degradedDraft=await p.evaluate(()=>({
    rows:$('figure').querySelectorAll('tbody tr').length,
    display:$('figure').querySelector('tbody td:nth-child(3)').textContent,
    table:snapshot().blocks.at(-1).table,
    original:row().mean
  }))
  const draft=results.degradedDraft
  assert.equal(draft.rows,6)
  assert.equal(draft.display,draft.original.toFixed(4))
  assert.equal(draft.table.decimals,4)
  await p.close()
  results.complete=true
} finally {
  writeFileSync(resolve(out,'conditions.json'),JSON.stringify(results,null,2)+'\n')
  await browser?.close()
  server.kill()
}
