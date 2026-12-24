import os
import pickle
from pathlib import Path

import pandas as pd
from flask import Flask, render_template_string, request

app = Flask(__name__)

with open(Path(__file__).with_name("knnRegression.pkl"), "rb") as f:
    model = pickle.load(f)

CURRENCY = os.environ.get("CURRENCY", "$")

# name, label, min, max, step, default, whole number (limits match the training data)
FIELDS = [
    ("Square_Footage", "Living area (sq ft)", 503, 4999, 1, 2000, True),
    ("Num_Bedrooms", "Bedrooms", 1, 5, 1, 3, True),
    ("Num_Bathrooms", "Bathrooms", 1, 3, 1, 2, True),
    ("Year_Built", "Year built", 1950, 2022, 1, 2000, True),
    ("Lot_Size", "Lot size (acres)", 0.52, 4.98, 0.01, 2.5, False),
    ("Garage_Size", "Garage (cars)", 0, 2, 1, 1, True),
    ("Neighborhood_Quality", "Neighbourhood quality (1 to 10)", 1, 10, 1, 6, True),
]

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>House price estimator</title>
<link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500;12..96,800&family=Figtree:wght@400;600&display=swap" rel="stylesheet">
<style>
:root{--blue:#173f8a;--deep:#0f2b63;--line:#bcd2ff;--paper:#fff;--ink:#14203a;--sun:#ffc43d}
*{box-sizing:border-box}
body{margin:0;font-family:Figtree,system-ui,sans-serif;color:var(--ink);background:var(--paper);
     display:grid;grid-template-columns:1fr 1fr;min-height:100vh}
h1,.price{font-family:'Bricolage Grotesque',system-ui,sans-serif;font-weight:800;line-height:1.05}
.plan{color:#fff;padding:clamp(24px,5vw,64px);background-color:var(--blue);
      background-image:linear-gradient(#ffffff14 1px,transparent 1px),linear-gradient(90deg,#ffffff14 1px,transparent 1px);
      background-size:28px 28px;display:flex;flex-direction:column;justify-content:center}
h1{font-size:clamp(2.2rem,4.5vw,3.8rem);margin:0 0 12px}
.plan p{color:var(--line);max-width:46ch;line-height:1.6}
svg{width:100%;max-width:460px;margin:16px 0;fill:none;stroke:#fff;stroke-width:2.5;stroke-linejoin:round}
#house{transform-origin:200px 220px;transition:transform .25s}
.price{font-size:clamp(2.6rem,6vw,4.6rem);color:var(--sun);overflow-wrap:anywhere}
form{padding:clamp(24px,5vw,64px);align-self:center;width:100%;max-width:640px}
.field{margin-bottom:22px}
label{display:flex;justify-content:space-between;gap:12px;font-weight:600;margin-bottom:8px}
input[type=number]{width:100px;padding:6px 8px;font:inherit;border:2px solid var(--line);border-radius:6px}
input[type=range]{width:100%;accent-color:var(--blue)}
button{width:100%;padding:16px;font:600 1.1rem Figtree,system-ui,sans-serif;background:var(--sun);
       color:var(--deep);border:0;border-radius:8px;cursor:pointer}
button:hover{filter:brightness(.94)}
:focus-visible{outline:3px solid var(--sun);outline-offset:2px}
.error{background:#ffe9e6;color:#8c1c0c;padding:12px;border-radius:8px}
@media(max-width:800px){body{grid-template-columns:1fr}}
@media(prefers-reduced-motion:reduce){ #house{transition:none} }
</style>
</head>
<body>
<section class="plan" id="result">
  <h1>What is this house worth?</h1>
  <p>Set the details of a home. The estimate is the average price of the 5 most similar homes in the training data.</p>
  <svg viewBox="0 0 400 240" aria-hidden="true">
    <path d="M10 220H390"/>
    <g id="house">
      <path d="M100 220V120L180 55L260 120V220M85 132L180 55L275 132"/>
      <path d="M160 220V165H200V220M120 140h30v28h-30zM210 140h30v28h-30z"/>
      <g id="garage"><path d="M260 150H345V220M275 220V172H330V220M275 188h55M275 204h55"/></g>
    </g>
  </svg>
  <div aria-live="polite">
  {% if result %}
    <div class="price">{{ currency }}{{ "{:,.0f}".format(result.price) }}</div>
    <p>Similar homes ranged from {{ currency }}{{ "{:,.0f}".format(result.low) }} to {{ currency }}{{ "{:,.0f}".format(result.high) }}.</p>
  {% else %}
    <p>Your estimate will appear here.</p>
  {% endif %}
  </div>
</section>
<form method="post" action="/#result">
  {% if error %}<p class="error" role="alert">{{ error }}</p>{% endif %}
  {% for name, label, lo, hi, step, default, whole in fields %}
  <div class="field">
    <label for="{{ name }}">{{ label }}
      <input type="number" id="{{ name }}" name="{{ name }}" min="{{ lo }}" max="{{ hi }}" step="{{ step }}" value="{{ values[name] }}" required>
    </label>
    <input type="range" data-for="{{ name }}" aria-label="{{ label }} slider" min="{{ lo }}" max="{{ hi }}" step="{{ step }}" value="{{ values[name] }}">
  </div>
  {% endfor %}
  <button type="submit">Estimate price</button>
</form>
<script>
const $ = id => document.getElementById(id);
function draw(){
  const size = 0.65 + 0.4 * (($("Square_Footage").value || 503) - 503) / 4496;
  $("house").style.transform = `scale(${Math.min(1.05, Math.max(.65, size))})`;
  $("garage").style.display = +$("Garage_Size").value ? "" : "none";
}
document.querySelectorAll("input[type=range]").forEach(slider => {
  const box = $(slider.dataset.for);
  slider.oninput = () => { box.value = slider.value; draw(); };
  box.oninput = () => { slider.value = box.value; draw(); };
});
draw();
</script>
</body>
</html>"""


@app.route("/", methods=["GET", "POST"])
def home():
    values = {f[0]: f[5] for f in FIELDS}
    result = error = None

    if request.method == "POST":
        row = {}
        for name, label, lo, hi, _, _, whole in FIELDS:
            raw = request.form.get(name, "")
            values[name] = raw
            try:
                number = float(raw)
                if not lo <= number <= hi or (whole and not number.is_integer()):
                    raise ValueError
            except ValueError:
                kind = "a whole number" if whole else "a number"
                error = f"{label}: enter {kind} from {lo} to {hi}."
                break
            row[name] = number

        if not error:
            X = pd.DataFrame([row], columns=model.feature_names_in_)
            neighbours = model.kneighbors(X, return_distance=False)[0]
            prices = model._y[neighbours]
            result = {
                "price": float(model.predict(X)[0]),
                "low": float(prices.min()),
                "high": float(prices.max()),
            }

    return render_template_string(
        PAGE, fields=FIELDS, values=values, result=result, error=error, currency=CURRENCY
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))