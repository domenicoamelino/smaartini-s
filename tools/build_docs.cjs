// Build the public documentation from an explicit Markdown chapter list.
const { execFileSync } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const { marked } = require('../assets/vendor/marked.umd.js');

const root = path.resolve(__dirname, '..');
const site = process.argv[2] && path.resolve(process.argv[2]);
if (!site || !fs.existsSync(path.join(site, '.nojekyll'))) {
  throw new Error('Build the roadmap artifact first, then pass its output directory.');
}
const publicChapters = [
  ['deploy', 'DEPLOY.md', 'Deploy SMARTINI’s', 'Set up Linux locally or over SSH, connect Open WebUI and verify your first two jobs.'],
  ['coding', 'CODING.md', 'Connect Local Coding Desk', 'Optional agent orchestration, owner approvals and progress.'],
  ['web-check', 'WEB-CHECK.md', 'Web Check', 'Review when and how to allow online research.'],
  ['getting-started', 'GETTING-STARTED.md', 'Getting started', 'Upload, review and approve your first recap.'],
  ['about', 'ABOUT.md', 'About SMARTINI’s', 'Learn what SMARTINI’s does and where the project started.'],
  ['audio-pipeline', 'AUDIO-PIPELINE-AND-TRAFFIC-CONTROL.md', 'Audio pipeline and Traffic Control', 'Follow the recording from upload to approved knowledge, including cancellation checkpoints.'],
  ['recording-to-knowledge', 'USAGE-FLOW.md', 'From recording to knowledge', 'Follow the practical workflow for uploading, reviewing and approving a recap.'],
];

const git = args => execFileSync('git', args, {cwd:root, encoding:'utf8', maxBuffer:16*1024*1024});
const publicSources = new Map(publicChapters.map(row => ['docs/'+row[1], row]));
const files = JSON.parse(fs.readFileSync(path.join(root, 'guide/public-chapters.json'), 'utf8'));
if (new Set(files).size !== files.length || files.some(file => !/^(?:[\w.-]+\/)*[\w.-]+\.md$/.test(file) || file.split('/').includes('..'))) {
  throw new Error('Public chapter paths must be unique repository-relative Markdown paths.');
}
const chapters = files.map(file => {
  const known = publicSources.get(file);
  const raw = fs.readFileSync(path.join(root,file),'utf8');
  const title = raw.match(/^# +(.+)$/m)?.[1]?.trim() || path.basename(file,'.md').replaceAll('-',' ');
  const slug = known?.[0] || 'chapter-' + Buffer.from(file).toString('hex');
  const group = /DEPLOY|CODING|WEB-CHECK|GETTING-STARTED|README|ABOUT|INSTALL|PREREQUISITES|TUTORIAL/.test(path.basename(file)) ?
    'Getting started' : /USAGE|RECAP|TRAFFIC|NOTES|DASHBOARD|TEXT|MEETING-INTELLIGENCE/.test(file) ?
    'Using SMARTINI’s' : /ARCHITECTURE|CONFIGURATION|DEVELOPMENT|CI-CD|OPERATIONS|RECOVERY|KNOWLEDGE/.test(file) ?
    'Technical reference' : 'Project records';
  return [slug,file,known?.[2] || title,known?.[3] || file,group];
});
const summaries = JSON.parse(fs.readFileSync(path.join(root,'guide/commit-notes.json'),'utf8'));
const commits = git(['log','--format=%H%x09%cs%x09%s','HEAD']).trim().split('\n').map(line => line.split('\t'));
const guide = path.join(site, 'guide');
fs.mkdirSync(guide);
fs.copyFileSync(path.join(root, 'assets/brand/smartinis-logo.png'), path.join(guide, 'smartinis-logo.png'));
for (const name of ['guide.css', 'diagrams.js']) {
  fs.copyFileSync(path.join(root, 'guide', name), path.join(guide, name));
}
const escape = text => String(text).replace(/[&<>"']/g, c => ({
  '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;',
})[c]);
const sourceBase = 'https://github.com/domenicoamelino/smaartini-s/blob/main/';

const groups = [...new Set(chapters.map(row => row[4]))];
const nav = active => groups.map(group => {
  const items = chapters.filter(row => row[4] === group);
  const open = items.some(row => row[0] === active) || (!active && group === 'Getting started');
  return `<details${open ? ' open' : ''}><summary>${escape(group)}</summary>
    ${items.map(([slug,,title]) => `<a href="${slug}.html"${active === slug ? ' aria-current="page"' : ''}>${escape(title)}</a>`).join('')}</details>`;
}).join('') + '<a href="commit-history.html">Commit changelog</a>';
function page(title, content, active = '') {
  return `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>${escape(title)} · SMARTINI’s</title><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;600;700&amp;family=IBM+Plex+Mono:wght@500&amp;display=swap"><link rel="stylesheet" href="guide.css">
<script defer src="diagrams.js"></script></head>
<body><a class="skip" href="#content">Skip to content</a>
<header><div class="shell masthead"><a class="brand" href="index.html"><img src="smartinis-logo.png" alt=""> SMARTINI’s</a>
<nav aria-label="Site"><a href="index.html">Documentation</a><a href="commit-history.html">Changelog</a><a href="../index.html">Roadmap</a><a class="header-action" href="getting-started.html">Getting started</a></nav></div></header>
<div class="shell layout"><aside><nav aria-label="Chapters"><label class="chapter-search" hidden>Find a chapter<input type="search" id="chapter-search" placeholder="Search chapters" autocomplete="off"></label>${nav(active)}</nav></aside>
<main id="content">${content}</main></div></body></html>`;
}

