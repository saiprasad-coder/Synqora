/* script.js – Ask page logic */

let chartInstance = null;

// Fill question input from example buttons
function fill(btn) {
  document.getElementById("question").value = btn.textContent.trim();
  document.getElementById("question").focus();
}

// Allow Enter key to submit
document.addEventListener("DOMContentLoaded", () => {
  document.getElementById("question").addEventListener("keydown", (e) => {
    if (e.key === "Enter") ask();
  });
});

async function ask() {
  const question = document.getElementById("question").value.trim();
  if (!question) return;

  // Reset UI
  setError("");
  setResults(null);
  setSpinner(true);

  try {
    const res = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    });

    const data = await res.json();
    setSpinner(false);

    if (data.error) {
      setError(data.error, data.sql || null);
      return;
    }

    setResults(data);
  } catch (err) {
    setSpinner(false);
    setError("Network error — is the server running?");
  }
}

function setSpinner(on) {
  document.getElementById("spinner").classList.toggle("active", on);
}

function setError(msg, sql = null) {
  const box = document.getElementById("errorBox");
  if (!msg) { box.style.display = "none"; return; }
  box.style.display = "block";
  box.innerHTML = `⚠️ ${escHtml(msg)}` +
    (sql ? `<pre style="margin-top:.6rem;font-size:.82rem;opacity:.8">${escHtml(sql)}</pre>` : "");
}

function setResults(data) {
  const wrap = document.getElementById("results");
  if (!data) { wrap.style.display = "none"; return; }

  wrap.style.display = "block";

  // SQL
  document.getElementById("sqlBlock").textContent = data.sql;

  // Table
  const tbl = document.getElementById("resultTable");
  const { columns, rows } = data;
  tbl.innerHTML = "";

  const thead = tbl.createTHead();
  const hr = thead.insertRow();
  columns.forEach(c => {
    const th = document.createElement("th");
    th.textContent = c;
    hr.appendChild(th);
  });

  const tbody = tbl.createTBody();
  rows.forEach(row => {
    const tr = tbody.insertRow();
    row.forEach(cell => {
      const td = tr.insertCell();
      td.textContent = cell ?? "";
    });
  });

  // Chart — only when 2 columns: 1 text + 1 numeric
  const chartWrap = document.getElementById("chartWrap");
  if (chartInstance) { chartInstance.destroy(); chartInstance = null; }

  if (columns.length === 2 && rows.length > 0) {
    const isNum = (v) => typeof v === "number" || (typeof v === "string" && v !== "" && !isNaN(Number(v)));
    const col0Num = rows.every(r => isNum(r[0]));
    const col1Num = rows.every(r => isNum(r[1]));

    let labels, values, labelCol, valueCol;
    if (!col0Num && col1Num) {
      labels = rows.map(r => r[0]);
      values = rows.map(r => Number(r[1]));
      labelCol = columns[0]; valueCol = columns[1];
    } else if (col0Num && !col1Num) {
      labels = rows.map(r => r[1]);
      values = rows.map(r => Number(r[0]));
      labelCol = columns[1]; valueCol = columns[0];
    }

    if (labels && values) {
      chartWrap.style.display = "block";
      const ctx = document.getElementById("myChart").getContext("2d");
      chartInstance = new Chart(ctx, {
        type: "bar",
        data: {
          labels,
          datasets: [{
            label: valueCol,
            data: values,
            backgroundColor: "rgba(79, 70, 229, 0.75)",
            borderColor: "rgba(79, 70, 229, 1)",
            borderWidth: 1,
            borderRadius: 5,
          }],
        },
        options: {
          responsive: true,
          plugins: { legend: { display: false } },
          scales: {
            x: { title: { display: true, text: labelCol } },
            y: { title: { display: true, text: valueCol }, beginAtZero: true },
          },
        },
      });
    } else {
      chartWrap.style.display = "none";
    }
  } else {
    chartWrap.style.display = "none";
  }
}

function escHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

