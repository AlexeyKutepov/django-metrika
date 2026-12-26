const samples = {
  "catalog:list": [54, 89, 61, 110, 142, 87, 169],
  "catalog:detail": [31, 39, 34, 52, 61, 48, 90],
  help: [17, 12, 16, 24, 29, 25, 53],
  "api:items": [10, 10, 10, 10, 10, 10, 10],
};

const route = document.querySelector("#route");
const chart = document.querySelector(".chart");
const total = document.querySelector("output strong");
const all = Array.from(chart.children, bar => Number(bar.querySelector("strong").textContent));

function showRoute() {
  const counts = samples[route.value] || all;
  chart.style.setProperty("--peak", Math.max(...counts));
  counts.forEach((value, i) => {
    const bar = chart.children[i];
    bar.style.setProperty("--count", value);
    bar.querySelector("strong").textContent = value;
  });
  total.textContent = counts.reduce((sum, value) => sum + value, 0).toLocaleString("en");
}

route.parentElement.hidden = false;
route.addEventListener("change", showRoute);
showRoute();

if (navigator.clipboard) {
  for (const block of document.querySelectorAll("pre")) {
    const button = document.createElement("button");
    button.textContent = "Copy code";
    button.setAttribute("aria-live", "polite");
    block.after(button);
    let reset;
    button.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(block.textContent);
        button.textContent = "Copied";
      } catch {
        window.getSelection().selectAllChildren(block);
        button.textContent = "Selected for manual copy";
      }
      clearTimeout(reset);
      reset = setTimeout(() => { button.textContent = "Copy code"; }, 2500);
    });
  }
}
