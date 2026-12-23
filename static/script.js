/* script.js – SYNQORA Ask workspace logic */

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

document.addEventListener("DOMContentLoaded", () => {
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
  }

  if (askBtn) {
    askBtn.addEventListener("click", ask);
  }

  if (copyBtn) {
    copyBtn.addEventListener("click", copySql);
  }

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

  // Reset UI and lock button while request is in flight
  setError("");
  setResults(null);
  setSpinner(true);
  if (askBtn) askBtn.disabled = true;

  try {
    const res = await fetch("/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    });

    const contentType = res.headers.get("content-type") || "";
    let data = null;

    if (contentType.includes("application/json")) {
      data = await res.json();
    } else {
      const text = await res.text();
      setSpinner(false);
      setError(text || `Request failed with status ${res.status}.`);
      return;
    }

    setSpinner(false);

    if (!res.ok) {
      setError(data.detail || data.error || `Request failed (${res.status}).`);
      return;
    }

    if (data.status === "rejected") {
      setError(
        data.validation_message || "Query was rejected by SQL validation.",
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
    setError("Network error — make sure the SYNQORA FastAPI server is running.");
  } finally {
    if (askBtn) askBtn.disabled = false;
  }
}

function setSpinner(on) {
  const spinner = document.getElementById("spinner");
  if (spinner) {
    spinner.classList.toggle("active", Boolean(on));
  }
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
    `<strong>Notice:</strong> ${escHtml(msg)}` +
    (sql ? `<pre class="error-sql">${escHtml(sql)}</pre>` : "");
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

  // Generated SQL
  const sqlBlock = document.getElementById("sqlBlock");
  if (sqlBlock) {
    sqlBlock.textContent = data.generated_sql || "";
  }

  // Row count badge
  const rowCountBadge = document.getElementById("rowCountBadge");
  const columns = Array.isArray(data.columns) ? data.columns : [];
  const items = Array.isArray(data.data) ? data.data : [];
  const rowCount = typeof data.row_count === "number" ? data.row_count : items.length;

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

  if (emptyMsg) {
    emptyMsg.hidden = items.length > 0;
  }

  // Chart rendering (Chart.js) — when 2 columns: 1 label + 1 numeric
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
      const ctx = canvas.getContext("2d");

      const palette = [
        "#FF6B35",
        "#0F172A",
        "#7C3AED",
        "#F59E0B",
        "#334155",
        "#A78BFA",
      ];
      const bgColors = values.map((_, idx) => palette[idx % palette.length]);

      chartInstance = new Chart(ctx, {
        type: "bar",
        data: {
          labels,
          datasets: [{
            label: valueCol,
            data: values,
            backgroundColor: bgColors,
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
              title: {
                display: true,
                text: labelCol,
                color: "#0F172A",
                font: { weight: "700" },
              },
              ticks: { color: "#334155" },
            },
            y: {
              beginAtZero: true,
              grid: { color: "#E3E1F2" },
              title: {
                display: true,
                text: valueCol,
                color: "#0F172A",
                font: { weight: "700" },
              },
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
    setTimeout(() => {
      copyBtn.textContent = original;
    }, 1600);
  } catch {
    copyBtn.textContent = "Copy failed";
    setTimeout(() => {
      copyBtn.textContent = "Copy SQL";
    }, 1600);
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

function escHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}
