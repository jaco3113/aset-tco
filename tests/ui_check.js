// Controlli dell'interfaccia nel browser (lista del 4/12: B5, B8, G2, G3). Lanciato da tests/test_ui.py.
const { chromium } = require("playwright");
const BASE = process.argv[2];
const FORBIDDEN = /(milestone|\bda fare\b)|\bM[1-7]\b|\bTODO\b|\besempio\b|d'esempio|\.ya?ml\b|\.py\b|\.json\b/i;
const out = { screens: {}, internal: [], errors: [], a11y: [], external: [] };

async function texts(page, name) {
  const t = await page.evaluate(() => document.body.innerText);
  out.screens[name] = t.length;
  const m = t.match(FORBIDDEN);
  if (m) out.internal.push(`${name}: «${m[0]}»`);
  // G3: immagini con testo alternativo, campi e pulsanti visibili con un nome, lingua della pagina
  const bad = await page.evaluate(() => {
    const visible = (el) => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
    const named = (el) => (el.getAttribute("aria-label") || el.getAttribute("title") || el.textContent || "").trim()
      || (el.id && document.querySelector(`label[for="${el.id}"]`)) || el.closest("label") || el.getAttribute("aria-labelledby");
    const out = [];
    if (document.documentElement.lang !== "it") out.push("lang");
    document.querySelectorAll("img").forEach((el) => { if (!el.hasAttribute("alt")) out.push(`img ${el.src.split("/").pop()}`); });
    document.querySelectorAll("button, input:not([type=hidden]), select, textarea").forEach((el) => {
      if (visible(el) && !named(el)) out.push(`${el.tagName.toLowerCase()}#${el.id || "?"}.${el.className}`);
    });
    return out;
  });
  bad.forEach((b) => out.a11y.push(`${name}: ${b}`));
}

async function clickChoice(page, label) {
  await page.click(`#question button.choice:text-is("${label}")`);
}

