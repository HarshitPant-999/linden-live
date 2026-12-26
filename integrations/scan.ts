
export async function scan(question:string) {
  const res=await fetch('/search',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({q:question})})
  if(!res.ok) throw Error('Offline search failed')
  const {hits}=await res.json()
  const term=question.slice(0,70)
  return {
    mode:hits.length?'source scan':'pending',
    title:hits[0]?.name||'No local match',
    summary:hits[0] ? hits[0].text+' [1]' : 'Add a relevant text or PDF to Documents and try a new trail.',
    findings:hits.slice(1).map((h,i)=>h.text+' ['+(i+2)+']'),
    sources:hits.map(h=>({title:h.name,url:'/document/'+encodeURIComponent(h.name)})),
    leads:leadsFor(term,'another approach')
  }
}
