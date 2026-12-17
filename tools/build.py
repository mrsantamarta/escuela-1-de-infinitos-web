#!/usr/bin/env python3
"""Convierte project/Main.dc.html (lienzo) en una web estática: site/index.html."""
import re, sys, pathlib

SRC = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else '/home/user/esc/project')
OUT = pathlib.Path(__file__).parent / 'site'

main = (SRC / 'Main.dc.html').read_text()

def comp(name):
    t = (SRC / f'{name}.dc.html').read_text()
    a = t.index('</helmet>') + len('</helmet>')
    b = t.index('</x-dc>')
    return t[a:b].strip()

COMPS = {n: comp(n) for n in ('Elefante', 'Sello')}

def inline_import(m):
    tag = m.group(0)
    name = re.search(r'name="([^"]+)"', tag).group(1)
    size = re.search(r'\bsize="([^"]+)"', tag).group(1)
    color = re.search(r'\bcolor="([^"]+)"', tag).group(1)
    return COMPS[name].replace('{{size}}', size).replace('{{color}}', color)

helmet = main[main.index('<helmet>') + 8:main.index('</helmet>')]
helmet = re.sub(r'<link rel="preconnect"[^>]*>\s*', '', helmet)
helmet = re.sub(r'<link href="https://fonts.googleapis.com[^>]*>', '<link rel="stylesheet" href="fonts/fonts.css">', helmet)
if 'googleapis' in helmet: sys.exit('quedan fuentes de Google')
body = main[main.index('</helmet>') + 9:main.index('</x-dc>')]
script = main[main.index('class Component'):main.rindex('</script>')]

body = re.sub(r'<dc-import[^>]*></dc-import>', inline_import, body)
body = body.replace('<a href="#" style="color: #BADDF9">Términos</a> · <a href="#" style="color: #BADDF9">Privacidad</a>', '<a href="legal.html#aviso" style="color: #BADDF9">Aviso legal</a> · <a href="legal.html#condiciones" style="color: #BADDF9">Condiciones</a> · <a href="legal.html#privacidad" style="color: #BADDF9">Privacidad</a> · <a href="legal.html#cookies" style="color: #BADDF9">Cookies</a>')
body = body.replace('{{impacto}}', "'Anton', sans-serif")

ASSETS = {
    '/_blob/3fac1a20f202c7533af34e988bcb716e': 'img/logo.png',
    '/_blob/eb774575de99d72d416c721d36f6561f': 'img/elefante-oveja.webp',
    '/_blob/a28c6e5256bfbe8f8e5d1d52dd8d8af3': 'img/kate.webp',
    '/_blob/6b59a3e61e36962bec630d42246f9b2e': 'img/maria.webp',
}
for k, v in ASSETS.items():
    body = body.replace(k, v)
left = re.findall(r'/_blob/[a-f0-9]+', body)
if left:
    sys.exit(f'Faltan imágenes: {sorted(set(left))}')

# sc-for -> <template data-for="lista" data-as="x">
body = re.sub(r'<sc-for list="\{\{(\w+)\}\}" as="(\w+)"[^>]*>', r'<template data-for="\1" data-as="\2">', body)
body = body.replace('</sc-for>', '</template>')
# onClick="{{x}}" -> data-click="x"
body = re.sub(r'onClick="\{\{([\w.]+)\}\}"', r'data-click="\1"', body)

RUNTIME = r'''
class DCLogic { constructor(props){ this.props = props || {}; this.state = {}; } setState(p){ Object.assign(this.state, p); render(); } }
__SCRIPT__
const app = new Component({});
const get = (scope, path) => path.split('.').reduce((o, k) => (o == null ? o : o[k]), scope);
const fill = (str, scope) => str.replace(/\{\{([\w.]+)\}\}/g, (_, p) => { const v = get(scope, p); return v == null ? '' : v; });
const bindings = [];
function collect(root, isFor){
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT);
  const fors = [];
  let n = walker.currentNode;
  while (n) {
    if (n.nodeType === 1 && n.tagName === 'TEMPLATE' && n.dataset.for) { fors.push(n); }
    else if (n.nodeType === 3 && n.nodeValue.includes('{{')) bindings.push({ kind: 'text', node: n, tpl: n.nodeValue });
    else if (n.nodeType === 1) {
      for (const a of Array.from(n.attributes)) if (a.value.includes('{{')) bindings.push({ kind: 'attr', node: n, name: a.name, tpl: a.value });
      if (n.dataset.click) bindings.push({ kind: 'click', node: n, path: n.dataset.click });
    }
    n = walker.nextNode();
  }
  return fors;
}
let fors = [];
function render(){
  const vals = app.renderVals();
  for (const b of bindings) {
    if (b.kind === 'text') b.node.nodeValue = fill(b.tpl, vals);
    else if (b.kind === 'attr') b.node.setAttribute(b.name, fill(b.tpl, vals));
    else if (b.kind === 'click') b.node.onclick = get(vals, b.path);
  }
  for (const f of fors) {
    const list = get(vals, f.tpl.dataset.for) || [];
    if (f.items.length !== list.length) {
      f.items.forEach(it => it.els.forEach(el => el.remove()));
      f.items = list.map(() => {
        const frag = f.tpl.content.cloneNode(true);
        const els = Array.from(frag.childNodes);
        const bs = [];
        const walker = document.createTreeWalker(frag, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT);
        let n = walker.currentNode;
        while (n) {
          if (n.nodeType === 3 && n.nodeValue.includes('{{')) bs.push({ kind: 'text', node: n, tpl: n.nodeValue });
          else if (n.nodeType === 1) {
            for (const a of Array.from(n.attributes)) if (a.value.includes('{{')) bs.push({ kind: 'attr', node: n, name: a.name, tpl: a.value });
            if (n.dataset.click) bs.push({ kind: 'click', node: n, path: n.dataset.click });
          }
          n = walker.nextNode();
        }
        f.tpl.parentNode.insertBefore(frag, f.tpl);
        return { els, bs };
      });
    }
    list.forEach((item, i) => {
      const scope = Object.assign({}, vals, { [f.tpl.dataset.as]: item });
      for (const b of f.items[i].bs) {
        if (b.kind === 'text') b.node.nodeValue = fill(b.tpl, scope);
        else if (b.kind === 'attr') b.node.setAttribute(b.name, fill(b.tpl, scope));
        else if (b.kind === 'click') b.node.onclick = get(scope, b.path);
      }
    });
  }
}
fors = collect(document.getElementById('app')).map(t => ({ tpl: t, items: [] }));
render();
'''.replace('__SCRIPT__', script)

html = f'''<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Escuela 1 de Infinitos · Kate Hoyos y María Santamarta</title>
<meta name="description" content="Convierte lo que has vivido en un programa online o híbrido con tu sello. Edición fundadora: empezamos el 19 de enero de 2027.">
<meta property="og:title" content="Eres un elefante disfrazado de oveja · Escuela 1 de Infinitos">
<meta property="og:description" content="Convierte lo que has vivido en un programa online o híbrido con tu sello.">
<meta property="og:image" content="https://mrsantamarta.github.io/escuela-1-de-infinitos-web/img/og.jpg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="1200">
<meta property="og:type" content="website">
<meta name="twitter:card" content="summary">
<link rel="icon" href="img/logo.png">
{helmet.strip()}
<style>html{{scroll-behavior:smooth}}</style>
</head>
<body>
<div id="app">
{body.strip()}
</div>
<script>
{RUNTIME.strip()}
</script>
</body>
</html>
'''
OUT.mkdir(exist_ok=True)
(OUT / 'index.html').write_text(html)
print('ok', len(html))