(async () => {
  const browser = await chromium.launch();
  // 1. Movimento ridotto: nessuna animazione parte (B5, G3)
  const rm = await browser.newPage({ viewport: { width: 1300, height: 900 } });
  await rm.emulateMedia({ reducedMotion: "reduce" });
  rm.on("pageerror", (e) => out.errors.push(e.message));
  await rm.goto(`${BASE}/intervista`);
  await rm.waitForTimeout(800);
  out.reduced_running = await rm.evaluate(() => document.getAnimations().filter((a) => a.playState === "running").length);
  await rm.close();

  const page = await browser.newPage({ viewport: { width: 1300, height: 900 } });
  page.on("pageerror", (e) => out.errors.push(e.message));
  page.on("console", (m) => m.type() === "error" && out.errors.push(m.text()));
  page.on("response", (r) => { if (r.status() >= 400) out.errors.push(`${r.status()} ${r.url()}`); });
  page.on("request", (r) => { const u = new URL(r.url()); if (!["127.0.0.1", "localhost"].includes(u.hostname)) out.external.push(r.url()); });
  // 16/12, fase 1: la risposta sulla gomma non deve mai uscire dalla pagina
  out.tyre_in_requests = 0;
  out.bias_in_requests = 0;   // 16/12, fase 2: anche le risposte dei giochi, del viaggio più lungo e della batteria
  // l'unica richiesta che porta le risposte dei giochi è quella dei divari, dopo il verdetto (fase 4): non conta qui
  page.on("request", (r) => { const d = r.url().endsWith("/api/interview/bias") ? "" : (r.postData() || "");
    if (d.includes("tyre")) out.tyre_in_requests++;
    if (/range_guess|bill_thermal|bill_electric|longest_|"reserve"|"bias"/.test(d)) out.bias_in_requests++; });
  await page.goto(`${BASE}/intervista`);
  await page.waitForTimeout(800);
  out.normal_running = await page.evaluate(() => document.getAnimations().filter((a) => a.playState === "running").length);
  out.volta_conf_visible = await page.isVisible("#volta-conf");
  await texts(page, "scommessa");
  out.bet_titles = await page.$$eval("#question h2", (els) => els.map((e) => e.textContent));
  out.tyre_options = await page.$$eval('#question button.choice[data-name="tyre_self_efficacy"]', (els) => els.map((e) => e.textContent));

  // 2. Tastiera: scommessa con Tab e Invio (G3)
  await page.focus('#question button.choice[data-name="ev_wins"]');
  await page.keyboard.press("Enter");
  out.keyboard_choice = await page.getAttribute('#question button.choice[data-name="ev_wins"]', "aria-pressed");
  await page.focus('#question button.choice[data-name="tyre_self_efficacy"]');
  await page.keyboard.press("Enter");
  await page.focus('#question button.choice[data-name="formulas"]');
  await page.keyboard.press("Enter");
  await page.focus("#next");
  await page.keyboard.press("Enter");
  await page.waitForTimeout(900);
  out.after_keyboard = await page.textContent("#question h2");
  out.suggested_bubble = await page.textContent("#bubble");
  await texts(page, "auto");

  // 16/12, fase 2: gioco «Indovina» dopo le auto, con i numeri nascosti; Indietro toglie le risposte date lì
  await page.click("#next"); await page.waitForTimeout(700);
  const bias = () => page.evaluate(() => JSON.parse(sessionStorage.getItem("p5_interview") || "{}").bias || {});
  out.guess = { titles: await page.$$eval("#question h2", (els) => els.map((e) => e.textContent)),
    side_hidden: await page.isHidden("#summary") && await page.isHidden(".chart-card"),
    game_card: await page.isVisible("#game-card") };
  await page.click("#next"); await page.waitForTimeout(300);
  out.guess.blocked = await page.isVisible("#error");
  await page.click('#question button.choice[data-name="range_guess"][data-value="5"]');
  await page.click('#question button.choice[data-name="bill_thermal"][data-value="1"]');
  await page.click('#question button.choice[data-name="bill_electric"][data-value="0"]');
  out.guess.saved = await bias();
  await texts(page, "indovina");
  await page.click("#next"); await page.waitForTimeout(700);
  await page.click("#back"); await page.waitForTimeout(700);
  out.guess.after_back = await bias();
  out.guess.step_after_back = await page.$eval("#question h2", (e) => e.textContent);
  await page.click('#question button.choice[data-name="range_guess"][data-value="5"]');
  await page.click('#question button.choice[data-name="bill_thermal"][data-value="1"]');
  await page.click('#question button.choice[data-name="bill_electric"][data-value="0"]');

  // 3. Settimana guidata (B8)
  await page.click("#next"); await page.waitForTimeout(900);
  // 16/12, fase 2: viaggio più lungo dentro la domanda dei km, solo km e volte l'anno
  await page.fill("#longest-km", "450"); await page.dispatchEvent("#longest-km", "change");
  await page.fill("#longest-times", "2"); await page.dispatchEvent("#longest-times", "change");
  out.longest = await bias();
  out.progress_bubble = await page.textContent("#progress-bubble");
  out.km_conf = await page.textContent("#volta-conf-pct");
  out.ready_hidden_at_km = await page.isHidden("#ready");
  // Richiesta dell'8/12, punto 2: il valore del selettore è quello che entra nel calcolo (adt_km)
  const kmResp = page.waitForResponse((r) => r.url().endsWith("/api/interview") && r.request().postDataJSON().answers.km === 23500);
  await page.$eval("#km-exact", (el) => { el.value = "23500"; el.dispatchEvent(new Event("input", { bubbles: true })); });
  const kmJson = await (await kmResp).json();
  out.km_slider = { shown: await page.textContent("#km-out"), sent: 23500, used: kmJson.summary.km,
    thumb_px: await page.$eval("#km-exact", (el) => el.getBoundingClientRect().height),
    marks: (await page.$$(".km-mark")).length };
  out.conf_how = await page.$eval(".conf-how-body", (el) => el.textContent);
  out.conf_sentence = await page.textContent("#volta-conf-sentence");
  await page.click('[data-mode="guided"]'); await page.waitForTimeout(900);
  out.week_rows = (await page.$$("#trips .trip")).length;
  out.week_days = (await page.$$("#trips .day")).length;
  await clickChoice(page, "Forse: allarga i km"); await page.waitForTimeout(900);
  out.week_extra = await page.textContent("#chart-extra");
  await texts(page, "settimana");
  // C5: Guidata → Veloce → Guidata non perde la settimana (aggiungo un viaggio lungo e torno)
  const longBefore = (await page.$$("#long-trips .trip")).length;
  await page.click("#add-long"); await page.waitForTimeout(500);
  await page.click('[data-mode="fast"]'); await page.waitForTimeout(700);
  await page.click('[data-mode="guided"]'); await page.waitForTimeout(700);
  out.long_trips_kept = (await page.$$("#long-trips .trip")).length === longBefore + 1;

  // 4. Resto della spina e verdetto
  await page.click("#next"); await page.waitForTimeout(700);          // parcheggio (strade saltate)
  out.after_week = await page.textContent("#question h2");
  await clickChoice(page, "Box o posto auto privato"); await page.click("#next"); await page.waitForTimeout(700);
  await page.click('#question button.choice.unknown'); await page.click("#next"); await page.waitForTimeout(700);
  await clickChoice(page, "5 anni"); await texts(page, "anni");
  await page.click("#next"); await page.waitForTimeout(1200);
  // 16/12, fase 2: la domanda sulla batteria arriva sempre dopo gli anni
  out.battery_h2 = await page.textContent("#question h2");
  await clickChoice(page, "Al 20%"); await texts(page, "batteria");
  out.battery = (await bias()).reserve;
  out.longest_kept = await bias();
  await page.click("#next"); await page.waitForTimeout(1200);
  out.adaptive_screens = 0;
  for (let i = 0; i < 4 && !(await page.textContent("#question h2")).includes("Ribalta"); i++) {
    const unknown = await page.$("#question button.choice.unknown");
    if (unknown) await unknown.click();
    await texts(page, `dettagli ${i + 1}`);
    out.adaptive_screens++;
    if (!(await page.isHidden("#ready"))) { out.ready_seen = true; await page.click("#ready-go"); await page.waitForTimeout(1200); break; }
    await page.click("#next"); await page.waitForTimeout(1200);
  }
  out.verdict_h2 = await page.textContent("#question h2");
  await texts(page, "verdetto");
  await page.click("#next"); await page.waitForTimeout(1200);
  await texts(page, "finale");

  out.expert_link = await page.getAttribute("#expert-calc", "href");
  // 16/12, fase 1: la landing ha solo Volta e un pulsante
  await page.goto(`${BASE}/`); await page.waitForTimeout(600);
  out.landing = await page.evaluate(() => {
    const first = document.querySelector(".landing");   // la prima schermata
    return {
      buttons: [...first.querySelectorAll("a, button")].map((e) => [e.textContent.trim(), e.getAttribute("href")]),
      nav: first.querySelectorAll("nav, ul, ol").length,
      paragraphs: first.querySelectorAll("p").length,
      volta: !!first.querySelector('img[src*="volta"]'),
      fills_screen: first.getBoundingClientRect().height >= window.innerHeight - 1,
      sections: [...document.querySelectorAll(".land-nav a[href^='#']")].map((a) => !!document.querySelector(a.getAttribute("href"))),
    };
  });
  await page.fill("#play-km", "90"); await page.dispatchEvent("#play-km", "input");
  out.landing.play_high = await page.textContent("#play-say");
  await page.fill("#play-km", "5"); await page.dispatchEvent("#play-km", "input");
  out.landing.play_low = await page.textContent("#play-say");
  await page.screenshot({ path: require("path").join(require("os").tmpdir(), "p5_landing.png") });
  for (const path of ["/", "/esperto", "/metodologia", "/come-e-calcolato", "/motore"]) {
    await page.goto(`${BASE}${path}`); await page.waitForTimeout(1500);
    await texts(page, path);
    if (path === "/" || path === "/esperto") out[`calc_visible${path}`] = await page.isVisible("#calcolatore");
    if (path === "/come-e-calcolato") {
      out.katex = await page.$$eval(".formula .katex", (els) => els.length);
      out.katex_errors = await page.$$eval(".katex-error", (els) => els.length);
      out.symbol_rows = await page.$$eval(".symbols tbody tr", (els) => els.length);
    }
  }
  // 16/12, fase 4: moduli sulle stime e seconda stima nella pagina «Come è stato calcolato» (stessa sessione)
  await page.goto(`${BASE}/come-e-calcolato`); await page.waitForTimeout(1800);
  await page.$eval("#bias-section", (el) => el.scrollIntoView());
  await page.waitForTimeout(1200);
  out.bias_page = {
    visible: await page.isVisible("#bias-section"),
    range: (await page.isVisible("#bias-range")) ? await page.textContent("#bias-range .play .bias-say") : null,
    costs: (await page.isVisible("#bias-costs")) ? await page.textContent("#bias-costs .play .bias-say") : null,
    dots: await page.$$eval(".trip-dots.calc i", (els) => els.length),
    guess_dots: await page.$$eval(".trip-dots.guess i.in", (els) => els.length),
    hooks: await page.$$eval("#bias-section .bias-step.hook .bias-say", (els) => els.map((e) => e.textContent)),
    steps: await page.$$eval("#bias-range .bias-step", (els) => els.map((e) => e.className.replace("bias-step ", "").split(" ")[0])),
    whiskers: await page.$$eval("#bias-costs .whisker", (els) => els.length),
    guess_lines: await page.$$eval("#bias-costs .guess-line", (els) => els.length),
    second: await page.$$eval("#bias-second h3", (els) => els.map((e) => e.textContent)),
  };
  await page.screenshot({ path: require("path").join(require("os").tmpdir(), "p5_bias_modules.png") });
  await page.click('#bias-second .choice[data-name="range_guess"][data-value="8"]');
  await page.click('#bias-second .choice[data-name="bill_thermal"][data-value="2"]');
  await page.click('#bias-second .choice[data-name="bill_electric"][data-value="1"]');
  out.bias_page.saved = await page.evaluate(() => (JSON.parse(sessionStorage.getItem("p5_interview")) || {}).bias);
  out.bias_page.done = await page.isVisible("#second-done");
  await texts(page, "stime");

  // Telefono: il selettore dei km resta leggibile e la pagina non scorre di lato
  const phone = await browser.newPage({ viewport: { width: 375, height: 740 } });
  await phone.goto(`${BASE}/intervista`); await phone.waitForTimeout(700);
  await phone.click('#question button.choice[data-name="ev_wins"]');
  await phone.click("#next"); await phone.waitForTimeout(700);
  await phone.click("#next"); await phone.waitForTimeout(700);
  for (const b of await phone.$$("#question button.choice.unknown")) await b.click();   // gioco «Indovina»
  await phone.screenshot({ path: require("path").join(require("os").tmpdir(), "p5_guess_phone.png"), fullPage: true });
  await phone.click("#next"); await phone.waitForTimeout(900);
  out.phone = await phone.evaluate(() => ({ overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
    value_px: parseFloat(getComputedStyle(document.getElementById("km-out")).fontSize),
    labels_overlap: (() => { const r = [...document.querySelectorAll(".km-scale > span")].map((e) => e.getBoundingClientRect());
      return r.some((a, i) => r.some((b, j) => i < j && a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom)); })() }));
  await phone.screenshot({ path: require("path").join(require("os").tmpdir(), "p5_km_phone.png") });
  await phone.close();
  await browser.close();
  console.log(JSON.stringify(out));
})().catch((e) => { console.log(JSON.stringify({ fatal: e.message, ...out })); process.exit(0); });
