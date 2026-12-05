"use strict";

const form = document.getElementById("diagnosis");
const submit = document.getElementById("generate");
const progress = document.getElementById("generation-status");
const cards = document.getElementById("cards");
const results = document.getElementById("results");
const connection = document.getElementById("connection");
const questions = document.getElementById("questions");
const photos = new Map();
let sources = {};
let catalog;
let feedbackScores = null;
let feedbackSet = null;
const feedback = document.getElementById("feedback");
const helpfulStyle = document.getElementById("helpful-style");
const sendFeedback = document.getElementById("send-feedback");
const feedbackStatus = document.getElementById("feedback-status");

for (const group of form.querySelectorAll("[data-photo]")) {
  const input = group.querySelector("input");
  const preview = group.querySelector("figure");
  const photo = group.querySelector("img");
  const status = group.querySelector(".photo-status");
  const state = {photo, input, url: null, revision: 0};
  photos.set(group.dataset.photo, state);

  preview.querySelector("button").addEventListener("click", () => {
    state.revision += 1;
    if (state.url) URL.revokeObjectURL(state.url);
    state.url = null;
    photo.removeAttribute("src");
    preview.hidden = true;
    status.textContent = "";
  });

  async function selectPhoto(event) {
    const selected = event.currentTarget;
    const file = selected.files[0];
    selected.value = "";
    if (!file) return;
    const revision = ++state.revision;
    if (file.size > 20 * 1024 * 1024) {
      status.textContent = "20 MB以下の写真を選んでください。";
      return;
    }
    const url = URL.createObjectURL(file);
    const candidate = new Image();
    candidate.src = url;
    try {
      await candidate.decode();
      if (revision !== state.revision) {
        URL.revokeObjectURL(url);
        return;
      }
      if (state.url) URL.revokeObjectURL(state.url);
      state.url = url;
      photo.src = url;
      preview.hidden = false;
      status.textContent = "写真を選択しました。";
    } catch {
      URL.revokeObjectURL(url);
      if (revision === state.revision) status.textContent = "この写真を表示できません。JPEGやPNGでお試しください。";
    }
  }
  for (const control of group.querySelectorAll("input[type=file]")) {
    control.addEventListener("change", selectPhoto);
  }
}

async function loadQuestions() {
  const reply = await fetch("./questions.json");
  if (!reply.ok) throw Error();
  for (const question of await reply.json()) {
    if (question.control === "select") {
      const label = document.createElement("label");
      label.textContent = question.title + "（任意）";
      const select = document.createElement("select");
      select.name = question.id;
      for (const [value, title] of Object.entries(question.options)) select.add(new Option(title, value));
      label.append(select);
      questions.append(label);
      continue;
    }
    const group = document.createElement("fieldset");
    const legend = document.createElement("legend");
    legend.textContent = question.title;
    const options = document.createElement("div");
    options.className = "options";
    for (const [value, text] of Object.entries(question.options)) {
      const label = document.createElement("label");
      const input = document.createElement("input");
      input.type = "radio";
      input.name = question.id;
      input.value = value;
      input.required = true;
      label.append(input, text);
      options.append(label);
    }
    group.append(legend, options);
    questions.append(group);
  }
}

function sourceLinks(ids) {
  const list = document.createElement("ul");
  list.className = "sources";
  for (const id of ids) {
    if (!sources[id]) continue;
    const entry = document.createElement("li");
    const link = document.createElement("a");
    link.href = sources[id].url;
    link.textContent = `${sources[id].region} · ${sources[id].label}`;
    entry.append(link);
    list.append(entry);
  }
  return list;
}

async function loadCatalog() {
  const container = document.getElementById("catalog-list");
  try {
    const reply = await fetch("./catalog.json");
    if (!reply.ok) throw Error();
    catalog = await reply.json();
    sources = catalog.sources;
    for (const style of catalog.styles) {
      const title = document.createElement("h3");
      title.textContent = style.name;
      const reason = document.createElement("p");
      reason.textContent = style.reason;
      container.append(title, reason);
      if (style.sources.length) container.append(sourceLinks(style.sources));
    }
    const heading = document.createElement("h3");
    heading.textContent = "公開資料から整理した相談例";
    container.append(heading);
    for (const item of catalog.cases) {
      const question = document.createElement("h3");
      question.textContent = item.question;
      const advice = document.createElement("p");
      advice.textContent = item.advice;
      container.append(question, advice, sourceLinks(item.sources));
    }
    document.getElementById("suggest").disabled = false;
  } catch {
    container.textContent = "髪型候補と参考資料を読み込めませんでした。";
  }
}

