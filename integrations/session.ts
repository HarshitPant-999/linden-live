// A single browser profile lives entirely in RAM. Mutations are synchronous
// within one turn. A refresh retains the current session's saved branches.
export function user() { return 'live' }
const key='linden.warren.trails.v1'
async function load() {
  return {trails: JSON.parse(localStorage.getItem(key)||'[]') as Trail[]}
}
async function update(owner:string, change:(trails:Trail[])=>Trail) {
  function save(){
    const all=JSON.parse(localStorage.getItem(key)||'[]')
    const t=change(all)
    t.updated=Math.max(Date.now(),t.updated+1)
    const text=JSON.stringify(all)
    if (text.length>2100000) throw new InputError('This session is full.',413)
    localStorage.setItem(key,text)
    return t
  }
  return navigator.locks ? navigator.locks.request(key,save) : save()
}
