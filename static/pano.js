// Panodaki 30 günlük çizgi grafiği. Veriyi sayfadaki json_script etiketinden okur.
const veri = JSON.parse(document.getElementById("gunluk-veri").textContent);

const cizgi = (label, data, color) => ({
  label, data, borderColor: color, backgroundColor: color,
  borderWidth: 2, pointRadius: 0, pointHoverRadius: 5, pointHitRadius: 12,
});

new Chart(document.getElementById("gunluk"), {
  type: "line",
  data: {
    labels: veri.labels,
    datasets: [
      cizgi("Açılan", veri.opened, "#b8560f"),
      cizgi("Çözülen", veri.resolved, "#1a8a72"),
    ],
  },
  options: {
    maintainAspectRatio: false,
    animation: false,
    // Fare günün neresinde olursa olsun iki değeri birlikte göster
    interaction: { mode: "index", intersect: false },
    plugins: {
      legend: { align: "start", labels: { boxWidth: 18, boxHeight: 2, color: "#1d2a27" } },
    },
    scales: {
      x: { grid: { display: false }, ticks: { maxTicksLimit: 8, maxRotation: 0, color: "#5c6b67" } },
      y: { beginAtZero: true, ticks: { precision: 0, maxTicksLimit: 6, color: "#5c6b67" }, grid: { color: "#e6eae9" }, border: { display: false } },
    },
  },
});
