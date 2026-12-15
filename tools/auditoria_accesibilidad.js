const { chromium } = require('playwright');
const fs = require('fs');
const AXE = fs.readFileSync('/tmp/ax/node_modules/axe-core/axe.min.js','utf8');
const PW = process.env.AQ_DEMO_PASSWORD;
async function run(browser, base, user, path, vistas, vp) {
  const ctx = await browser.newContext({viewport: vp, bypassCSP: true});
  const page = await ctx.newPage();
  await page.goto(base + path); await page.waitForTimeout(800);
  const res = [];
  const aud = async (nombre) => {
    await page.waitForTimeout(1500);
    await page.addScriptTag({content: AXE});
    const r = await page.evaluate(async () => await axe.run(document, {runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}}));
    res.push({vista:nombre, violaciones:r.violations.map(v=>({id:v.id,impacto:v.impact,n:v.nodes.length,ej:v.nodes[0].html.slice(0,140),ayuda:v.help}))});
  };
  await aud('login');
  await page.screenshot({path:'/tmp/axs/pre.png'}); await page.fill('input[type=email]', user);
  await page.fill('input[type=password]', PW);
  await page.keyboard.press('Enter');
  await page.waitForTimeout(2500);
  await aud('inicio');
  for (const v of vistas) {
    const el = page.locator(`a:has-text("${v}"), button:has-text("${v}")`).first();
    if (await el.count()) { await el.click().catch(()=>{}); await aud(v); }
  }
  await ctx.close();
  return res;
}
(async () => {
  const b = await chromium.launch();
  const base='http://127.0.0.1:8765';
  const out = {
    web_admin: await run(b, base, 'admin@aquaplants.demo', '/', ['Alertas','Dispositivos','Auditoría','Simulación','Estadísticas','Mi cuenta'], {width:1366,height:800}),
    movil_encargado: await run(b, base, 'encargado@aquaplants.demo', '/movil', ['Alertas','Cultivos','Más'], {width:390,height:800}),
    movil_cliente: await run(b, base, 'cliente@aquaplants.demo', '/movil', ['Alertas','Más','Mi cuenta'], {width:390,height:800}),
  };
  fs.writeFileSync('/tmp/axs/resultado.json', JSON.stringify(out,null,1));
  for (const [k,vs] of Object.entries(out)) for (const v of vs) {
    console.log(k, v.vista, v.violaciones.map(x=>`${x.id}(${x.impacto},${x.n})`).join(' ')||'OK');
  }
  await b.close();
})();
