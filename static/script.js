/* script.js – Simplified Ask SYNQORA workspace logic */

let chartInstance = null;

function fill(btnOrText) {
  const input = document.getElementById("question");
  if (!input) return;

  const text = typeof btnOrText === "string"
    ? btnOrText
    : (btnOrText.dataset.question || btnOrText.textContent || "");

  input.value = text.trim();
  input.focus();
}

document.addEventListener("DOMContentLoaded", async () => {
  await SYNQORA.initAuthShell("ask");

  const input = document.getElementById("question");
  const askBtn = document.getElementById("askBtn");
  const copyBtn = document.getElementById("copySqlBtn");

  if (input) {
    input.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        ask();
      }
    });

    // Support re-running a question from Query History (?q=...)
    const presetQ = new URLSearchParams(window.location.search).get("q");
    if (presetQ) {
      input.value = presetQ;
    }
  }

  if (askBtn) askBtn.addEventListener("click", ask);
  if (copyBtn) copyBtn.addEventListener("click", copySql);

  document.querySelectorAll(".example-btn").forEach((btn) => {
    btn.addEventListener("click", () => fill(btn));
  });
});

async function ask() {
  const input = document.getElementById("question");
  const askBtn = document.getElementById("askBtn");
  if (!input) return;

  const question = input.value.trim();
  if (!question) {
    setError("Please enter a question about your production data.");
    input.focus();
    return;
  }

  setError("");
  setResults(null);
  setSpinner(true);
  if (askBtn) askBtn.disabled = true;

  try {
    const { ok, status, data } = await SYNQORA.apiFetch("/ask", {
      method: "POST",
      body: JSON.stringify({ question }),
    });

    setSpinner(false);

    if (!ok) {
      setError(data.detail || data.error || `Request failed (${status}).`);
      return;
    }

    if (data.status === "rejected") {
      setError(
        data.validation_message || "This question could not be processed.",
        data.generated_sql
      );
      return;
    }

    if (data.status !== "success") {
      setError(data.error || data.detail || "Something went wrong.");
      return;
    }

    setResults(data);
  } catch (err) {
    setSpinner(false);
    setError("Unable to reach the server. Please verify SYNQORA is running.");
  } finally {
    if (askBtn) askBtn.disabled = false;
  }
}

function setSpinner(on) {
  const spinner = document.getElementById("spinner");
  if (spinner) spinner.classList.toggle("active", Boolean(on));
}

function setError(msg, sql = null) {
  const box = document.getElementById("errorBox");
  if (!box) return;

  if (!msg) {
    box.style.display = "none";
    box.innerHTML = "";
    return;
  }

  box.style.display = "block";
  box.innerHTML =
    `<strong>Notice:</strong> ${SYNQORA.escHtml(msg)}` +
    (sql ? `<pre class="error-sql">${SYNQORA.escHtml(sql)}</pre>` : "");
}