async function checkConnection() {
  try {
    await loadQuestions();
  } catch {
    connection.textContent = "質問を読み込めませんでした。ページを再読み込みしてください。";
    return;
  }
  try {
    const reply = await fetch("./api/status", {cache: "no-store"});
    if (!reply.ok) throw Error();
    const state = await reply.json();

    if (state.feedback) {
      fetch("./api/feedback-summary").then(response => {
        if (!response.ok) throw Error();
        return response.json();
      }).then(scores => {
        feedbackScores = scores;
        document.getElementById("feedback-policy").textContent =
          "評価を送信した場合だけ、悩みの分類と候補別の件数を記録します。写真や自由入力の原文、利用者IDは評価用のデータベースに入りません。";
        if (state.privacyContact) {
          document.getElementById("feedback-policy").textContent +=
            " 連続送信を抑えるため、Cloudflareが接続元IPを短時間のレート制限に使います。";
          const link = document.getElementById("privacy-contact");
          link.href = state.privacyContact;
          link.hidden = false;
        }
      }).catch(() => {});
    }
    if (!state.ready) throw Error();
    connection.textContent = "生成すると、写真と回答をこの画面を配信しているPCに送ります。生成処理で写真を外部サービスに送信したり、履歴に保存したりする機能はありません。";
    submit.disabled = false;
  } catch {
    connection.textContent = "画像生成には、アプリを配信するPCで生成サーバーを起動する必要があります。";
  }
}

function compressedPhoto(photo) {
  const ratio = Math.min(1, 1200 / Math.max(photo.naturalWidth, photo.naturalHeight));
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.round(photo.naturalWidth * ratio));
  canvas.height = Math.max(1, Math.round(photo.naturalHeight * ratio));
  const context = canvas.getContext("2d", {alpha: false});
  context.drawImage(photo, 0, 0, canvas.width, canvas.height);
  return canvas.toDataURL("image/jpeg", .9).split(",")[1];
}

function addResult(item) {
  const card = document.createElement("article");
  const image = document.createElement("img");
  if (item.photo) image.src = "data:image/png;base64," + item.photo;
  image.alt = item.name + "の試着画像";
  const title = document.createElement("h3");
  title.textContent = item.name;
  const reason = document.createElement("p");
  reason.textContent = item.reason;
  if (item.photo) {
    card.append(image);
    const save = document.createElement("a");
    save.className = "save-result";
    save.href = image.src;
    save.download = item.name + ".png";
    save.textContent = "画像を保存";
    card.append(save);
  }
  card.append(title, reason);
  if (item.advice) {
    const advice = document.createElement("p");
    advice.textContent = item.advice;
    card.append(advice);
  }
  if (item.sources?.length) card.append(sourceLinks(item.sources));
  cards.append(card);
  results.hidden = false;
}

async function streamResults(reply) {
  if (reply.status === 429) throw Error("現在ほかの生成を実行しています。少し待ってからお試しください。");
  if (!reply.ok || !reply.body) throw Error("画像生成サーバーに接続できませんでした。");
  const reader = reply.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let done = false;
  let unmatched = false;
  try {
    while (true) {
      const chunk = await reader.read();
      if (chunk.done) break;
      buffer += decoder.decode(chunk.value, {stream: true});
      let boundary;
      while ((boundary = buffer.indexOf("\n")) !== -1) {
        const event = JSON.parse(buffer.slice(0, boundary));
        buffer = buffer.slice(boundary + 1);
        if (event.type === "error") throw Error(event.message);
        if (event.type === "started") {
          unmatched = !event.matched;
          progress.textContent = "髪型の画像を生成しています。";
        }
        if (event.type === "result") {
          addResult(event);
          progress.textContent = `${cards.childElementCount} / 3 枚を生成しました。`;
        }
        if (event.type === "done") done = true;
      }
    }
    if (!done || cards.childElementCount !== 3) throw Error("画像生成が途中で中断されました。");
    progress.textContent = unmatched
      ? "3枚の画像ができました。自由入力の一部は読み取れなかったため、写真と選択回答を優先しました。"
      : "3枚の画像ができました。下の結果をご覧ください。";
  } finally {
    await reader.cancel().catch(() => {});
  }
}

