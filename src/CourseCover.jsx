import { Icon } from './Interface.jsx'

const images = { python:'/campus/python.jpg', web:'/campus/web.jpg', database:'/campus/database.jpg', javascript:'/campus/javascript.jpg' }

// Each BCA course without a photograph gets a subject emblem in the same
// dark neon purple, cyan and violet look as the existing course artwork.
const courseArt = {
  discrete: { label:'DISCRETE STRUCTURE', kind:'graph', accent:'#65E8FF' },
  'problem-solving': { label:'PROBLEM SOLVING', kind:'steps', accent:'#BD75FF' },
  architecture: { label:'COMPUTER ARCHITECTURE', kind:'chip', accent:'#5CE7FF' },
  'data-structures': { label:'DATA STRUCTURES', kind:'stack', accent:'#CA75FF' },
  java: { label:'JAVA PROGRAMMING', kind:'java', accent:'#FF83D3' },
  'operating-system': { label:'OPERATING SYSTEM', kind:'layers', accent:'#70DFFF' },
  networks: { label:'COMPUTER NETWORKS', kind:'network', accent:'#63E7FF' },
  'cyber-security': { label:'CYBER SECURITY', kind:'shield', accent:'#B672FF' },
  'ethical-hacking': { label:'ETHICAL HACKING', kind:'ethical', accent:'#63E7FF' },
  ai: { label:'ARTIFICIAL INTELLIGENCE', kind:'brain', accent:'#D16FFF' },
  algorithms: { label:'ALGORITHMS', kind:'flow', accent:'#68E7FF' },
  'internet-technologies': { label:'INTERNET TECHNOLOGIES', kind:'browser', accent:'#63E7FF' },
  'data-analytics': { label:'DATA ANALYTICS', kind:'chart', accent:'#FF83D3' },
  'software-engineering': { label:'SOFTWARE ENGINEERING', kind:'code', accent:'#B879FF' },
  cryptography: { label:'CRYPTOGRAPHY', kind:'key', accent:'#72E8FF' },
  quantitative: { label:'QUANTITATIVE TECHNIQUE', kind:'math', accent:'#68E7FF' },
  'machine-learning': { label:'MACHINE LEARNING', kind:'brain', accent:'#C579FF' },
  cloud: { label:'CLOUD COMPUTING', kind:'cloud', accent:'#65E8FF' },
  'data-mining': { label:'DATA MINING', kind:'search', accent:'#FF83D3' },
  theory: { label:'THEORY OF COMPUTATION', kind:'automata', accent:'#C579FF' },
}

