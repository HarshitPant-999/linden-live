// Build the pinned Warren canvas for a live session. Nothing from the hosted
// storage adapter, Vercel credentials or ChatGPT plugin host is required.
const fs = require('node:fs')
const p = require('node:path')
const root = p.resolve(process.argv[2])
const dest = p.resolve(process.argv[3])
const source = p.resolve(dest, '../../warren-build')
const dep = x => require(p.join(root, 'node_modules', x))
const ts = dep('typescript')
const {webpack} = dep('next/dist/compiled/webpack/webpack.js')
const read = path => fs.readFileSync(p.join(root,path),'utf8')
const write = (path,data) => {
  fs.mkdirSync(p.dirname(path),{recursive:true})
  fs.writeFileSync(path,data)
}
function emit(filename, code) {
  const js = ts.transpileModule(code,{compilerOptions:{
    target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext, jsx: ts.JsxEmit.ReactJSX
  },fileName:filename}).outputText
  write(p.join(source,filename.replace(/\.tsx?$/,'.js')),js)
}
function replaceBetween(s,a,b,t) {
  const i=s.indexOf(a),j=s.indexOf(b,i+a.length)
  if(i<0||j<0) throw Error('Warren source layout changed at '+a)
  return s.slice(0,i)+t+s.slice(j)
}
for(const name of ['example','types','validation'])
  emit('lib/warren/'+name+'.ts',read('shared/lib/warren/'+name+'.ts'))
let store=read('server/store.ts')
store=store.slice(store.indexOf('import type { Note'))
store=replaceBetween(store,'// The only credential','function find(',fs.readFileSync(p.join(__dirname,'session.ts'),'utf8'))
emit('lib/warren/store.ts',store)
const scan=read('shared/lib/warren/research.ts')
emit('lib/warren/research.ts',scan.slice(scan.indexOf('function leadsFor'),scan.indexOf('type RecordHit'))+fs.readFileSync(p.join(__dirname,'scan.ts'),'utf8'))
emit('trails.ts',read('shared/app/api/trails/route.ts'))
let canvas=read('shared/app/page.tsx')
canvas=replaceBetween(canvas,'function WorkspaceKeys(', 'export default function Canvas','')
canvas=replaceBetween(canvas,'{standalone && <WorkspaceKeys','<div className="dialog-actions">','')
canvas=replaceBetween(canvas,'The source scan sends search terms','"\n                : "Start','Searches only the documents in this live session. Trails clear when the computer shuts down.')
canvas=replaceBetween(canvas,'Copy the prompt into ChatGPT','</p>','Copy the question to the Linden assistant to search your local documents. Paste the result into Finish trail.')
canvas=replaceBetween(canvas,'<a\n              className="primary"\n              href={standalone','<a href="/license.txt"','</div><nav className="project-links" aria-label="Open source">')
canvas=canvas.replace('Draft in chat','Copy question').replace('Research with your agent','Ask Linden').replace('Agent guide','Assistant guide').replace('Start in chat','Starting question').replace('Continue this branch in chat','Current question')
emit('canvas.tsx',canvas)
emit('main.tsx',fs.readFileSync(p.join(__dirname,'entry.tsx'),'utf8'))
fs.mkdirSync(dest,{recursive:true})
for(const file of ['favicon.svg','street.webp','hare.webp','lucide-license.txt','type'])fs.cpSync(p.join(root,'public',file),p.join(dest,file),{recursive:true})
for(const [input,output] of [['LICENSE','license.txt'],['THIRD_PARTY.md','notices.txt'],['shared/app/globals.css','warren.css']])write(p.join(dest,output),read(input))
write(p.join(dest,'index.html'),'<!doctype html><html lang="en"><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Warren · Linden Live</title><link rel="icon" href="/favicon.svg"><link rel="stylesheet" href="/warren.css"><div id="app"></div><script src="/warren.js"></script></html>')
webpack({mode:'production',context:source,entry:'./main.js',devtool:false,
  module:{rules:[{test:/[.]js$/,resolve:{fullySpecified:false}}]},
  output:{path:dest,filename:'warren.js'},optimization:{minimize:false,concatenateModules:false},
  resolve:{alias:{'@':source},modules:[p.join(root,'node_modules')]}
},(err,stats)=>{
  if(err||stats.hasErrors())throw err||Error(stats.toString({all:false,errors:true}))
  console.log('Built offline Warren canvas.')
})