function setResults(data) {
  const wrap = document.getElementById("results");
  if (!wrap) return;

  if (!data) {
    wrap.hidden = true;
    destroyChart();
    return;
  }

  wrap.hidden = false;

  // Collapse expandable SQL by default on new results for business focus
  const sqlDetails = document.getElementById("sqlDetails");
  if (sqlDetails) sqlDetails.open = false;

  const statusBadge = document.getElementById("statusBadge");
  if (statusBadge) {
    statusBadge.textContent = data.validation_message
      ? `Query Validated & Executed`
      : "Executed Successfully";
    statusBadge.className = "status-pill status-success";
  }

  const sqlBlock = document.getElementById("sqlBlock");
  if (sqlBlock) sqlBlock.textContent = data.generated_sql || "";

  const columns = Array.isArray(data.columns) ? data.columns : [];
  const items = Array.isArray(data.data) ? data.data : [];
  const rowCount = typeof data.row_count === "number" ? data.row_count : items.length;

  const rowCountBadge = document.getElementById("rowCountBadge");
  if (rowCountBadge) {
    rowCountBadge.textContent = `${rowCount} ${rowCount === 1 ? "row" : "rows"}`;
  }

  // Table
  const tbl = document.getElementById("resultTable");
  const emptyMsg = document.getElementById("emptyMessage");
  if (tbl) {
    tbl.innerHTML = "";
    const thead = tbl.createTHead();
    const hr = thead.insertRow();
    columns.forEach((col) => {
      const th = document.createElement("th");
      th.textContent = col;
      hr.appendChild(th);
    });

    const tbody = tbl.createTBody();
    items.forEach((item) => {
      const tr = tbody.insertRow();
      columns.forEach((col) => {
        const td = tr.insertCell();
        const val = item[col];
        td.textContent = formatCell(val);
      });
    });
  }

  if (emptyMsg) emptyMsg.hidden = items.length > 0;

  // Chart.js visualization
  const chartWrap = document.getElementById("chartWrap");
  const canvas = document.getElementById("myChart");
  destroyChart();

  if (!chartWrap || !canvas || typeof Chart === "undefined") {
    if (chartWrap) chartWrap.hidden = true;
    return;
  }

  const rows = items.map((item) => columns.map((col) => item[col]));

  if (columns.length === 2 && rows.length > 0) {
    const isNum = (v) =>
      v !== null &&
      v !== undefined &&
      v !== "" &&
      !Number.isNaN(Number(v)) &&
      typeof v !== "boolean";

    const col0Num = rows.every((r) => isNum(r[0]));
    const col1Num = rows.every((r) => isNum(r[1]));

    let labels = null;
    let values = null;
    let labelCol = "";
    let valueCol = "";

    if (!col0Num && col1Num) {
      labels = rows.map((r) => String(r[0] ?? "N/A"));
      values = rows.map((r) => Number(r[1]));
      labelCol = columns[0];
      valueCol = columns[1];
    } else if (col0Num && !col1Num) {
      labels = rows.map((r) => String(r[1] ?? "N/A"));
      values = rows.map((r) => Number(r[0]));
      labelCol = columns[1];
      valueCol = columns[0];
    }

    if (labels && values) {
      chartWrap.hidden = false;
      const palette = ["#FF6B35", "#0F172A", "#7C3AED", "#F59E0B", "#334155", "#A78BFA"];
      chartInstance = new Chart(canvas.getContext("2d"), {
        type: "bar",
        data: {
          labels,
          datasets: [{
            label: valueCol,
            data: values,
            backgroundColor: values.map((_, idx) => palette[idx % palette.length]),
            borderRadius: 7,
            borderSkipped: false,
            maxBarThickness: 64,
          }],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { display: false },
            tooltip: {
              backgroundColor: "#0F172A",
              titleColor: "#EDE9FE",
              bodyColor: "#FFFFFF",
              padding: 10,
              cornerRadius: 8,
            },
          },
          scales: {
            x: {
              grid: { display: false },
              title: { display: true, text: labelCol, color: "#0F172A", font: { weight: "700" } },
              ticks: { color: "#334155" },
            },
            y: {
              beginAtZero: true,
              grid: { color: "#E4E3F0" },
              title: { display: true, text: valueCol, color: "#0F172A", font: { weight: "700" } },
              ticks: { color: "#334155" },
            },
          },
        },
      });
      return;
    }
  }

  chartWrap.hidden = true;
}

function destroyChart() {
  if (chartInstance) {
    chartInstance.destroy();
    chartInstance = null;
  }
}

async function copySql() {
  const sqlBlock = document.getElementById("sqlBlock");
  const copyBtn = document.getElementById("copySqlBtn");
  if (!sqlBlock || !copyBtn) return;

  const sql = sqlBlock.textContent.trim();
  if (!sql) return;

  try {
    await navigator.clipboard.writeText(sql);
    const original = copyBtn.textContent;
    copyBtn.textContent = "Copied!";
    setTimeout(() => { copyBtn.textContent = original; }, 1500);
  } catch {
    copyBtn.textContent = "Copy failed";
    setTimeout(() => { copyBtn.textContent = "Copy SQL"; }, 1500);
  }
}

function formatCell(value) {
  if (value === null || value === undefined) return "";
  if (typeof value === "number") {
    return Number.isInteger(value)
      ? value.toLocaleString()
      : value.toLocaleString(undefined, { maximumFractionDigits: 2 });
  }
  return String(value);
}