function CourseGlyph({ kind, accent, face, side, extruded = false, highlight = false }) {
  const common = { stroke:highlight ? '#EAFBFF' : extruded ? '#2C155F' : accent, strokeWidth:highlight ? 2.5 : extruded ? 14 : 8, strokeLinecap:'round', strokeLinejoin:'round' }
  const surface = highlight ? 'none' : extruded ? side : face
  switch (kind) {
    case 'python': return <g {...common}><path d="M270 91c-77 0-77 30-77 65v21h93v18h-93c-38 0-58 24-58 62 0 37 23 58 58 58h42v-30h-27a15 15 0 1 1 0-30h120c37 0 58-25 58-62V149c0-36-27-58-67-58h-49Z" fill="#9F72ED"/><path d="M270 269c77 0 77-30 77-65v-21h-93v-18h93c38 0 58-24 58-62 0-37-23-58-58-58h-42v30h27a15 15 0 1 1 0 30H212c-37 0-58 25-58 62v44c0 36 27 58 67 58h49Z" transform="translate(0 50) scale(1 .76)" fill="#E893B9"/><circle cx="235" cy="125" r="8" fill="#FFF9FF" stroke="none"/><circle cx="306" cy="250" r="8" fill="#FFF9FF" stroke="none"/></g>
    case 'database': return <g {...common}><ellipse cx="270" cy="119" rx="83" ry="29" fill="#D8C3F5"/><path d="M187 119v119c0 17 37 31 83 31s83-14 83-31V119" fill="#C6A7EF"/><path d="M187 159c0 17 37 31 83 31s83-14 83-31m-166 40c0 17 37 31 83 31s83-14 83-31"/><ellipse cx="270" cy="119" rx="83" ry="29"/></g>
    case 'web': return <g {...common}><rect x="168" y="105" width="204" height="132" rx="18" fill="#E5D8FA"/><path d="M168 145h204m-171-20h2m22 0h2m22 0h2m-67 148h171m-133-62 33 29-33 29m71-58-33 58"/></g>
    case 'javascript': return <g {...common}><rect x="181" y="96" width="178" height="178" rx="23" fill="#EAD5F5"/><text x="270" y="222" textAnchor="middle" fill="#6935BF" stroke="none" fontSize="76" fontWeight="800" fontFamily="Arial, sans-serif">JS</text></g>
    case 'network': return <g {...common}><path d="m187 138 83 75 88-94m-171 19 26 122 57-47 88 20m-88-20 0-94"/><circle cx="187" cy="138" r="18" fill={surface}/><circle cx="270" cy="213" r="23" fill={surface}/><circle cx="358" cy="119" r="18" fill={surface}/><circle cx="213" cy="260" r="18" fill={surface}/><circle cx="358" cy="233" r="18" fill={surface}/><circle cx="270" cy="119" r="16" fill={surface}/></g>
    case 'shield': return <g {...common}><path d="M270 94 365 131v67c0 61-39 99-95 130-56-31-95-69-95-130v-67l95-37Z" fill={surface}/><path d="M270 119 339 147v51c0 44-25 72-69 98-44-26-69-54-69-98v-51l69-28Z" fill={extruded ? side : '#151033'}/><rect x="235" y="184" width="70" height="55" rx="12" fill={surface}/><path d="M248 184v-12a22 22 0 0 1 44 0v12"/><circle cx="270" cy="207" r="6" fill="#FFF" stroke="none"/><path d="M270 213v12"/></g>
    case 'ethical': return <g {...common}><rect x="178" y="106" width="184" height="130" rx="18" fill={surface}/><path d="M178 143h184m-157-19h2m20 0h2m20 0h2m-59 54 16-16m-16 0 16 16m17 0h22"/><path d="M270 153 307 168v28c0 25-15 41-37 54-22-13-37-29-37-54v-28l37-15Z" fill={extruded ? side : '#171044'}/><path d="m252 194 13 13 25-28" stroke="#72F3FF" strokeWidth="10"/><path d="m153 255 117 37 117-37"/><path d="M214 255h112" stroke="#74EEFF" strokeWidth="6"/></g>
    case 'graph': return <g {...common}><path d="M205 142 270 220l84-94M205 142l149 84M270 220l19-100"/><circle cx="205" cy="142" r="19" fill={surface}/><circle cx="270" cy="220" r="23" fill={surface}/><circle cx="354" cy="126" r="19" fill={surface}/><circle cx="354" cy="226" r="19" fill={surface}/><circle cx="289" cy="120" r="17" fill={surface}/></g>
    case 'steps': return <g {...common}><rect x="189" y="112" width="155" height="43" rx="14" fill={surface}/><rect x="207" y="172" width="155" height="43" rx="14" fill={surface}/><rect x="225" y="232" width="155" height="43" rx="14" fill={surface}/><path d="m319 126 16 13-16 13m16 34 16 13-16 13m16 34 16 13-16 13"/></g>
    case 'chip': return <g {...common}><rect x="202" y="108" width="136" height="156" rx="20" fill={surface}/><rect x="235" y="145" width="70" height="82" rx="10"/><path d="M226 88v20m42-20v20m42-20v20m42-20v20m-126 156v20m42-20v20m42-20v20m42-20v20m-176-128h22m-22 42h22m-22 42h22m136-84h22m-22 42h22m-22 42h22"/></g>
    case 'stack': return <g {...common}><path d="m270 103 112 54-112 55-112-55 112-54Z" fill={surface}/><path d="m158 194 112 55 112-55M158 231l112 55 112-55"/></g>
    case 'java': return <g {...common}><path d="M226 174h99l-11 85h-77l-11-85Z" fill={surface}/><path d="M325 190h19a21 21 0 0 1 0 42h-25M250 145c-17-18 16-23 0-43m38 43c-17-18 16-23 0-43m-60 157h107"/></g>
    case 'layers': return <g {...common}><rect x="187" y="112" width="145" height="112" rx="18" fill={surface}/><path d="M215 143h88m-88 32h88m-88 31h58M208 242h145M225 271h112"/></g>
    case 'brain': return <g {...common}><path d="M270 117c-22-27-63-12-64 18-30-4-44 32-24 52-19 24 0 57 27 54 10 31 48 36 65 11 17 25 55 20 65-11 27 3 46-30 27-54 20-20 6-56-24-52-1-30-42-45-64-18-8 9-8 21-8 35v80" fill={surface}/><circle cx="238" cy="169" r="7" fill={extruded ? side : '#5CEBFF'}/><circle cx="303" cy="151" r="7" fill={extruded ? side : '#5CEBFF'}/><circle cx="231" cy="214" r="7" fill={extruded ? side : '#5CEBFF'}/><circle cx="311" cy="221" r="7" fill={extruded ? side : '#5CEBFF'}/></g>
    case 'flow': return <g {...common}><rect x="225" y="102" width="90" height="48" rx="20" fill={surface}/><path d="M270 150v28m0 0-68 34m68-34 68 34m-136 0v20m136-20v20"/><path d="M167 232h70v50h-70zm136 0h70v50h-70z" fill={surface}/></g>
    case 'browser': return <g {...common}><rect x="174" y="106" width="192" height="160" rx="18" fill={surface}/><path d="M174 148h192m-162-21h2m22 0h2m22 0h2"/><circle cx="270" cy="205" r="43"/><path d="M227 205h86m-43-43c20 23 20 63 0 86m0-86c-20 23-20 63 0 86"/></g>
    case 'chart': return <g {...common}><path d="M177 270V114m0 156h190"/><rect x="207" y="211" width="30" height="59" rx="7" fill={surface}/><rect x="257" y="173" width="30" height="97" rx="7" fill={surface}/><rect x="307" y="129" width="30" height="141" rx="7" fill={surface}/><path d="m205 187 47-35 46 8 53-52"/></g>
    case 'code': return <g {...common}><path d="m226 155-51 48 51 48m88-96 51 48-51 48m-22-121-47 146"/></g>
    case 'key': return <g {...common}><circle cx="226" cy="177" r="48" fill="#D6C2F2"/><circle cx="226" cy="177" r="17"/><path d="m263 210 98 98m-34-34 25-25m-47 3 25-25"/></g>
    case 'math': return <g fill={surface} stroke={common.stroke} strokeWidth={highlight ? 2.5 : 4}><text x="270" y="226" textAnchor="middle" fontSize="124" fontWeight="700" fontFamily="Arial, sans-serif">∑</text><path d="M179 269h182" strokeLinecap="round"/></g>
    case 'cloud': return <g {...common}><path d="M214 232h124a42 42 0 0 0 3-84 71 71 0 0 0-136 14 36 36 0 0 0 9 70Z" fill={surface}/><path d="M270 205v67m-24-24 24 24 24-24"/></g>
    case 'search': return <g {...common}><circle cx="249" cy="177" r="61" fill={surface}/><circle cx="249" cy="177" r="33"/><path d="m294 222 65 65m-139-92 20-24 17 15 24-30"/><circle cx="220" cy="213" r="6" fill={extruded ? side : '#5CEBFF'}/></g>
    case 'automata': return <g {...common}><circle cx="192" cy="194" r="33"/><circle cx="270" cy="127" r="33"/><circle cx="350" cy="194" r="33"/><circle cx="270" cy="261" r="33"/><path d="m216 173 30-26m48 0 32 26m0 42-32 25m-48 0-30-25m-24-31h155"/><path d="m332 183 15 11-15 11"/></g>
    default: return null
  }
}

