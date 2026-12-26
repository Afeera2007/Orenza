import { useId } from 'react'

export default function DiagramGraph({ graph, svg, scale, selected, onSelect, semantic = false }) {
  const marker = useId().replace(/:/g, '')
  const width = 720
  const radial = graph.format === 'Mind map'
  const layers = graph.format === 'Layers'
  const flowchart = semantic && graph.format === 'Flowchart'
  const relationships = semantic && graph.format === 'Entity relationships'
  const height = radial ? 480 : relationships && graph.nodes.length === 3 ? 230 :
    85 * Math.ceil(graph.nodes.length / (layers || flowchart ? 1 : 3)) + 60
  const positions = graph.nodes.map((_, index) => {
    if (!radial) return layers || flowchart ? [360, 61 + index * 85] :
      relationships && graph.nodes.length === 3 ? [[135, 65], [360, 150], [585, 65]][index] :
      relationships && index < 2 ? [215 + index * 290, 65] :
      [126 + index % 3 * 230, 61 + Math.floor(index / 3) * 85]
    if (!index) return [360, 240]
    const angle = 2 * Math.PI * (index - 1) / (graph.nodes.length - 1) - Math.PI / 2
    return [360 + 257 * Math.cos(angle), 240 + 183 * Math.sin(angle)]
  })
  const boxWidth = layers || flowchart ? 390 : radial ? 130 : 176
  return <svg ref={svg} xmlns="http://www.w3.org/2000/svg" width={Math.round(width * scale)} height={Math.round(height * scale)}
    viewBox={`0 0 ${width} ${height}`} aria-label={graph.format}>
    <defs><marker id={marker} viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0L8 4 0 8z" fill="#a294d4"/></marker></defs>
    <rect width={width} height={height} fill="#10142c"/>
    {graph.edges.map(([left, right], index) => {
      const [x1, y1] = positions[left]
      const [x2, y2] = positions[right]
      const cut = Math.min(.7, 1 / Math.max(Math.abs(x2 - x1) / (boxWidth / 2 + 5), Math.abs(y2 - y1) / 30, 1))
      return <line key={index} x1={x1} y1={y1} x2={x2 - cut * (x2 - x1)} y2={y2 - cut * (y2 - y1)}
        stroke="#a294d4" strokeWidth="2" markerEnd={`url(#${marker})`}/>
    })}
    {graph.nodes.map(({ label }, index) => {
      const [x, y] = positions[index]
      return <g key={index} role="button" tabIndex={0} aria-label={label} aria-pressed={selected === index}
        onClick={() => onSelect(index)} onKeyDown={event => {
          if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); onSelect(index) }
        }}><rect x={x - boxWidth / 2} y={y - 25} width={boxWidth} height="50" rx="12" fill={index === selected ? '#57329c' : '#26244e'} stroke="#a98ce7"/>
        <text x={x} y={y + 5} textAnchor="middle" fontFamily="Arial, sans-serif" fontSize="13" fill="#fff">{label.length > (radial ? 17 : 23) ? label.slice(0, radial ? 16 : 22) + '…' : label}</text></g>
    })}
  </svg>
}
