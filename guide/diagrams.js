const diagrams = document.querySelectorAll('pre.mermaid');
if (diagrams.length) {
  import('https://cdn.jsdelivr.net/npm/mermaid@11.12.2/dist/mermaid.esm.min.mjs')
    .then(({default: mermaid}) => {
      mermaid.initialize({startOnLoad: false, securityLevel: 'strict', theme: 'dark'});
      return mermaid.run({nodes: diagrams});
    })
    .catch(error => console.warn('Workflow diagrams remain available as text.', error));
}

const search = document.querySelector('#chapter-search');
if (search) {
  const cards = [...document.querySelectorAll('.cards a')];
  const groups = [...document.querySelectorAll('aside details')];
  const expanded = new Map(groups.map(group => [group, group.open]));
  const empty = document.querySelector('#search-empty');
  search.closest('label').hidden = false;
  search.addEventListener('input', () => {
    const query = search.value.trim().toLowerCase();
    const matches = link => link.textContent.toLowerCase().includes(query);
    for (const card of cards) card.hidden = !matches(card);
    for (const group of groups) {
      const links = [...group.querySelectorAll('a')];
      for (const link of links) link.hidden = !matches(link);
      group.hidden = Boolean(query) && links.every(link => link.hidden);
      group.open = query ? !group.hidden : expanded.get(group);
    }
    if (empty) empty.hidden = cards.some(card => !card.hidden);
  });
}