export default function CourseCover({ courseId, eager = false }) {
  const image = images[courseId]
  const art = courseArt[courseId]
  return image
    ? <img className="course-cover" src={image} alt="" loading={eager ? 'eager' : 'lazy'} decoding="async" width="540" height="360"/>
    : art
      ? <svg className="course-cover" viewBox="0 0 540 360" role="img" aria-label={art.label}>
          <defs>
            <linearGradient id={`course-bg-${courseId}`} x1="35" y1="0" x2="510" y2="360" gradientUnits="userSpaceOnUse"><stop stopColor="#100B2D"/><stop offset=".52" stopColor="#21124D"/><stop offset="1" stopColor="#130D37"/></linearGradient>
            <linearGradient id={`course-aura-${courseId}`} x1="130" y1="75" x2="410" y2="300" gradientUnits="userSpaceOnUse"><stop stopColor="#50E8FF" stopOpacity=".22"/><stop offset=".55" stopColor="#9C4FFF" stopOpacity=".29"/><stop offset="1" stopColor="#F06BD2" stopOpacity=".2"/></linearGradient>
            <linearGradient id={`course-face-${courseId}`} x1="178" y1="100" x2="356" y2="288" gradientUnits="userSpaceOnUse"><stop stopColor="#75F7FF"/><stop offset=".22" stopColor="#199FFF"/><stop offset=".56" stopColor="#5847FF"/><stop offset=".82" stopColor="#B14CFF"/><stop offset="1" stopColor="#53DFFF"/></linearGradient>
            <linearGradient id={`course-side-${courseId}`} x1="180" y1="130" x2="369" y2="301" gradientUnits="userSpaceOnUse"><stop stopColor="#301071"/><stop offset=".48" stopColor="#22104F"/><stop offset="1" stopColor="#07598C"/></linearGradient>
            <linearGradient id={`course-platform-${courseId}`} x1="170" y1="245" x2="371" y2="304" gradientUnits="userSpaceOnUse"><stop stopColor="#57EFFF"/><stop offset=".34" stopColor="#4665FF"/><stop offset=".72" stopColor="#9F3EFF"/><stop offset="1" stopColor="#54E7FF"/></linearGradient>
            <filter id={`course-glow-${courseId}`} x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="6" result="blur"/><feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
          </defs>
          <rect width="540" height="360" rx="22" fill={`url(#course-bg-${courseId})`}/>
          <circle cx="270" cy="184" r="138" fill={`url(#course-aura-${courseId})`}/>
          <circle cx="270" cy="184" r="111" stroke={art.accent} strokeOpacity=".42" strokeWidth="2"/>
          <ellipse cx="270" cy="315" rx="155" ry="19" fill="#09071D" fillOpacity=".82"/>
          <path d="m145 265 125-43 125 43-125 45-125-45Z" fill={`url(#course-platform-${courseId})`} stroke="#9BEFFF" strokeWidth="3"/>
          <path d="M145 265v19l125 47v-21l-125-45Z" fill="#25105C" stroke="#8F48FF" strokeWidth="3"/>
          <path d="M395 265v19l-125 47v-21l125-45Z" fill="#171044" stroke="#43DFFF" strokeWidth="3"/>
          <path d="m173 265 97-33 97 33-97 35-97-35Z" fill="#171044" stroke="#58DFFF" strokeWidth="3"/>
          <path d="m190 265 80-27 80 27-80 29-80-29Z" fill="#392078" stroke="#9D66FF" strokeWidth="2"/>
          <g transform="translate(22 0) scale(.92 .92) translate(0 11)" opacity=".98"><CourseGlyph kind={art.kind} accent={art.accent} face={`url(#course-face-${courseId})`} side={`url(#course-side-${courseId})`} extruded/></g>
          <g transform="translate(22 0) scale(.92 .92)" filter={`url(#course-glow-${courseId})`}><CourseGlyph kind={art.kind} accent={art.accent} face={`url(#course-face-${courseId})`} side={`url(#course-side-${courseId})`}/></g>
          <g transform="translate(22 0) scale(.92 .92)" opacity=".22"><CourseGlyph kind={art.kind} accent={art.accent} face={`url(#course-face-${courseId})`} side={`url(#course-side-${courseId})`} highlight/></g>
        </svg>
      : <span className="course-cover cover-fallback" aria-hidden="true"><Icon name="book" size={42}/></span>
}

