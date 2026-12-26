import {test} from 'node:test'
import {registerHooks} from 'node:module'
import assert from 'node:assert/strict'

const base = new URL('../out/warren-build/',import.meta.url)
registerHooks({
  resolve(spec,ctx,next) {
    if(spec.startsWith('@/'))return {url:new URL(spec.slice(2)+'.js',base).href,shortCircuit:true}
    if(spec.startsWith('.') && ctx.parentURL?.startsWith(base.href) && !spec.endsWith('.js'))spec+='.js'
    return next(spec,ctx)
  },
  load(url,ctx,next) {
    return url.startsWith(base.href)?next(url,{...ctx,format:'module'}):next(url,ctx)
  }
})
const mem=new Map()
Object.defineProperty(globalThis,'localStorage',{value:{
  getItem:k=>mem.get(k)??null,setItem:(k,v)=>mem.set(k,v)
},configurable:true})
const api=await import(new URL('trails.js',base))
const url='http://127.0.0.1:8412/api/trails'
async function write(action,id,extra={}){
  const response=await api.POST(new Request(url,{method:'POST',body:JSON.stringify({action,id,...extra})}))
  const body=await response.json()
  assert.equal(response.status,200,body.error)
  return body
}
test('example supports two branches, a saved decision and a reload',async()=>{
  const id=crypto.randomUUID()
  const {active:node}=await write('clone',id)
  const a=await write('branch',id,{node,lead:1})
  const b=await write('branch',id,{node,lead:3})
  assert.notEqual(a.active,b.active)
  assert.equal(b.nodes.length,3)
  const plan=b.nodes.at(-1).research.candidate
  await write('finish',id,{node:b.active,plan})
  const saved=await (await api.GET(new Request(url+'?id='+id))).json()
  assert.equal(saved.solution.test,plan.test)
  assert.equal(saved.solution.nodeId,b.active)
})
test('new research uses only the document endpoint and labels local citations',async t=>{
  const question='Can trees cool this street?'
  t.mock.method(globalThis,'fetch',async (target,opts)=>{
    assert.equal(target,'/search')
    assert.equal(JSON.parse(opts.body).q,question)
    return Response.json({hits:[{name:'Field notes.md',text:'Tree canopies intercept sunlight.'}]})
  })
  const trail=await write('start',crypto.randomUUID(),{question})
  const note=trail.nodes[0].research
  assert.equal(note.leads.length,10)
  assert.equal(note.sources[0].url,'/document/Field%20notes.md')
  assert.match(note.summary,/sunlight/)
})
