"use strict";

const $ = (id) => document.getElementById(id);
let limits = null;
let wavUrl = null;

function setStatus(text, isError = false) {
  const el = $("status");
  el.textContent = text;
  el.classList.toggle("error", isError);
}

function addComponent(frequency = 50, amplitude = 0.05, phase = 0) {
  const row = $("component-row").content.firstElementChild.cloneNode(true);
  const [f, a, p] = ["frequency", "amplitude", "phase"].map((n) => row.querySelector(`[name=${n}]`));
  f.value = frequency;
  a.value = amplitude;
  p.value = phase;
  if (limits) {
    f.min = limits.frequency_min_hz;
    f.max = limits.frequency_max_hz;
  }
  row.querySelector(".remove").addEventListener("click", () => {
    if ($("components").rows.length > 1) row.remove();
  });
  $("components").appendChild(row);
}

function mode() {
  return document.querySelector("input[name=mode]:checked").value;
}

// Endpoints for the current mode: mixtures under /api/signals, sweeps under /api/sweeps.
function endpoints() {
  return mode() === "sweep"
    ? { preview: "/api/sweeps/preview", wav: "/api/sweeps/wav", play: "/api/sweeps/play" }
    : { preview: "/api/signals/preview", wav: "/api/signals/wav", play: "/api/play" };
}

function onModeChange() {
  const sweep = mode() === "sweep";
  for (const [id, show] of [["mixture-fields", !sweep], ["sweep-fields", sweep]]) {
    $(id).hidden = !show;
    $(id).disabled = !show; // a disabled fieldset is skipped by form validation
  }
}

function requestBody() {
  if (mode() === "sweep") {
    return {
      start: Number($("sweep-start").value),
      end: Number($("sweep-end").value),
      amplitude: Number($("sweep-amplitude").value),
      law: $("sweep-law").value,
      steps: $("sweep-steps").value === "" ? null : Number($("sweep-steps").value),
      duration: Number($("duration").value),
      normalize: $("normalize").checked,
    };
  }
  const components = [...$("components").rows].map((row) => ({
    frequency: Number(row.querySelector("[name=frequency]").value),
    amplitude: Number(row.querySelector("[name=amplitude]").value),
    phase: Number(row.querySelector("[name=phase]").value),
  }));
  return {
    components,
    duration: Number($("duration").value),
    normalize: $("normalize").checked,
  };
}