form.addEventListener("submit", async event => {
  event.preventDefault();
  if (submit.disabled) return;
  for (const [kind, state] of photos) {
    if (!state.url || !state.photo.naturalWidth) {
      progress.textContent = kind === "face" ? "顔写真を選んでください。" : "髪型写真を選んでください。";
      state.input.focus();
      return;
    }
  }
  const concern = document.getElementById("concern").value.trim();
  const answers = Object.fromEntries(new FormData(form));
  const controls = Array.from(form.elements).filter(element => !element.disabled);
  controls.forEach(element => { element.disabled = true; });
  cards.replaceChildren();
  feedback.hidden = true;
  feedbackSet = null;
  document.getElementById("image-note").hidden = false;
  results.hidden = true;
  progress.textContent = "写真を読み込んでいます。";
  try {
    const reply = await fetch("./api/generate", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        photo: compressedPhoto(photos.get("face").photo),
        reference: compressedPhoto(photos.get("reference").photo),
        answers, concern,
      }),
    });
    await streamResults(reply);
  } catch (error) {
    progress.textContent = error.message || "画像生成に失敗しました。";
  } finally {
    controls.forEach(element => { element.disabled = false; });
  }
});

document.getElementById("suggest").addEventListener("click", () => {
  if (!catalog || !questions.childElementCount || !form.reportValidity()) return;
  const answers = Object.fromEntries(new FormData(form));
  const text = document.getElementById("concern").value.normalize("NFKC");
  const cases = catalog.cases.flatMap(item => {
    const keywords = item.terms.some(term => text.includes(term));
    const selected = Object.entries(item.answers).some(([key, values]) => values.includes(answers[key]));
    return keywords || selected ? [{item, weight: keywords ? 5 : 2}] : [];
  });
  const category = [...cases].sort((a, b) => b.weight - a.weight)[0]?.item.id ?? "general";
  const prior = feedbackScores?.[category] ?? {};
  const shortlist = catalog.styles.map(style => {
    const matches = cases.filter(({item}) => item.styles.includes(style.name)).sort((a, b) => b.weight - a.weight);
    return {
      ...style,
      score: 20 * Number(style.tags.includes(answers.length)) +
        matches.reduce((total, match) => total + match.weight, 0) +
        Object.entries(catalog.profileWeights ?? {}).reduce((total, [key, weights]) =>
          total + (weights[answers[key]]?.[style.id] ?? 0), 0),
      advice: matches[0]?.item.advice,
      sources: [...new Set([...(matches[0]?.item.sources ?? []), ...style.sources])],
    };
  }).sort((left, right) => right.score - left.score ||
    (prior[right.id] ?? .5) - (prior[left.id] ?? .5)).slice(0, 3);
  document.getElementById("image-note").hidden = true;
  cards.replaceChildren();
  shortlist.forEach(addResult);
  feedback.hidden = feedbackScores === null;
  if (!feedback.hidden) {
    feedbackSet = {category, shown: shortlist.map(style => style.id)};
    helpfulStyle.replaceChildren(new Option("選んでください", ""), new Option("参考になった候補はない", "none"));
    shortlist.forEach(style => helpfulStyle.append(new Option(style.name, style.id)));
    sendFeedback.disabled = false;
    feedbackStatus.textContent = "";
  }
  progress.textContent = "回答に合う髪型を3案表示しました。";
});

sendFeedback.addEventListener("click", async () => {
  const chosen = helpfulStyle.value;
  if (!feedbackSet || !chosen) {
    feedbackStatus.textContent = "選択肢を選んでください。";
    return;
  }
  const current = feedbackSet;
  sendFeedback.disabled = true;
  try {
    const response = await fetch("./api/feedback", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({...current, helpful: chosen === "none" ? null : chosen}),
    });
    if (!response.ok) throw Error();
    if (feedbackSet === current) feedbackStatus.textContent = "評価を送信しました。";
  } catch {
    if (feedbackSet === current) feedbackStatus.textContent = "送信結果を確認できませんでした。";
  }
});

loadCatalog();
checkConnection();
