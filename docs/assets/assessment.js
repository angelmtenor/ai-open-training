// AI Open Training — self-assessment quiz. Runs locally; nothing is sent anywhere.
(() => {
  const data = JSON.parse(document.getElementById("quiz-data").textContent);
  const form = document.getElementById("quiz");
  const result = document.getElementById("result");
  const scope = document.getElementById("scope");
  let current = [];

  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const shuffle = (a) => { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };

  document.getElementById("start").addEventListener("click", () => {
    const pool = data.questions.filter((q) => scope.value === "all" || String(q.level) === scope.value);
    // Keep module order (easy → hard), shuffle the options of each question.
    current = pool.map((q, i) => ({ ...q, idx: i, order: shuffle(q.options.map((_, k) => k)) }));
    form.innerHTML = current.map((q, n) => `
      <div class="card q" id="q${n}">
        <fieldset>
          <legend><span class="num">${n + 1}.</span> ${esc(q.q)}
            <span class="muted small">· module ${q.module}</span></legend>
          ${q.order.map((k) => `<label class="opt"><input type="radio" name="q${n}" value="${k}"> ${esc(q.options[k])}</label>`).join("")}
          <p class="explain" hidden></p>
        </fieldset>
      </div>`).join("") + `<p><button class="btn primary" type="submit">See my results</button></p>`;
    form.hidden = false;
    result.hidden = true;
    form.scrollIntoView({ behavior: "smooth" });
  });

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const byLevel = {}, byArea = {}, wrongModules = [];
    let right = 0;
    current.forEach((q, n) => {
      const picked = form.querySelector(`input[name="q${n}"]:checked`);
      const ok = picked && Number(picked.value) === q.answer;
      if (ok) right++; else wrongModules.push(q.module);
      for (const [bucket, k] of [[byLevel, q.level], [byArea, q.area]]) {
        bucket[k] = bucket[k] || { right: 0, total: 0 };
        bucket[k].total++; if (ok) bucket[k].right++;
      }
      const box = document.getElementById("q" + n);
      box.querySelectorAll("label.opt").forEach((lab) => {
        const v = Number(lab.querySelector("input").value);
        lab.classList.toggle("correct", v === q.answer);
        lab.classList.toggle("wrong", picked && v === Number(picked.value) && !ok);
      });
      const ex = box.querySelector(".explain");
      ex.hidden = false;
      ex.innerHTML = (ok ? "✅ " : "❌ ") + esc(q.explain) +
        ` <a href="modules/${data.modules[q.module].slug}.html">Module ${q.module} →</a>`;
    });

    const pct = (s) => Math.round((100 * s.right) / s.total);
    const row = (label, s) => `<div class="score-row"><span>${esc(label)}</span>
      <div class="bar"><span style="width:${pct(s)}%"></span></div><strong>${pct(s)}%</strong></div>`;

    // Recommendation: first level under 70%, starting at its first missed module.
    const levels = Object.keys(byLevel).map(Number).sort((a, b) => a - b);
    const weak = levels.find((l) => pct(byLevel[l]) < 70);
    let rec;
    if (weak === undefined) {
      rec = scope.value === "all"
        ? "Strong across the board. Jump to the capstone (module 17), and use the outlines to fill any gaps."
        : "Level passed. Move on to the next level.";
    } else {
      const firstMissed = wrongModules.find((m) => data.modules[m].level === weak);
      const m = data.modules[firstMissed];
      rec = `Start at <a href="modules/${m.slug}.html"><strong>module ${firstMissed} — ${esc(m.title)}</strong></a>
        (Level ${weak}: ${esc(data.levels[weak])} scored ${pct(byLevel[weak])}%).`;
    }

    result.innerHTML = `<div class="card">
      <h2>Your result: ${right} / ${current.length}</h2>
      <p class="lead">${rec}</p>
      <h3>By level</h3>${levels.map((l) => row(`Level ${l} — ${data.levels[l]}`, byLevel[l])).join("")}
      <h3>By Skills Map area</h3>${Object.keys(byArea).sort().map((a) => row(`${a}. ${data.areas[a]}`, byArea[a])).join("")}
      <p class="muted small">Explanations are shown under each question below.</p></div>`;
    result.hidden = false;
    result.scrollIntoView({ behavior: "smooth" });
  });
})();
