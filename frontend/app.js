const API_URL = "https://935it5e5fa.execute-api.us-east-1.amazonaws.com/prod/movers";

let chartInstance = null;

async function fetchData() {
  try {
    const response = await fetch(API_URL);
    const data = await response.json();

    const tableBody = document.getElementById("table-body");
    tableBody.innerHTML = "";

    const results = data.results || [];

    // ---- TABLE RENDER ----
    results.forEach(item => {
      const row = document.createElement("tr");

      const percentClass = item.percent_change >= 0 ? "positive" : "negative";

      row.innerHTML = `
        <td>${item.date}</td>
        <td>${item.ticker}</td>
        <td class="${percentClass}">
          ${item.percent_change.toFixed(2)}%
        </td>
        <td>$${item.closing_price.toFixed(2)}</td>
      `;

      tableBody.appendChild(row);
    });

    // ---- CHART RENDER ----
    renderChart(results);

  } catch (error) {
    console.error("Error fetching data:", error);
  }
}

function renderChart(data) {
  const ctx = document.getElementById("moversChart").getContext("2d");
    //.map() loops through every item in the data array and pulls out just one field from each
  const labels = data.map(item => item.ticker);
  const values = data.map(item => item.percent_change);

  // Destroy previous chart if re-rendering
  if (chartInstance) {
    chartInstance.destroy();
  }

  chartInstance = new Chart(ctx, {
    type: "bar",
    data: {
      labels: labels,
      datasets: [{
        label: "Percent Change (%)",
        data: values
      }]
    },
    options: {
      responsive: true,
      plugins: {
        legend: {
          display: true
        }
      }
    }
  });
}

fetchData();