async function post(path, body) {
  const res = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`;
    try {
      const data = await res.json();
      detail = Array.isArray(data.detail)
        ? data.detail.map((d) => `${d.loc.slice(1).join(".")}: ${d.msg}`).join("; ")
        : data.detail;
    } catch (_) { /* keep status text */ }
    throw new Error(detail);
  }
  return res;
}

function drawWave(preview) {
  const canvas = $("wave");
  const ctx = canvas.getContext("2d");
  const { width, height } = canvas;
  const style = getComputedStyle(document.body);
  ctx.clearRect(0, 0, width, height);

  // Scale to full scale (±1) so the peak limit reads at its true level.
  const y = (v) => height / 2 - (v * height) / 2;
  ctx.strokeStyle = "rgba(128,128,128,0.6)";
  ctx.setLineDash([4, 4]);
  for (const v of [limits.peak_limit, -limits.peak_limit]) {
    ctx.beginPath();
    ctx.moveTo(0, y(v));
    ctx.lineTo(width, y(v));
    ctx.stroke();
  }
  ctx.setLineDash([]);

  ctx.strokeStyle = style.getPropertyValue("--accent") || "#2563eb";
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  const pts = preview.points;
  pts.forEach((v, i) => {
    const x = (i / Math.max(1, pts.length - 1)) * width;
    if (i === 0) ctx.moveTo(x, y(v));
    else ctx.lineTo(x, y(v));
  });
  ctx.stroke();

  const span = (pts.length * preview.step * 1000).toFixed(0);
  let what = "";
  if (preview.sweep) {
    const [a, b] = preview.sweep.map((f) => f.toFixed(0));
    what = a === b ? ` · sweep at ${a} Hz` : ` · sweep ${a} → ${b} Hz`;
  }
  $("caption").textContent =
    `${span} ms from ${preview.window_start.toFixed(2)} s · peak ${preview.peak.toFixed(3)} ` +
    `(limit ${limits.peak_limit}, dashed) · ${preview.sample_rate} Hz${what}`;
}

// Instantaneous frequency of a sweep at time t (seconds), matching render_sweep.
function sweepFrequency(body, t) {
  let x = t / body.duration;
  if (body.steps) {
    // Stepped: the frequency of the step containing t, steps spaced from start to end.
    const i = Math.min(Math.floor(x * body.steps), body.steps - 1);
    x = i / (body.steps - 1);
  }
  return body.law === "linear"
    ? body.start + (body.end - body.start) * x
    : body.start * (body.end / body.start) ** x;
}

async function fetchWav(body) {
  const blob = await (await post(endpoints().wav, body)).blob();
  if (wavUrl) URL.revokeObjectURL(wavUrl);
  wavUrl = URL.createObjectURL(blob);
  return wavUrl;
}

async function onPreview(event) {
  event.preventDefault();
  const body = requestBody();
  setStatus("Rendering…");
  try {
    const preview = await (await post(endpoints().preview, body)).json();
    if (mode() === "sweep") {
      const last = preview.window_start + (preview.points.length - 1) * preview.step;
      preview.sweep = [preview.window_start, last].map((t) => sweepFrequency(body, t));
    }
    drawWave(preview);
    $("player").src = await fetchWav(body);
    $("preview").hidden = false;
    setStatus("Ready. The audio player uses this computer's output.");
  } catch (err) {
    setStatus(err.message, true);
  }
}

async function onDownload() {
  try {
    const url = await fetchWav(requestBody());
    const a = document.createElement("a");
    a.href = url;
    a.download = mode() === "sweep" ? "sweep.wav" : "signal.wav";
    a.click();
    setStatus("WAV downloaded.");
  } catch (err) {
    setStatus(err.message, true);
  }
}

async function onPlayServer() {
  try {
    const data = await (await post(endpoints().play, requestBody())).json();
    setStatus(`Playing on server for ${data.duration} s (peak ${data.peak.toFixed(3)}).`);
  } catch (err) {
    setStatus(err.message, true);
  }
}

async function onStopServer() {
  try {
    await post("/api/stop", {});
    setStatus("Server playback stopped.");
  } catch (err) {
    setStatus(err.message, true);
  }
}

async function init() {
  try {
    limits = await (await fetch("/api/limits")).json();
    $("limits").textContent =
      `Frequency ${limits.frequency_min_hz}–${limits.frequency_max_hz} Hz · ` +
      `duration ${limits.duration_min_s}–${limits.duration_max_s} s · ` +
      `peak limit ${limits.peak_limit} full scale · up to ${limits.max_components} components · ` +
      `${limits.sample_rate} Hz sample rate`;
    $("duration").min = limits.duration_min_s;
    $("duration").max = limits.duration_max_s;
    for (const el of document.querySelectorAll("input.frequency")) {
      el.min = limits.frequency_min_hz;
      el.max = limits.frequency_max_hz;
    }
  } catch (err) {
    setStatus(`Could not load limits: ${err.message}`, true);
    return;
  }
  addComponent();
  $("add-component").addEventListener("click", () => {
    if ($("components").rows.length < limits.max_components) addComponent(100, 0.03, 0);
  });
  for (const radio of document.querySelectorAll("input[name=mode]")) {
    radio.addEventListener("change", onModeChange);
  }
  onModeChange();
  $("signal-form").addEventListener("submit", onPreview);
  $("download").addEventListener("click", onDownload);
  $("play-server").addEventListener("click", onPlayServer);
  $("stop-server").addEventListener("click", onStopServer);
}

init();