for (const [index, [slug, filename, title]] of chapters.entries()) {
  const markdown = fs.readFileSync(path.join(root, filename), 'utf8');
  if (/\.ts\.net|\b100\.\d+\.\d+\.\d+|-----BEGIN .*PRIVATE KEY|\/home\/[^\s]+/i.test(markdown)) {
    throw new Error('Potential private runtime information in ' + filename);
  }
  const toc = [];
  const used = new Set();
  const renderer = new marked.Renderer();
  renderer.html = ({text}) => escape(text);
  renderer.heading = function ({tokens, depth}) {
    if (depth === 1) return '';
    const text = this.parser.parseInline(tokens, this.parser.textRenderer);
    const stem = text.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'section';
    let id = stem;
    for (let n = 2; used.has(id); n++) id = stem + '-' + n;
    used.add(id);
    if (depth === 2) toc.push([id, text]);
    return `<h${depth} id="${id}">${this.parser.parseInline(tokens)}</h${depth}>`;
  };
  renderer.code = function (token) {
    if (token.lang === 'mermaid') {
      return `<figure class="diagram"><pre class="mermaid" aria-label="Workflow diagram">${escape(token.text)}</pre></figure>`;
    }
    return marked.Renderer.prototype.code.call(this, token);
  };
  renderer.image = ({text}) => escape(text);
  renderer.link = function (token) {
    const { href } = token;
    const label = this.parser.parseInline(token.tokens);
    const [target, fragment] = href.split('#', 2);
    const resolved = path.posix.normalize(path.posix.join(path.posix.dirname(filename), decodeURI(target)));
    const chapter = chapters.find(row => row[1].toLowerCase() === resolved.toLowerCase());
    let url = '#';
    if (chapter) url = chapter[0] + '.html' + (fragment ? '#' + fragment : '');
    else if (href.startsWith('#') || /^https?:\/\//i.test(href)) url = href;
    else if (/^(?:\.\.\/)?[a-z0-9][a-z0-9/_.-]*$/i.test(target) && !target.includes('/../')) {
      url = sourceBase + (target.startsWith('../') ? target.slice(3) : path.posix.join(path.posix.dirname(filename),target));
    }
    return `<a href="${escape(url)}">${label}</a>`;
  };
  const body = marked.parse(markdown, {renderer});
  const contents = toc.length ? `<nav class="contents" aria-label="On this page"><strong>On this page</strong>
  <ul>${toc.map(([id,text]) => `<li><a href="#${id}">${escape(text)}</a></li>`).join('')}</ul></nav>` : '';
  const adjacent = [chapters[index-1], chapters[index+1]].map((row, i) => row ?
    `<a href="${row[0]}.html"><small>${i ? 'Next chapter' : 'Previous chapter'}</small>${escape(row[2])}</a>` : '').join('');
  fs.writeFileSync(path.join(guide, slug+'.html'), page(title,
    `<article><nav class="crumb" aria-label="Breadcrumb"><a href="index.html">Documentation</a> / ${escape(chapters[index][4])}</nav><h1>${escape(title)}</h1>${contents}${body}</article><nav class="adjacent" aria-label="Continue reading">${adjacent}</nav>`, slug));
}

const history = commits.map(([hash,date,subject]) => {
  const note = summaries[hash.slice(0,7)] || summaries[subject];
  return `<section class="commit"><time datetime="${date}">${date}</time><h2>${escape(note || 'Repository update')}</h2>
    <a href="https://github.com/domenicoamelino/smaartini-s/commit/${hash}">View commit ${hash.slice(0,7)}</a></section>`;
}).join('');
fs.writeFileSync(path.join(guide,'commit-history.html'),page('Commit changelog',
  '<article><h1>Commit changelog</h1><p>Changes in Git history, newest first. Each entry links to its commit.</p>'+history+'</article>'));
fs.writeFileSync(path.join(guide, 'index.html'), page('Documentation',
  `<section class="hero"><h1>SMARTINI’s<br><em>Documentation</em></h1>
    <p>Deploy a private assistant. Review audio and text, build a knowledge collection and optionally connect a coding team.</p>
    <a class="primary" href="deploy.html">Deploy locally or over SSH</a> <a href="getting-started.html">First recording</a> · <a href="coding.html">Coding agents</a></section>
    <section aria-label="Documentation chapters" class="cards">
    ${chapters.map(([slug,,title,description]) => `<a href="${slug}.html"><h2>${escape(title)} <span aria-hidden="true">↗</span></h2><p>${escape(description)}</p></a>`).join('')}
    <p id="search-empty" hidden role="status">No chapters match your search.</p></section>`));
console.log(`Built ${chapters.length} Markdown chapters and ${commits.length} commit entries.`);
