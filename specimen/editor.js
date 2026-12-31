const $ = selector => document.querySelector(selector)
const all = selector => [...document.querySelectorAll(selector)]
const entry = $('#entry'), size = $('#size'), detail = $('#detail')
const context = detail.getContext('2d')
const initial = entry.value
const samples = {
  en: 'First flight\nCoffee at 08:15\nGate 42',
  ru: 'Утренний рейс\nВылет в 08:15\nЕреван',
  hy: 'Թռիչք № 42\nԵրևան\nԺամը 08:15',
  custom: initial
}
const defaults = {mono:false, shade:false, liga:true, kern:true, ss01:false, ss02:false}
const state = {...defaults}
let glyph = '♥', autoSize = true, custom = false
const characters = [...layout.glyphs]
const code = ch => 'U+' + ch.codePointAt(0).toString(16).toUpperCase().padStart(4,'0')
const family = () => (state.mono ? 'Mono' : '') + (state.shade ? 'Shade' : '') || 'Plain'
const font = () => '100px ' + family()
const links = all('.tabs button')
const alphabets = ['Latin','Cyrillic','Armenian'].map(script => new RegExp('^\\p{Script='+script+'}$','u'))
const groups = alphabets.map(pattern => characters.filter(ch => pattern.test(ch)))
groups[1].sort((a,b) => {
  const preferred = 'АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯабвгдеёжзийклмнопрстуфхцчшщъыьэюя'
  const rank = c => preferred.includes(c) ? preferred.indexOf(c) : c.codePointAt(0)
  return rank(a)-rank(b)
})
groups.push(characters.filter(ch => !alphabets.some(pattern => pattern.test(ch))))
const ascii = Array.from({length:128}, (_,i) => String.fromCodePoint(i===127 ? 0x2421 : i<32 ? 0x2400+i : i))
groups.push(ascii)
const controlNames = 'NUL SOH STX ETX EOT ENQ ACK BEL BS HT LF VT FF CR SO SI DLE DC1 DC2 DC3 DC4 NAK SYN ETB CAN EM SUB ESC FS GS RS US SP'.split(' ')

function paint(){
  const cell = 72, unit = state.mono ? .125 : .12
  const ctx = context
  ctx.clearRect(0,0,720,720)
  ctx.font = (cell/unit)+'px '+family()
  const b = ctx.measureText(glyph)
  const width = Math.round((b.actualBoundingBoxLeft+b.actualBoundingBoxRight)/cell)
  const height = Math.round((b.actualBoundingBoxAscent+b.actualBoundingBoxDescent)/cell)
  const x = (10-width)/2*cell + b.actualBoundingBoxLeft
  const y = (10-height)/2*cell + b.actualBoundingBoxAscent
  ctx.fillStyle = '#ffcf5c'
  ctx.fillText(glyph,x,y)
  const stroke = detail.clientWidth < 150 ? 5 : 2
  ctx.fillStyle = '#86b29a50'
  for(let i=0;i<=10;i++){
    ctx.fillRect((i+width%2/2)*cell,0,stroke,720)
    ctx.fillRect(0,(i+height%2/2)*cell,720,stroke)
  }
  ctx.strokeStyle = ctx.fillStyle
  ctx.lineWidth = 2*stroke
  ctx.strokeRect(0,0,720,720)
  ctx.fillStyle = '#abccb5'
  for(let i of [0,716])for(let j of [0,716])ctx.fillRect(i,j,4,4)
}

