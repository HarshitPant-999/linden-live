import {createRoot} from 'react-dom/client'
import Canvas from './canvas'
import {GET,POST} from './trails'
const orig = window.fetch.bind(window)
window.fetch = (input,init) => {
  const url = new URL(typeof input==='string'?input:input.url,location.href)
  if (url.origin!==location.origin) return Promise.reject(Error('Only local research is enabled.'))
  if (url.pathname!=='/api/trails') return orig(input,init)
  const req=new Request(url,init)
  return req.method==='POST'?POST(req):GET(req)
}
createRoot(document.querySelector('#app')).render(<Canvas standalone />)
