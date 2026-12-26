export const algorithmNames = ['Binary search', 'Linear search', 'Bubble sort', 'Selection sort', 'Insertion sort', 'Stack', 'Queue', 'Tree traversal', 'Graph traversal']

export function runAlgorithm(name, values, target) {
  const steps = []
  const data = [...values]
  if (name === 'Binary search' || name === 'Linear search') {
    const ordered = name === 'Binary search' ? [...data].sort((a, b) => a - b) : data
    if (name === 'Binary search') steps.push(`Sort the values first: ${ordered.join(', ')}.`)
    if (name === 'Binary search') {
      let low = 0
      let high = ordered.length - 1
      while (low <= high) {
        const middle = Math.floor((low + high) / 2)
        steps.push(`Check the middle value ${ordered[middle]} at index ${middle}.`)
        if (ordered[middle] === target) { steps.push(`Found ${target} at index ${middle}.`); break }
        if (ordered[middle] < target) { low = middle + 1; steps.push(`Keep the right half, from index ${low} to ${high}.`) }
        else { high = middle - 1; steps.push(`Keep the left half, from index ${low} to ${high}.`) }
      }
      if (low > high) steps.push(`${target} is not in the list.`)
    } else {
      let found = false
      ordered.forEach((value, index) => {
        if (!found) {
          steps.push(`Compare ${value} at index ${index} with ${target}.`)
          if (value === target) { steps.push(`Found ${target} at index ${index}.`); found = true }
        }
      })
      if (!found) steps.push(`${target} is not in the list.`)
    }
    return steps
  }
  if (name === 'Bubble sort') {
    for (let end = data.length - 1; end > 0; end--) for (let i = 0; i < end; i++) {
      steps.push(`Compare ${data[i]} and ${data[i + 1]}.`)
      if (data[i] > data[i + 1]) {
        ;[data[i], data[i + 1]] = [data[i + 1], data[i]]
        steps.push(`Swap them: ${data.join(', ')}.`)
      }
    }
    steps.push(`Sorted result: ${data.join(', ')}.`)
    return steps
  }
  if (name === 'Selection sort') {
    for (let start = 0; start < data.length - 1; start++) {
      let smallest = start
      for (let i = start + 1; i < data.length; i++) {
        steps.push(`Compare ${data[i]} with the current smallest value ${data[smallest]}.`)
        if (data[i] < data[smallest]) smallest = i
      }
      ;[data[start], data[smallest]] = [data[smallest], data[start]]
      steps.push(`Place ${data[start]} at position ${start + 1}: ${data.join(', ')}.`)
    }
    steps.push(`Sorted result: ${data.join(', ')}.`)
    return steps
  }
  if (name === 'Insertion sort') {
    for (let i = 1; i < data.length; i++) {
      const value = data[i]
      let j = i - 1
      steps.push(`Insert ${value} into the sorted section.`)
      while (j >= 0 && data[j] > value) { data[j + 1] = data[j]; j-- }
      data[j + 1] = value
      steps.push(`Current list: ${data.join(', ')}.`)
    }
    steps.push(`Sorted result: ${data.join(', ')}.`)
    return steps
  }
  if (name === 'Stack') return [
    'Start with an empty stack.', 'Push 7 onto the stack.', 'Push 3 onto the stack.',
    'Peek: 3 is the top item.', 'Pop removes 3. The stack is [7].',
  ]
  if (name === 'Queue') return [
    'Start with an empty queue.', 'Enqueue 7 at the back.', 'Enqueue 3 at the back.',
    'Dequeue removes 7 from the front. The queue is [3].', 'Enqueue 9 at the back. The queue is [3, 9].',
  ]
  if (name === 'Tree traversal') return [
    'Visit the root node A.', 'Visit A’s left child B.', 'Visit A’s right child C.',
    'Visit B’s children D and E.', 'Breadth-first order: A, B, C, D, E.',
  ]
  if (name === 'Graph traversal') return [
    'Start at vertex A and mark it visited.', 'Visit A’s neighbour B.', 'Visit A’s next neighbour C.',
    'Visit the unvisited neighbour D from B.', 'Breadth-first order: A, B, C, D.',
  ]
  throw new Error('Choose a supported algorithm.')
}
