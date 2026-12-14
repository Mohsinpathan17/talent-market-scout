(() => {
  "use strict";

  const $ = (selector) => document.querySelector(selector);
  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = text;   // textContent: no HTML injection
    return node;
  };

  const OUTLOOK_CLASS = { "Favourable": "good", "Competitive": "warn", "Hard to fill": "bad" };
  const CONFIDENCE_CLASS = { High: "good", Medium: "warn", Low: "neutral" };

  const panel = $("#panel");
  const sections = { working: $("#working"), clarify: $("#clarify"), results: $("#results") };
  let runId = null;

  function showOnly(name) {
    panel.hidden = !name;
    for (const [key, node] of Object.entries(sections)) node.hidden = key !== name;
  }

  function setError(message) {
    const banner = $("#error");
    banner.textContent = message || "";
    banner.hidden = !message;
  }

  function setWorking(text) {
    $("#working-text").textContent = text;
    showOnly("working");
  }

  async function api(path, body) {
    const options = body === undefined
      ? {}
      : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
    const response = await fetch(path, options);
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.error || "Something went wrong. Please try again.");
    return data;
  }

  function money(value, currency) {
    try {
      return new Intl.NumberFormat("en-IN", { style: "currency", currency, maximumFractionDigits: 0 }).format(value);
    } catch {
      return `${currency} ${Math.round(value).toLocaleString("en-IN")}`;
    }
  }

  function handle(view) {
    runId = view.run_id;
    if (view.status === "needs_input") return renderClarify(view.questions);
    if (view.status === "done") return renderResults(view.brief, view.stats);
    throw new Error(view.error || "The agent stopped unexpectedly. Please try again.");
  }

  async function startSearch(text) {
    setError("");
    setWorking(`Searching live postings for “${text}”…`);
    try {
      handle(await api("/api/runs", { request: text }));
    } catch (err) {
      showOnly(null);
      setError(err.message);
    }
  }

  function renderClarify(questions) {
    const list = $("#questions");
    list.replaceChildren();
    questions.forEach((question) => {
      const label = el("label", "question");
      label.append(el("span", null, question));
      const input = el("input");
      input.placeholder = "Your answer (optional)";
      input.dataset.question = question;
      label.append(input);
      list.append(label);
    });
    showOnly("clarify");
    list.querySelector("input")?.focus();
  }

  function metric(label, value, sub) {
    const box = el("div", "metric");
    box.append(el("div", "label", label), el("div", "value", value), el("div", "sub", sub));
    return box;
  }

  function renderResults(brief, stats) {
    const root = sections.results;
    root.replaceChildren();
    const demand = stats?.demand;
    const pay = stats?.pay;
    const currency = pay?.currency || "INR";

    // Header: title, outlook and actions
    const head = el("div", "card result-head");
    const titleBox = el("div");
    titleBox.append(el("p", "eyebrow", "Market brief"), el("h2", null, brief.recommendations.job_title));

    const outlook = el("div", "outlook");
    outlook.append(
      el("span", `pill ${OUTLOOK_CLASS[brief.hiring_outlook] || "neutral"}`, `Hiring outlook: ${brief.hiring_outlook}`),
      el("p", null, brief.outlook_reason),
    );
    head.append(titleBox, outlook);

    const actions = el("div", "actions-row");
    const markdown = el("a", "btn btn-ghost", "Download Markdown");
    markdown.href = `/api/runs/${runId}/markdown`;
    markdown.setAttribute("download", "");
    const json = el("button", "btn btn-ghost", "Download JSON");
    json.type = "button";
    json.addEventListener("click", () => downloadJson(brief));
    const again = el("button", "btn btn-primary", "New search");
    again.type = "button";
    again.addEventListener("click", resetToSearch);
    actions.append(markdown, json, again);
    root.append(head, actions);

    // Key metrics
    if (demand && pay) {
      const metrics = el("div", "metrics");
      metrics.append(
        metric("Open postings", demand.postings.toLocaleString("en-IN"),
          `${demand.recent_14d} posted in the last 14 days`),
        metric("Median pay", pay.median ? money(pay.median, currency) : "Not disclosed",
          pay.median ? "per year" : "Too few postings state pay"),
        metric("Middle 50% of pay", pay.p25 ? `${money(pay.p25, currency)} to ${money(pay.p75, currency)}` : "n/a",
          "per year, 25th to 75th percentile"),
        metric("Pay disclosed", `${pay.disclosed_share_pct}%`,
          `${pay.disclosed} of ${demand.postings} postings`),
      );
      root.append(metrics);
    }

    const grid = el("div", "two");

    // Left column: summary and insights
    const left = el("div", "stack");
    const summaryCard = el("div", "card");
    summaryCard.append(el("h3", null, "Summary"), el("p", "summary", brief.summary));
    const insightsCard = el("div", "card");
    insightsCard.append(el("h3", null, "Insights"));
    brief.insights.forEach((insight) => {
      const row = el("div", "insight");
      row.append(
        el("span", `pill ${CONFIDENCE_CLASS[insight.confidence] || "neutral"}`, `${insight.confidence} confidence`),
        el("p", null, insight.finding),
        el("p", "meta", `${insight.postings_count} postings · ${insight.confidence_reason}`),
      );
      insightsCard.append(row);
    });
    left.append(summaryCard, insightsCard);

    // Right column: recommendations, skills, employers
    const right = el("div", "stack");
    const recCard = el("div", "card");
    const rec = brief.recommendations;
    const kv = el("div", "kv");
    kv.append(
      kvRow("Suggested job title", rec.job_title),
      kvRow("Salary band", rec.salary_band),
    );
    const leadRow = el("div");
    leadRow.append(el("span", null, "Lead the job description with"));
    const tags = el("div", "chips-row");
    rec.lead_skills.forEach((skill) => tags.append(el("span", "tag", skill)));
    leadRow.append(tags);
    kv.append(leadRow);
    recCard.append(el("h3", null, "Recommendations"), kv);
    right.append(recCard);

    if (stats?.skills?.length) {
      const skillsCard = el("div", "card");
      skillsCard.append(el("h3", null, "Most requested skills"));
      const maxShare = Math.max(...stats.skills.map((s) => s.share_pct)) || 1;
      stats.skills.slice(0, 10).forEach((skill) => {
        const row = el("div", "skill");
        const fill = el("i");
        fill.style.width = `${(skill.share_pct / maxShare) * 100}%`;
        const bar = el("div", "bar");
        bar.append(fill);
        row.append(el("span", null, skill.skill), bar, el("span", "num", String(skill.postings)));
        skillsCard.append(row);
      });
      right.append(skillsCard);
    }

    if (demand?.top_employers?.length) {
      const employersCard = el("div", "card");
      employersCard.append(el("h3", null, "Top employers"));
      const list = el("ul", "list");
      demand.top_employers.forEach((e) => {
        const item = el("li");
        item.append(el("span", null, e.name), el("span", null, `${e.postings} postings`));
        list.append(item);
      });
      employersCard.append(list);
      right.append(employersCard);
    }

    grid.append(left, right);
    root.append(grid);

    // Run notes
    const notes = el("details", "card");
    notes.append(el("summary", null, `Run notes (${brief.run_notes.length})`));
    const noteList = el("ul", "list");
    brief.run_notes.forEach((note) => noteList.append(el("li", null, note)));
    notes.append(noteList);
    root.append(notes);

    showOnly("results");
    root.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function kvRow(label, value) {
    const row = el("div");
    row.append(el("span", null, label), el("strong", null, value));
    return row;
  }

  function downloadJson(brief) {
    const blob = new Blob([JSON.stringify(brief, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = el("a");
    link.href = url;
    link.download = `brief-${(runId || "run").slice(0, 8)}.json`;
    document.body.append(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  }

  function resetToSearch() {
    showOnly(null);
    setError("");
    window.scrollTo({ top: 0, behavior: "smooth" });
    $("#request").focus();
  }

  // Wiring
  $("#search-form").addEventListener("submit", (event) => {
    event.preventDefault();
    const text = $("#request").value.trim();
    if (!text) {
      setError("Enter a role and a location, for example 'Data Analyst, Bangalore'.");
      return;
    }
    startSearch(text);
  });

  document.querySelectorAll("[data-example]").forEach((button) => {
    button.addEventListener("click", () => {
      $("#request").value = button.dataset.example;
      startSearch(button.dataset.example);
    });
  });

  $("#clarify").addEventListener("submit", async (event) => {
    event.preventDefault();
    const answer = [...document.querySelectorAll("#questions .question input")]
      .map((input) => `${input.dataset.question} ${input.value.trim() || "no preference"}`)
      .join("; ");
    setError("");
    setWorking("Thanks. Searching with your answers…");
    try {
      handle(await api(`/api/runs/${runId}/answer`, { answer }));
    } catch (err) {
      showOnly(null);
      setError(err.message);
    }
  });
})();