function inspect(ch){
  if(ch!==' ' && !characters.includes(ch))return
  glyph=ch
  const label=code(ch)
  $('#code').textContent=label
  $('#insert').setAttribute('aria-label','Insert '+label)
  detail.setAttribute('aria-label','Enlarged glyph '+label)
  $('#selected').textContent=ch===' '?'␣':ch
  $('#glyph-info').textContent='View '+label+' in the editor'
  for(const key of all('#grid button'))key.setAttribute('aria-pressed',String(key.dataset.char===ch))
  paint()
}
function cursor(){
  if(document.activeElement!==entry)return
  const {value,selectionStart:start,selectionEnd:end}=entry
  const i=start===end && start>0 ? start-1 : start
  if(value[i] && !/\s/.test(value[i]))inspect(value[i])
}
function fit(){
  if(autoSize){
    context.font=font()
    const active = document.querySelector('[data-lang][aria-pressed=true]')
    const text = active && !active.hidden ? samples[active.dataset.lang] : initial
    const longest = Math.max(...text.split('\n').map(line=>context.measureText(line).width))
    size.value=Math.min(96,Math.floor((entry.clientWidth-4)*100/longest/8)*8)
  }
  const px=Number(size.value)
  entry.style.fontSize=px+'px'
  $('#size-value').textContent=px+' px'
  size.setAttribute('aria-valuetext',px+' pixels')
  const top=entry.scrollTop
  entry.style.height='auto'
  entry.style.height=(entry.scrollHeight+2)+'px'
  entry.scrollTop=top
}
function refresh(){
  for(const button of all('[role=switch]')){
    button.disabled=button.id==='kern' && state.mono
    button.setAttribute('aria-checked',String(state[button.id] && !button.disabled))
  }
  document.body.classList.toggle('mono',state.mono)
  document.body.classList.toggle('shaded',state.shade)
  document.body.style.setProperty('--features',['liga','kern','ss01','ss02'].map(key =>
    '"'+key+'" '+Number(state[key] && !(key==='kern' && state.mono))).join(','))
  fit()
  paint()
  document.fonts.load(font()).then(()=>{fit();paint()})
}
function markSample(lang){
  for(const button of all('[data-lang]')){
    button.setAttribute('aria-pressed',String(button.dataset.lang===lang))
    if(button.dataset.lang==='custom')button.hidden=!custom || lang==='custom'
  }
}
function changed(){
  samples.custom=entry.value
  custom=true
  markSample('custom')
  fit()
  if(entry.selectionStart===entry.value.length)entry.scrollTop=entry.scrollHeight
  cursor()
}
function insert(ch){
  const {selectionStart,selectionEnd}=entry
  entry.focus()
  entry.setRangeText(ch,selectionStart,selectionEnd,'end')
  changed()
  inspect(ch)
}
function step(n){
  const i=characters.indexOf(glyph)
  inspect(characters[(i+n+characters.length)%characters.length])
}
function showGroup(group){
  const grid=$('#grid'), data=groups[group], codes=data===ascii
  links.forEach((tab,i)=>tab.setAttribute('aria-pressed',String(i===group)))
  grid.classList.toggle('ascii',codes)
  grid.replaceChildren()
  data.forEach((ch,i)=>{
    const button=document.createElement('button')
    button.dataset.char=ch
    button.textContent=ch===' '?'␣':ch
    const name=controlNames[i] || (i===127?'DEL':'')
    button.title=code(ch)
    if(codes){
      const label=document.createElement('small')
      label.textContent=i.toString(16).toUpperCase().padStart(2,'0')+' '+name
      button.append(label)
      button.title='ASCII '+i+' '+name
    }
    button.setAttribute('aria-label',button.title+' '+ch)
    button.setAttribute('aria-pressed',String(ch===glyph))
    button.tabIndex=i===0 ? 0 : -1
    button.onclick=()=>inspect(ch)
    grid.append(button)
  })
}
$('#grid').onkeydown=event=>{
  const keys=all('#grid button')
  const cols=getComputedStyle($('#grid')).gridTemplateColumns.split(' ').length
  const delta={ArrowLeft:-1,ArrowRight:1,ArrowUp:-cols,ArrowDown:cols}[event.key]
  if(!delta)return
  event.preventDefault()
  const next=keys[keys.indexOf(event.target)+delta]
  if(next)next.focus()
}
$('#grid').onfocusin=event=>{
  for(const key of all('#grid button'))key.tabIndex=key===event.target ? 0 : -1
}
function align(value){
  entry.style.textAlign=value
  for(const button of all('[data-align]'))button.setAttribute('aria-pressed',String(button.dataset.align===value))
}
for(const button of all('[role=switch]'))button.onclick=()=>{
  state[button.id]=!state[button.id]
  refresh()
}
for(const button of all('[data-align]'))button.onclick=()=>align(button.dataset.align)
for(const button of all('[data-lang]'))button.onclick=()=>{
  const lang=button.dataset.lang
  entry.value=samples[lang]
  entry.scrollTop=0
  markSample(lang)
  fit()
  inspect(entry.value[0] || '♥')
}
for(const node of all('.versions .type'))node.textContent='ՋՁԶ ՇԻՒ\nԻմ էջը\nKК * Vv\n֏ ₽ $ €\nГлянец'
links.forEach((link,i)=>link.onclick=()=>showGroup(i))
$('#edit').onclick=()=>{entry.focus();entry.select()}
$('#next').onclick=()=>step(1)
$('#previous').onclick=()=>step(-1)
$('#insert').onclick=$('#add').onclick=()=>insert(glyph)
$('#step').onchange=event=>$('#pixels').style.fontSize=parseInt(event.target.value)+'px'
$('#reset').onclick=()=>{
  Object.assign(state,defaults)
  entry.value=initial
  entry.scrollTop=0
  markSample('')
  autoSize=true
  align('left')
  inspect('♥')
  refresh()
}
size.oninput=()=>{autoSize=false;fit()}
entry.oninput=changed
entry.addEventListener('click',cursor)
entry.addEventListener('keyup',cursor)
entry.addEventListener('select',cursor)
window.addEventListener('resize',()=>{fit();paint()})
showGroup(0)
refresh()
