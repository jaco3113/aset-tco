// File del 16/12, fase 4: i moduli sulle stime con tre casi d'esempio (stima bassa, giusta, alta) e il movimento ridotto.
// Numeri inventati, dichiarati tali: una settimana con 20 km al giorno e un viaggio lungo di 400 km 60 volte l'anno.
// Uso: node tests/bias_cases.js http://127.0.0.1:PORT [cartella_screenshot]
const { chromium } = require("playwright");
const BASE = process.argv[2], SHOTS = process.argv[3];

const state = (guess) => ({
  thermal: "test_petrol_a", electric: "test_bev_a", step: "final", history: [],
  answers: { km: 15000, roads: "mixed", parking: "shared", years: 8,
    week: { template: "x", trips: [{ name: "Lavoro", km: 20, times_per_week: 5, round_trip: true, shares: { urban: 1 } }], long_trips: [] } },
  bias: { range_guess: guess, range_guess_km: 300, bill_thermal: 2, bill_electric: 1, reserve: 0.3, longest_km: 400, longest_times: 60 },
});

async function look(browser, guess, reduced, shot) {
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, reducedMotion: reduced ? "reduce" : "no-preference",
    deviceScaleFactor: shot ? 2 : 1 });
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  await ctx.addInitScript((s) => sessionStorage.setItem("p5_interview", s), JSON.stringify(state(guess)));
  await page.goto(`${BASE}/come-e-calcolato`);
  await page.waitForSelector("#bias-range .play", { state: "attached", timeout: 60000 });
  await page.$eval("#bias-range", (el) => el.scrollIntoView({ block: "start" }));
  for (let i = 0; i < 6; i++) { await page.mouse.wheel(0, 300); await page.waitForTimeout(250); }
  await page.$eval("#bias-range", (el) => el.scrollIntoView({ block: "start" }));
  await page.waitForTimeout(reduced ? 300 : 5000);
  const out = await page.evaluate(() => ({
    say: document.querySelector("#bias-range .play .bias-say").textContent,
    covered: document.querySelectorAll("#bias-range .trip-dots.calc i.in").length,
    steps: [...document.querySelectorAll("#bias-range .bias-step")].map((e) => e.className.split(" ")[1]),
    why: (document.querySelector("#bias-range .bias-why") || {}).textContent || null,
    longest: [...document.querySelectorAll("#bias-range .bias-line")].map((e) => e.textContent).join(" "),
    running: document.getAnimations().filter((a) => a.playState === "running" && a.effect && a.effect.target
      && a.effect.target.closest && a.effect.target.closest("#bias-section")).length,
    hidden_steps: [...document.querySelectorAll("#bias-section .bias-step")].filter((e) => getComputedStyle(e).opacity !== "1").length,
  }));
  if (shot) await page.screenshot({ path: shot, fullPage: false });
  out.errors = errors;
  await ctx.close();
  return out;
}

(async () => {
  const browser = await chromium.launch();
  const res = {};
  try {
    const p = (n) => (SHOTS ? `${SHOTS}/${n}` : null);
    res.low = await look(browser, 2, false, p("moduli_stime_animazione.png"));
    res.right = await look(browser, 7, false, null);
    res.high = await look(browser, 10, false, null);
    res.reduced = await look(browser, 2, true, p("moduli_stime_movimento_ridotto.png"));
  } catch (e) { res.fatal = String(e); }
  await browser.close();
  console.log(JSON.stringify(res));
})();
