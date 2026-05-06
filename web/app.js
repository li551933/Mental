const form = document.querySelector("#analyze-form");
const input = document.querySelector("#raw-input");
const counter = document.querySelector("#input-counter");
const button = document.querySelector("#submit-button");
const errorBox = document.querySelector("#form-error");
const resultStage = document.querySelector("#result");
const canvas = document.querySelector("#reflection-canvas");

let visualIntensity = 0.42;

function updateCounter() {
  counter.textContent = `${input.value.length} / 1200`;
}

function setError(message) {
  errorBox.textContent = message || "";
}

function setLoading(isLoading) {
  button.disabled = isLoading;
  button.querySelector("span:last-child").textContent = isLoading ? "正在整理" : "开始分析";
}

function renderLoading() {
  resultStage.innerHTML = "";
  const panel = document.createElement("div");
  panel.className = "loading-panel";
  panel.textContent = "我在把事实、感受和需要分开。先等几秒，让信息慢慢落到各自的位置。";
  resultStage.appendChild(panel);
  panel.scrollIntoView({ behavior: "smooth", block: "start" });
}

function renderResult(data) {
  resultStage.innerHTML = "";
  visualIntensity = Math.max(0.18, Math.min(0.95, data.emotion_score / 10));

  const intro = document.createElement("article");
  intro.className = data.mode === "safety" ? "result-intro safety" : "result-intro";

  const meta = document.createElement("div");
  meta.className = "result-meta";
  meta.append(createPill(`风险：${riskLabel(data.risk_level)}`));
  meta.append(createPill(`强度：${data.emotion_score}/10`));
  meta.append(createPill(data.mode === "safety" ? "安全优先" : "普通分析"));

  const title = document.createElement("h2");
  title.textContent = data.mode === "safety" ? "先把安全放在最前面" : "我大概理解你在经历什么了";

  const insight = document.createElement("p");
  insight.textContent = data.core_insight;

  intro.append(meta, title, insight);
  resultStage.appendChild(intro);

  const sections =
    data.mode === "safety"
      ? [
          ["现在先做什么", data.actions, "actions"],
          ["可以联系谁", data.support_resources, "actions"],
        ]
      : [
          ["发生了什么", data.event, "text"],
          ["情绪", data.emotions, "tags"],
          ["脑中闪过的想法", data.cognitions, "tags"],
          ["可能的认知偏差", data.cognitive_biases, "tags"],
          ["更深的需要", data.deep_needs, "tags"],
          ["重复模式线索", data.pattern_tags, "tags"],
          ["24 小时内的行动", data.actions, "actions"],
        ];

  sections.forEach(([titleText, content, type], index) => {
    const card = createSection(titleText, content, type);
    card.style.setProperty("--delay", `${index * 90}ms`);
    resultStage.appendChild(card);
  });

  resultStage.scrollIntoView({ behavior: "smooth", block: "start" });
}

function createSection(titleText, content, type) {
  const card = document.createElement("article");
  card.className = "analysis-card";

  const title = document.createElement("h3");
  title.textContent = titleText;
  card.appendChild(title);

  if (type === "text") {
    const paragraph = document.createElement("p");
    paragraph.textContent = content;
    card.appendChild(paragraph);
    return card;
  }

  if (type === "actions") {
    const list = document.createElement("ol");
    list.className = "ordered-actions";
    content.forEach((item) => {
      const entry = document.createElement("li");
      entry.textContent = item;
      list.appendChild(entry);
    });
    card.appendChild(list);
    return card;
  }

  const row = document.createElement("div");
  row.className = "tag-row";
  content.forEach((item) => row.appendChild(createTag(item)));
  card.appendChild(row);
  return card;
}

function createTag(text) {
  const tag = document.createElement("span");
  tag.className = "tag";
  tag.textContent = text;
  return tag;
}

function createPill(text) {
  const pill = document.createElement("span");
  pill.className = "pill";
  pill.textContent = text;
  return pill;
}

function riskLabel(level) {
  const labels = {
    low: "低",
    medium: "中",
    high: "高",
    crisis: "危机",
  };
  return labels[level] || level;
}

async function submitAnalysis(event) {
  event.preventDefault();
  setError("");

  const rawInput = input.value.trim();
  if (rawInput.length < 8) {
    setError("请至少写 8 个字，让系统有足够上下文。");
    return;
  }
  if (rawInput.length > 1200) {
    setError("内容请控制在 1200 字以内。");
    return;
  }

  setLoading(true);
  renderLoading();

  try {
    const response = await fetch("/api/analyze", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ raw_input: rawInput }),
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.error || "分析失败，请稍后再试。");
    }
    window.setTimeout(() => renderResult(data), 520);
  } catch (error) {
    resultStage.innerHTML = "";
    setError(error.message || "分析失败，请稍后再试。");
  } finally {
    window.setTimeout(() => setLoading(false), 540);
  }
}

function drawReflection(time) {
  if (!canvas) {
    return;
  }

  const context = canvas.getContext("2d");
  const width = canvas.width;
  const height = canvas.height;

  context.clearRect(0, 0, width, height);
  context.fillStyle = "#edf3f0";
  context.fillRect(0, 0, width, height);

  const bands = 9;
  for (let band = 0; band < bands; band += 1) {
    const yBase = 66 + band * 36;
    const phase = time * 0.00055 + band * 0.65;
    const amplitude = 10 + visualIntensity * 24 + band * 0.9;
    const hueShift = band % 3;

    context.beginPath();
    for (let x = 0; x <= width; x += 8) {
      const wave =
        Math.sin(x * 0.013 + phase) * amplitude +
        Math.cos(x * 0.006 + phase * 1.7) * amplitude * 0.35;
      const y = yBase + wave;
      if (x === 0) {
        context.moveTo(x, y);
      } else {
        context.lineTo(x, y);
      }
    }

    context.lineWidth = 1.2;
    context.strokeStyle =
      hueShift === 0
        ? "rgba(87, 118, 109, 0.46)"
        : hueShift === 1
          ? "rgba(94, 127, 146, 0.38)"
          : "rgba(166, 111, 85, 0.26)";
    context.stroke();
  }

  context.fillStyle = "rgba(23, 33, 31, 0.72)";
  context.font = "700 18px Inter, sans-serif";
  context.fillText("今日情绪曲线", 32, height - 54);
  context.fillStyle = "rgba(102, 115, 111, 0.78)";
  context.font = "14px Inter, sans-serif";
  context.fillText("随着分析结果更新强度", 32, height - 30);

  window.requestAnimationFrame(drawReflection);
}

input.addEventListener("input", updateCounter);
form.addEventListener("submit", submitAnalysis);
updateCounter();
window.requestAnimationFrame(drawReflection);
